"""Prompt builder and reply validator (UC-13 step 3-6, R-40)."""

from __future__ import annotations

import json
from typing import Any

from benchmark import prompt

ITEM: dict[str, Any] = {
    "item_id": "u0001",
    "masked_text": "mere acc se 5k kat gaye",
    "tokens": ["mere", "acc", "se", "5k", "kat", "gaye"],
}


def test_build_messages_is_a_deterministic_pair() -> None:
    messages = prompt.build_messages(ITEM)
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[0]["content"] == prompt.SYSTEM_PROMPT
    assert "0: mere" in messages[1]["content"]
    assert "5: gaye" in messages[1]["content"]
    assert "Tokens to label, in order (6)" in messages[1]["content"]
    assert messages == prompt.build_messages(ITEM)


def test_max_tokens_formula() -> None:
    assert prompt.max_tokens(10) == 64 + 120
    assert prompt.max_tokens(0) == 64


def test_response_schema_has_fixed_length_lid_and_token_echo() -> None:
    schema = prompt.response_schema(6)
    assert schema["properties"]["lid"]["minItems"] == 6
    assert schema["properties"]["lid"]["maxItems"] == 6
    assert schema["properties"]["tokens"]["minItems"] == 6
    assert schema["properties"]["lid"]["items"]["enum"] == ["UR", "EN", "OTH"]
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {"tokens", "lid", "intent", "urgency"}


def test_every_intent_id_is_offered() -> None:
    assert len(prompt.INTENT_IDS) == 15
    assert "out_of_scope" in prompt.INTENT_IDS
    assert "fraud_report" in prompt.INTENT_IDS


def test_parse_valid_reply() -> None:
    content = json.dumps({
        "tokens": ITEM["tokens"],
        "lid": ["UR", "EN", "UR", "OTH", "UR", "UR"],
        "intent": "transfer_failed",
        "urgency": "HIGH",
    })
    reply, error = prompt.parse_reply(content, ITEM)
    assert error == ""
    assert reply is not None
    assert reply["intent"] == "transfer_failed"
    assert reply["urgency"] == "HIGH"
    assert reply["lid"] == ["UR", "EN", "UR", "OTH", "UR", "UR"]


def test_parse_rejections_carry_a_text_free_reason() -> None:
    cases = {
        "not json": "not valid JSON",
        "[]": "not a JSON object",
        json.dumps({"lid": [], "intent": "x", "urgency": "HIGH"}): "missing key",
        json.dumps({"tokens": ["wrong"] * 6, "lid": ["EN"] * 6,
                    "intent": "balance_inquiry", "urgency": "NORMAL"}): "echoed tokens",
        json.dumps({"tokens": ITEM["tokens"], "lid": ["EN"] * 5,
                    "intent": "balance_inquiry", "urgency": "NORMAL"}): "expected 6 lid",
        json.dumps({"tokens": ITEM["tokens"], "lid": ["XX"] * 6,
                    "intent": "balance_inquiry", "urgency": "NORMAL"}): "UR, EN, or OTH",
        json.dumps({"tokens": ITEM["tokens"], "lid": ["EN"] * 6,
                    "intent": "not_an_intent", "urgency": "NORMAL"}): "intent",
        json.dumps({"tokens": ITEM["tokens"], "lid": ["EN"] * 6,
                    "intent": "balance_inquiry", "urgency": "SOON"}): "urgency",
    }
    for content, needle in cases.items():
        reply, error = prompt.parse_reply(content, ITEM)
        assert reply is None, content
        assert needle in error, (content, error)
        assert ITEM["masked_text"] not in error


def test_correction_message_matches_the_fixed_wording() -> None:
    message = prompt.correction_message("the reply is not valid JSON", 6)
    assert message == (
        "Your reply did not match the schema: the reply is not valid JSON. "
        "Reply again with exactly 6 labels."
    )
