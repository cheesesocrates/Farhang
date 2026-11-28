"""Probe behaviour (UC-13 step 1-2, FR-39, R-44)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from benchmark import probe, run_llm


def test_probe_records_a_usable_model(mock_server: Any, tmp_path: Path) -> None:
    client = run_llm.Client(mock_server.base_url, "k")
    document = probe.run_probe(["good-model"], client, price_in=0.5, price_out=1.5)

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


def test_probe_excludes_a_model_that_ignores_the_schema(mock_server: Any) -> None:
    mock_server.state.contents.append("I think this message is a balance question.")
    client = run_llm.Client(mock_server.base_url, "k")
    document = probe.run_probe(["bad-model"], client)

    record = document["models"]["bad-model"]
    assert record["structured_output"] is False
    assert record["excluded"] is True
    assert "structured output not honoured" in record["reason"]
    assert document["usable_models"] == []


def test_probe_excludes_reasoning_heavy_model(mock_server: Any) -> None:
    # 4 words in the probe text; 200 completion tokens -> 50 tokens per word.
    mock_server.state.completion_tokens = 200
    client = run_llm.Client(mock_server.base_url, "k")
    document = probe.run_probe(["thinker"], client)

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

    document = probe.run_probe(["down"], _Down())  # type: ignore[arg-type]
    record = document["models"]["down"]
    assert record["excluded"] is True
    assert record["transport_failures"] == 1
    assert document["transport_failures"] == 1


def test_probe_pins_the_provider_when_configured(mock_server: Any) -> None:
    client = run_llm.Client(mock_server.base_url, "k", provider_pin="acme")
    probe.run_probe(["m"], client)
    body = mock_server.state.requests[0]
    assert body["provider"] == "acme"
    assert body["reasoning_effort"] == "none"


def test_probe_document_is_written(mock_server: Any, tmp_path: Path) -> None:
    client = run_llm.Client(mock_server.base_url, "k")
    document = probe.run_probe(["m"], client)
    out = tmp_path / "probe.json"
    probe.write_probe(document, out)
    on_disk = json.loads(out.read_text(encoding="utf-8"))
    assert on_disk["models"]["m"]["structured_output"] is True
    assert on_disk["probe_version"] == probe.PROBE_VERSION
