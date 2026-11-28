"""Transport failures: bounded retries, then the item is invalid and reported (UC-13 4a)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from benchmark import run_llm


def _client(url: str) -> run_llm.Client:
    return run_llm.Client(url, "k", sleep=lambda _s: None, backoff_base=0.0)


def _read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_5xx_is_retried_up_to_five_attempts(mock_server: Any, items: list[dict[str, Any]],
                                            tmp_path: Path) -> None:
    mock_server.state.statuses.extend([503, 503, 503])
    client = _client(mock_server.base_url)
    code = run_llm.run("m", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                       price_in=0.0, price_out=0.0)

    assert code == run_llm.EXIT_OK
    assert len(mock_server.state.requests) == 4
    predictions = _read(tmp_path / "predictions" / "llm-m.jsonl")
    assert predictions[0]["valid"] is True
    telemetry = _read(tmp_path / "metrics" / "llm-m.jsonl")
    assert telemetry[0]["transport_failures"] == 0


def test_giving_up_marks_the_item_invalid_and_reported(
    mock_server: Any, items: list[dict[str, Any]], tmp_path: Path
) -> None:
    mock_server.state.statuses.extend([503] * run_llm.MAX_TRANSPORT_ATTEMPTS)
    client = _client(mock_server.base_url)
    code = run_llm.run("m", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                       price_in=0.0, price_out=0.0)

    assert code == run_llm.EXIT_OK
    assert len(mock_server.state.requests) == run_llm.MAX_TRANSPORT_ATTEMPTS
    predictions = _read(tmp_path / "predictions" / "llm-m.jsonl")
    assert predictions[0]["valid"] is False
    telemetry = _read(tmp_path / "metrics" / "llm-m.jsonl")
    assert telemetry[0]["valid"] is False
    assert telemetry[0]["transport_failures"] == 1
    assert telemetry[0]["error"] == "transport"
    assert telemetry[0]["retries"] == 0


def test_client_error_is_not_retried(mock_server: Any, items: list[dict[str, Any]],
                                     tmp_path: Path) -> None:
    mock_server.state.statuses.extend([400])
    client = _client(mock_server.base_url)
    run_llm.run("m", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)
    assert len(mock_server.state.requests) == 1
    telemetry = _read(tmp_path / "metrics" / "llm-m.jsonl")
    assert telemetry[0]["error"] == "transport"


def test_served_provider_is_recorded_per_request(mock_server: Any,
                                                 items: list[dict[str, Any]],
                                                 tmp_path: Path) -> None:
    mock_server.state.provider = "pinned-route"
    client = _client(mock_server.base_url)
    run_llm.run("m", items, client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)
    telemetry = _read(tmp_path / "metrics" / "llm-m.jsonl")
    assert {row["provider"] for row in telemetry} == {"pinned-route"}


def test_api_key_is_sent_as_a_bearer_header(mock_server: Any, items: list[dict[str, Any]],
                                            tmp_path: Path) -> None:
    client = run_llm.Client(mock_server.base_url, "sk-abc123", sleep=lambda _s: None)
    run_llm.run("m", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)
    headers = mock_server.state.headers[0]
    assert headers["authorization"] == "Bearer sk-abc123"
    assert "sk-abc123" not in mock_server.state.raw_bodies[0]


def test_malformed_success_body_is_a_transport_failure(mock_server: Any,
                                                       items: list[dict[str, Any]],
                                                       tmp_path: Path) -> None:
    client = _client(mock_server.base_url)
    sent = {"n": 0}
    original = client.complete

    def flaky(*args: Any, **kwargs: Any) -> Any:
        sent["n"] += 1
        if sent["n"] <= run_llm.MAX_TRANSPORT_ATTEMPTS:
            raise run_llm.TransportError("malformed response")
        return original(*args, **kwargs)

    client.complete = flaky  # type: ignore[method-assign]
    run_llm.run("m", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)
    telemetry = _read(tmp_path / "metrics" / "llm-m.jsonl")
    assert telemetry[0]["error"] == "transport"
    assert telemetry[0]["valid"] is False


def test_main_end_to_end_writes_results(monkeypatch: Any, mock_server: Any,
                                        benchmark_dir: Path, tmp_path: Path) -> None:
    monkeypatch.setenv("LLM_BASE_URL", mock_server.base_url)
    monkeypatch.setenv("LLM_API_KEY", "sk-test")
    monkeypatch.delenv("LLM_PROVIDER_PIN", raising=False)
    code = run_llm.main([
        "--model", "cli-model",
        "--benchmark", str(benchmark_dir),
        "--cap-usd", "5.00",
        "--i-have-owner-approval",
        "--out", str(tmp_path),
        "--probe", str(tmp_path / "probe.json"),
        "--price-in", "0",
        "--price-out", "0",
    ])
    assert code == run_llm.EXIT_OK
    assert (tmp_path / "predictions" / "llm-cli-model.jsonl").exists()
    assert (tmp_path / "metrics" / "llm-cli-model.jsonl").exists()
    probe_doc = json.loads((tmp_path / "probe.json").read_text(encoding="utf-8"))
    assert probe_doc["run_transport_failures"] == {"cli-model": 0}
