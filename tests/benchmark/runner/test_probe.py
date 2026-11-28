"""Probe behaviour (UC-13 step 1-2, FR-39, R-44)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from benchmark import probe, run_llm


def test_probe_records_a_usable_model(mock_server: Any, tmp_path: Path) -> None:
    client = run_llm.Client(mock_server.base_url, "k")
    document = probe.run_probe(["good-model"], client, cap_usd=10.0, price_in=0.5, price_out=1.5)

    record = document["models"]["good-model"]
    assert record["structured_output"] is True
    assert record["reasoning_off"] is True
    assert record["excluded"] is False
    assert record["reason"] == ""
    assert record["price_in"] == 0.5
    assert record["price_out"] == 1.5
    assert record["served_provider"] == "mock-provider"
    assert document["usable_models"] == ["good-model"]
    assert document["transport_failures"] == 0
    assert document["cap_reached"] is False


def test_probe_excludes_a_model_that_ignores_the_schema(mock_server: Any) -> None:
    mock_server.state.contents.append("I think this message is a balance question.")
    client = run_llm.Client(mock_server.base_url, "k")
    document = probe.run_probe(["bad-model"], client, cap_usd=10.0)

    record = document["models"]["bad-model"]
    assert record["structured_output"] is False
    assert record["excluded"] is True
    assert "structured output not honoured" in record["reason"]
    assert document["usable_models"] == []


def test_probe_excludes_reasoning_heavy_model(mock_server: Any) -> None:
    # 4 words in the probe text; 200 completion tokens -> 50 tokens per word.
    mock_server.state.completion_tokens = 200
    client = run_llm.Client(mock_server.base_url, "k")
    document = probe.run_probe(["thinker"], client, cap_usd=10.0)

    record = document["models"]["thinker"]
    assert record["structured_output"] is True
    assert record["reasoning_off"] is False
    assert record["excluded"] is True
    assert "completion tokens per word" in record["reason"]


def test_probe_records_transport_failure(monkeypatch: Any) -> None:
    class _Down:
        provider_pin = None

        def complete(self, *_a: Any, **_k: Any) -> Any:
            raise run_llm.TransportError("http 503")

    document = probe.run_probe(["down"], _Down(), cap_usd=10.0)  # type: ignore[arg-type]
    record = document["models"]["down"]
    assert record["excluded"] is True
    assert record["transport_failures"] == 1
    assert document["transport_failures"] == 1


def test_probe_pins_the_provider_when_configured(mock_server: Any) -> None:
    client = run_llm.Client(mock_server.base_url, "k", provider_pin="acme")
    probe.run_probe(["m"], client, cap_usd=10.0)
    body = mock_server.state.requests[0]
    assert body["provider"] == "acme"
    assert body["reasoning_effort"] == "none"


def test_probe_document_is_written(mock_server: Any, tmp_path: Path) -> None:
    client = run_llm.Client(mock_server.base_url, "k")
    document = probe.run_probe(["m"], client, cap_usd=10.0)
    out = tmp_path / "probe.json"
    probe.write_probe(document, out)
    on_disk = json.loads(out.read_text(encoding="utf-8"))
    assert on_disk["models"]["m"]["structured_output"] is True
    assert on_disk["probe_version"] == probe.PROBE_VERSION


def test_probe_records_per_model_cost(mock_server: Any) -> None:
    mock_server.state.prompt_tokens = 1000
    mock_server.state.completion_tokens = 500
    client = run_llm.Client(mock_server.base_url, "k")
    document = probe.run_probe(["m"], client, cap_usd=10.0, price_in=2.0, price_out=8.0)
    record = document["models"]["m"]
    assert record["prompt_tokens"] == 1000
    assert record["completion_tokens"] == 500
    assert record["cost_usd"] == (1000 * 2.0 + 500 * 8.0) / 1_000_000
    assert document["cost_usd"] == record["cost_usd"]


def test_probe_stops_between_models_once_the_cap_is_reached(mock_server: Any) -> None:
    # Each probe call costs (0 + 20 * 50) / 1e6 = 0.001 at these prices.
    mock_server.state.prompt_tokens = 0
    mock_server.state.completion_tokens = 20
    client = run_llm.Client(mock_server.base_url, "k")
    document = probe.run_probe(["m1", "m2", "m3"], client, cap_usd=0.0015,
                               price_in=0.0, price_out=50.0)

    assert list(document["models"]) == ["m1", "m2"]
    assert document["cap_reached"] is True
    assert len(mock_server.state.requests) == 2
    assert document["cost_usd"] == 0.002


def test_probe_main_refuses_without_owner_approval(monkeypatch: Any, tmp_path: Path) -> None:
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:1/v1")
    monkeypatch.setenv("LLM_API_KEY", "k")
    code = probe.main(["--models", "m", "--cap-usd", "1.0", "--out", str(tmp_path / "p.json")])
    assert code == run_llm.EXIT_USAGE


def test_probe_main_refuses_without_cap(monkeypatch: Any, tmp_path: Path) -> None:
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:1/v1")
    monkeypatch.setenv("LLM_API_KEY", "k")
    code = probe.main(["--models", "m", "--i-have-owner-approval", "--out", str(tmp_path / "p.json")])
    assert code == run_llm.EXIT_USAGE


def test_probe_main_end_to_end_writes_document(monkeypatch: Any, mock_server: Any,
                                               tmp_path: Path) -> None:
    monkeypatch.setenv("LLM_BASE_URL", mock_server.base_url)
    monkeypatch.setenv("LLM_API_KEY", "sk-test")
    out = tmp_path / "probe.json"
    code = probe.main([
        "--models", "cli-model",
        "--cap-usd", "5.00",
        "--i-have-owner-approval",
        "--out", str(out),
        "--price-in", "0",
        "--price-out", "0",
    ])
    assert code == run_llm.EXIT_OK
    document = json.loads(out.read_text(encoding="utf-8"))
    assert document["models"]["cli-model"]["structured_output"] is True
    assert document["usable_models"] == ["cli-model"]
    assert document["cap_reached"] is False
