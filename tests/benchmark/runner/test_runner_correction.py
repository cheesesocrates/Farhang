"""AT-13.2: one fixed correction turn, then the item counts as wrong (BR-15).

Telemetry has one row per request (UC-13 success guarantee 3), so an item that needed a
correction turn has two rows: the rejected first reply (``retries: 0``) and the correction
(``retries: 1``).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from benchmark import run_llm


def _read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_AT_13_2_invalid_twice_marks_item_invalid_with_one_correction(
    mock_server: Any, items: list[dict[str, Any]], tmp_path: Path
) -> None:
    # Both the first reply and the correction reply are invalid for item u0001.
    mock_server.state.contents.extend(["not json at all", json.dumps({"tokens": []})])

    client = run_llm.Client(mock_server.base_url, "k")
    code = run_llm.run("m", items, client, cap_usd=10.0, out_dir=tmp_path,
                       price_in=0.0, price_out=0.0)
    assert code == run_llm.EXIT_OK

    # Exactly two requests for u0001 (one attempt + one correction), then one per remaining item.
    assert len(mock_server.state.requests) == 2 + (len(items) - 1)

    predictions = _read(tmp_path / "predictions" / "llm-m.jsonl")
    first = predictions[0]
    assert first["item_id"] == "u0001"
    assert first["valid"] is False
    assert first["intent"] is None
    assert first["lid"] == []

    telemetry = _read(tmp_path / "metrics" / "llm-m.jsonl")
    # Two rows for u0001: the rejected first reply and the still-invalid correction.
    first_rows = [row for row in telemetry if row["item_id"] == "u0001"]
    assert len(first_rows) == 2
    assert [row["retries"] for row in first_rows] == [0, 1]
    assert all(row["valid"] is False for row in first_rows)

    # The correction turn carries the fixed wording and the assistant's rejected reply.
    correction = mock_server.state.requests[1]["messages"]
    assert correction[-2]["role"] == "assistant"
    assert correction[-1]["role"] == "user"
    assert correction[-1]["content"].startswith("Your reply did not match the schema:")
    assert f"exactly {len(items[0]['tokens'])} labels" in correction[-1]["content"]


def test_valid_after_correction_turn_is_accepted(
    mock_server: Any, items: list[dict[str, Any]], tmp_path: Path
) -> None:
    # First reply invalid; correction reply valid (None means "use the valid default").
    mock_server.state.contents.extend(["bad", None])

    client = run_llm.Client(mock_server.base_url, "k")
    run_llm.run("m", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)

    predictions = _read(tmp_path / "predictions" / "llm-m.jsonl")
    telemetry = _read(tmp_path / "metrics" / "llm-m.jsonl")
    assert predictions[0]["valid"] is True
    assert len(mock_server.state.requests) == 2

    assert [row["retries"] for row in telemetry] == [0, 1]
    assert telemetry[0]["valid"] is False
    assert telemetry[1]["valid"] is True


def test_token_echo_mismatch_is_invalid(mock_server: Any, items: list[dict[str, Any]],
                                        tmp_path: Path) -> None:
    wrong_tokens = json.dumps({
        "tokens": ["wrong"] * len(items[0]["tokens"]),
        "lid": ["EN"] * len(items[0]["tokens"]),
        "intent": "balance_inquiry",
        "urgency": "NORMAL",
    })
    mock_server.state.contents.extend([wrong_tokens, wrong_tokens])

    client = run_llm.Client(mock_server.base_url, "k")
    run_llm.run("m", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)
    predictions = _read(tmp_path / "predictions" / "llm-m.jsonl")
    assert predictions[0]["valid"] is False


def test_transport_failure_does_not_consume_the_correction_turn(
    mock_server: Any, items: list[dict[str, Any]], tmp_path: Path
) -> None:
    # A transport outage after 5 attempts marks the item invalid; no correction turn follows.
    mock_server.state.statuses.extend([503] * run_llm.MAX_TRANSPORT_ATTEMPTS)
    client = run_llm.Client(mock_server.base_url, "k", sleep=lambda _s: None)
    run_llm.run("m", items[:1], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)

    assert len(mock_server.state.requests) == run_llm.MAX_TRANSPORT_ATTEMPTS
    telemetry = _read(tmp_path / "metrics" / "llm-m.jsonl")
    assert len(telemetry) == 1
    assert telemetry[0]["error"] == "transport"
    assert telemetry[0]["retries"] == 0
