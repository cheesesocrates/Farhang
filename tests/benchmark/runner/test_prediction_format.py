"""Prediction lines follow the referee format and carry no raw text (UC-12, R-25)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from benchmark import run_llm

REFEREE_KEYS = {"item_id", "tokens", "lid", "intent", "intent_scores", "urgency",
                "route", "valid", "system", "prompt_sha256"}


def _read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_valid_prediction_has_referee_keys(mock_server: Any, items: list[dict[str, Any]],
                                           tmp_path: Path) -> None:
    client = run_llm.Client(mock_server.base_url, "k")
    run_llm.run("m", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)
    row = _read(tmp_path / "predictions" / "llm-m.jsonl")[0]
    assert REFEREE_KEYS <= set(row)
    assert row["tokens"] == items[0]["tokens"]
    assert len(row["lid"]) == len(items[0]["tokens"])


def test_invalid_prediction_keeps_item_id_and_tokens(mock_server: Any,
                                                     items: list[dict[str, Any]],
                                                     tmp_path: Path) -> None:
    mock_server.state.contents.extend(["bad", "worse"])
    client = run_llm.Client(mock_server.base_url, "k")
    run_llm.run("m", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)
    row = _read(tmp_path / "predictions" / "llm-m.jsonl")[0]
    assert REFEREE_KEYS <= set(row)
    assert row["valid"] is False
    assert row["item_id"] == items[0]["item_id"]
    assert row["tokens"] == items[0]["tokens"]


def test_prediction_never_contains_the_masked_text(mock_server: Any,
                                                   items: list[dict[str, Any]],
                                                   tmp_path: Path) -> None:
    client = run_llm.Client(mock_server.base_url, "k")
    run_llm.run("m", items, client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)
    written = (tmp_path / "predictions" / "llm-m.jsonl").read_text(encoding="utf-8")
    for item in items:
        assert item["masked_text"] not in written


def test_measurement_modules_do_not_import_farhang() -> None:
    """benchmark/CONTRACT.md: only build_benchmark/predict_farhang may import farhang."""
    import ast

    root = Path(__file__).resolve().parents[3]
    for name in ("prompt.py", "probe.py", "run_llm.py"):
        tree = ast.parse((root / "benchmark" / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                assert all(alias.name.split(".")[0] != "farhang" for alias in node.names), name
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] != "farhang", name
