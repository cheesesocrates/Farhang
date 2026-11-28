"""AT-13.3: the cost cap stops the run, exits 4, and the run is resumable (NFR-19)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from benchmark import run_llm


def _read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_AT_13_3_cap_stops_run_with_exit_4(mock_server: Any, items: list[dict[str, Any]],
                                           tmp_path: Path) -> None:
    # Each item costs (0 * price_in + 20 * 50) / 1e6 = 0.001. A cap of 0.0015 lets two
    # items through, then the next pre-request check stops the run.
    mock_server.state.prompt_tokens = 0
    mock_server.state.completion_tokens = 20
    client = run_llm.Client(mock_server.base_url, "k")
    code = run_llm.run("m", items, client, cap_usd=0.0015, out_dir=tmp_path,
                       price_in=0.0, price_out=50.0)

    assert code == run_llm.EXIT_CAP
    predictions = _read(tmp_path / "predictions" / "llm-m.jsonl")
    assert len(predictions) == 2
    assert len(mock_server.state.requests) == 2

    telemetry = _read(tmp_path / "metrics" / "llm-m.jsonl")
    assert sum(row["cost_usd"] for row in telemetry) == 0.002


def test_AT_13_3_resume_skips_completed_items(mock_server: Any, items: list[dict[str, Any]],
                                              tmp_path: Path) -> None:
    mock_server.state.prompt_tokens = 0
    mock_server.state.completion_tokens = 20
    price = {"price_in": 0.0, "price_out": 50.0}

    client = run_llm.Client(mock_server.base_url, "k")
    first = run_llm.run("m", items, client, cap_usd=0.0015, out_dir=tmp_path, **price)
    assert first == run_llm.EXIT_CAP
    assert len(mock_server.state.requests) == 2

    # Resume with a larger cap: the first two items are skipped, only u0003 is requested.
    second = run_llm.run("m", items, client, cap_usd=10.0, out_dir=tmp_path, **price)
    assert second == run_llm.EXIT_OK
    assert len(mock_server.state.requests) == 3
    assert mock_server.state.requests[2]["messages"][1]["content"].find("balance kitna hai") != -1

    predictions = _read(tmp_path / "predictions" / "llm-m.jsonl")
    assert [row["item_id"] for row in predictions] == ["u0001", "u0002", "u0003"]


def test_zero_cap_refuses_to_make_any_request(mock_server: Any, items: list[dict[str, Any]],
                                              tmp_path: Path) -> None:
    client = run_llm.Client(mock_server.base_url, "k")
    code = run_llm.run("m", items, client, cap_usd=0.0, out_dir=tmp_path,
                       price_in=0.0, price_out=0.0)
    assert code == run_llm.EXIT_CAP
    assert mock_server.state.requests == []


def test_main_refuses_without_owner_approval(monkeypatch: Any, benchmark_dir: Path,
                                             tmp_path: Path) -> None:
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:1/v1")
    monkeypatch.setenv("LLM_API_KEY", "k")
    code = run_llm.main(["--model", "m", "--benchmark", str(benchmark_dir),
                         "--cap-usd", "1.0", "--out", str(tmp_path)])
    assert code == run_llm.EXIT_USAGE


def test_main_refuses_without_cap(monkeypatch: Any, benchmark_dir: Path, tmp_path: Path) -> None:
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:1/v1")
    monkeypatch.setenv("LLM_API_KEY", "k")
    code = run_llm.main(["--model", "m", "--benchmark", str(benchmark_dir),
                         "--i-have-owner-approval", "--out", str(tmp_path)])
    assert code == run_llm.EXIT_USAGE
