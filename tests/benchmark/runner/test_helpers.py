"""Small helpers in the runner: file naming, benchmark loading, cost maths, prices."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from benchmark import run_llm


def test_safe_name_strips_path_separators() -> None:
    assert run_llm._safe_name("meta-llama/Llama-3.1-8B") == "meta-llama-Llama-3.1-8B"
    assert run_llm._safe_name("a b:c") == "a-b-c"
    assert run_llm._safe_name("///") == "model"


def test_load_benchmark_preserves_order(tmp_path: Path) -> None:
    items = [
        {"item_id": "b", "masked_text": "x", "tokens": ["x"]},
        {"item_id": "a", "masked_text": "y", "tokens": ["y"]},
    ]
    (tmp_path / "items.json").write_text(json.dumps(items), encoding="utf-8")
    loaded = run_llm.load_benchmark(tmp_path)
    assert [item["item_id"] for item in loaded] == ["b", "a"]


def test_load_benchmark_rejects_missing_keys(tmp_path: Path) -> None:
    (tmp_path / "items.json").write_text(json.dumps([{"item_id": "a"}]), encoding="utf-8")
    with pytest.raises(ValueError):
        run_llm.load_benchmark(tmp_path)


def test_load_benchmark_rejects_non_list(tmp_path: Path) -> None:
    (tmp_path / "items.json").write_text(json.dumps({"items": []}), encoding="utf-8")
    with pytest.raises(ValueError):
        run_llm.load_benchmark(tmp_path)


def test_cost_usd_maths() -> None:
    # 1,000 prompt tokens at 2.0/M and 500 completion at 8.0/M
    assert run_llm.cost_usd(1000, 500, 2.0, 8.0) == pytest.approx(0.006)
    assert run_llm.cost_usd(0, 0, 5.0, 5.0) == 0.0


def test_price_resolution_prefers_explicit_args(tmp_path: Path) -> None:
    probe = tmp_path / "probe.json"
    probe.write_text(json.dumps({"models": {"m": {"price_in": 9.0, "price_out": 9.0}}}),
                     encoding="utf-8")
    assert run_llm._resolve_price("m", probe, 1.0, 2.0) == (1.0, 2.0)


def test_price_resolution_falls_back_to_probe_then_env(tmp_path: Path,
                                                       monkeypatch: Any) -> None:
    probe = tmp_path / "probe.json"
    probe.write_text(json.dumps({"models": {"m": {"price_in": 3.0, "price_out": 4.0}}}),
                     encoding="utf-8")
    assert run_llm._resolve_price("m", probe, None, None) == (3.0, 4.0)

    empty = tmp_path / "missing.json"
    monkeypatch.setenv("LLM_PRICE_IN", "0.5")
    monkeypatch.setenv("LLM_PRICE_OUT", "0.6")
    assert run_llm._resolve_price("m", empty, None, None) == (0.5, 0.6)


def test_special_characters_in_model_id_produce_a_valid_file(
    mock_server: Any, benchmark_dir: Path, tmp_path: Path
) -> None:
    client = run_llm.Client(mock_server.base_url, "k")
    run_llm.run("vendor/model:free", run_llm.load_benchmark(benchmark_dir), client,
                cap_usd=10.0, out_dir=tmp_path, price_in=0.0, price_out=0.0)
    assert (tmp_path / "predictions" / "llm-vendor-model-free.jsonl").exists()
