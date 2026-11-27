"""WP-M5: routing precedence and payload (UC-03, UC-04, I-5, I-6)."""

from __future__ import annotations

import random

from farhang.router import fill_template, route
from farhang.types import EntityMatch, IntentResult, IntentScore


def _res(intent, conf, urg="NORMAL"):
    return IntentResult(top=IntentScore(intent=intent, confidence=conf),
                        alternatives=(IntentScore(intent="out_of_scope", confidence=min(conf, 0.01)),),
                        clf_scores={}, rule_scores={}, urgency=urg, urgency_reasons=(), signature_matches=())


AMT = EntityMatch(id=None, type="amount", surface="5k", token_idxs=(0,), span=(0, 2), value=5000.0,
                  currency="PKR", method="rule", score=1.0)
WAL = EntityMatch(id="wallet:easypaisa", type="wallet", surface="easypaisa", token_idxs=(1,), span=(3, 12),
                  method="exact", score=1.0)


def test_AT_03_3_critical_beats_confidence(app_config):
    d = route(_res("transfer_failed", 0.99, "CRITICAL"), "x", [], [], "p@1", app_config)
    assert d.route == "HUMAN_PRIORITY" and d.action is None and d.llm_payload is None  # AT-03.4


def test_handle_fills_template(app_config):
    d = route(_res("transfer_failed", 0.95), "x", [AMT, WAL], [], "p@1", app_config)
    assert d.route == "HANDLE" and d.reason == "confident_template" and d.llm_payload is None
    assert "PKR 5,000" in d.action and "Easypaisa" in d.action


def test_AT_04_1_low_confidence_payload(app_config):
    d = route(_res("transfer_failed", 0.40), "masked text", [AMT], [], "p@1", app_config)
    assert d.route == "LLM" and d.reason == "low_confidence" and d.action is None
    p = d.llm_payload
    assert p.text == "masked text" and p.instructions_ref == app_config.llm_system_prompt_id and p.pack == "p@1"


def test_AT_04_2_out_of_scope_and_no_template(app_config):
    assert route(_res("out_of_scope", 0.99), "x", [], [], "p@1", app_config).reason == "out_of_scope"
    d = route(_res("fraud_report", 0.99), "x", [], [], "p@1", app_config)  # empty template, not critical here
    assert d.route == "LLM" and d.reason == "no_template"


def test_AT_04_4_tau_is_config(app_config):
    r = _res("card_block", 0.7)
    assert route(r, "x", [], [], "p", app_config.model_copy(update={"tau": 0.9})).route == "LLM"
    assert route(r, "x", [], [], "p", app_config.model_copy(update={"tau": 0.6})).route == "HANDLE"


def test_truncation(app_config):
    cfg = app_config.model_copy(update={"max_payload_chars": 10})
    p = route(_res("transfer_failed", 0.1), "y" * 50, [], [], "p", cfg).llm_payload
    assert p.truncated and len(p.text) == 10


def test_missing_slots_have_defaults():
    assert fill_template("Dispute {amount} to {entity}", []) == "Dispute the amount to the recipient"


def test_I5_I6_property(app_config):
    rng = random.Random(1)
    for _ in range(300):
        r = _res(rng.choice(sorted(app_config.intents)), rng.random(), rng.choice(["CRITICAL", "HIGH", "NORMAL"]))
        d = route(r, "t", [], [], "p", app_config)
        if r.urgency == "CRITICAL":
            assert d.route == "HUMAN_PRIORITY"
        assert (d.route == "HANDLE") == (d.action is not None)
        assert (d.route == "LLM") == (d.llm_payload is not None)
