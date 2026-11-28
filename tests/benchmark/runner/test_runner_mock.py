"""AT-13.1: valid mock replies produce predictions and telemetry (UC-13)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from benchmark import run_llm


def _read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_AT_13_1_valid_replies_write_predictions_and_telemetry(
    mock_server: Any, items: list[dict[str, Any]], tmp_path: Path
) -> None:
    client = run_llm.Client(mock_server.base_url, "test-key")
    code = run_llm.run("mock-model", items, client, cap_usd=10.0, out_dir=tmp_path,
                       price_in=1.0, price_out=2.0)

    assert code == run_llm.EXIT_OK

    predictions = _read(tmp_path / "predictions" / "llm-mock-model.jsonl")
    telemetry = _read(tmp_path / "metrics" / "llm-mock-model.jsonl")

    assert [row["item_id"] for row in predictions] == ["u0001", "u0002", "u0003"]
    assert all(row["valid"] is True for row in predictions)
    assert predictions[0]["lid"] == ["EN"] * len(items[0]["tokens"])
    assert predictions[0]["intent"] == "balance_inquiry"
    assert predictions[0]["system"] == "llm-mock-model"
    assert predictions[0]["prompt_sha256"]

    assert [row["item_id"] for row in telemetry] == ["u0001", "u0002", "u0003"]
    for row in telemetry:
        assert row["model"] == "mock-model"
        assert row["provider"] == "mock-provider"
        assert row["prompt_tokens"] == 100
        assert row["completion_tokens"] == 20
        assert row["retries"] == 0
        assert row["valid"] is True
        assert row["transport_failures"] == 0
        assert row["cost_usd"] == (100 * 1.0 + 20 * 2.0) / 1_000_000


def test_telemetry_never_contains_the_api_key(mock_server: Any, items: list[dict[str, Any]],
                                              tmp_path: Path) -> None:
    client = run_llm.Client(mock_server.base_url, "sk-secret-should-not-appear")
    run_llm.run("mock-model", items, client, cap_usd=10.0, out_dir=tmp_path,
                price_in=1.0, price_out=2.0)
    written = (tmp_path / "metrics" / "llm-mock-model.jsonl").read_text(encoding="utf-8")
    assert "sk-secret-should-not-appear" not in written


def test_decoding_parameters_match_adr_0014(mock_server: Any, items: list[dict[str, Any]],
                                            tmp_path: Path) -> None:
    client = run_llm.Client(mock_server.base_url, "k")
    run_llm.run("mock-model", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=1.0, price_out=2.0)
    body = mock_server.state.requests[0]
    assert body["temperature"] == 0.0
    assert body["top_p"] == 1.0
    assert body["seed"] == 20261128
    assert body["max_tokens"] == 64 + 12 * len(items[0]["tokens"])
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["strict"] is True
    schema = body["response_format"]["json_schema"]["schema"]
    assert schema["properties"]["lid"]["minItems"] == len(items[0]["tokens"])
    assert schema["properties"]["lid"]["maxItems"] == len(items[0]["tokens"])
