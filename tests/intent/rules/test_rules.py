"""WP-M4: rule scores, combination, urgency, calibration (ADR-0009/0010, BR-02/03)."""

from __future__ import annotations

import random

from farhang.intent import predict
from farhang.intent.calibrate import apply_temperature, ece, fit_temperature
from farhang.intent.rules import rule_scores, urgency
from farhang.types import ConceptHit, IntentFeatures, ModelBundle


def _hits(*cs):
    return tuple(ConceptHit(concept=c, phrase=c.lower(), token_idxs=(i,), weight=1.0, source="seed")
                 for i, c in enumerate(cs))


def _feat(*cs):
    return IntentFeatures(normalised_text="x", concepts=_hits(*cs), entities=(),
                          lid_mix={"UR": 1.0, "EN": 0.0, "OTH": 0.0}, pack="xx-mini")


class FakeClf:
    def __init__(self, logits):
        self.logits = logits

    def predict_logits(self, features):
        return dict(self.logits)


def test_rule_scores_signature(app_config):
    s = rule_scores(_hits("DEBITED", "NOT_RECEIVED"), app_config)
    assert s["transfer_failed"] == 1.0 and s["card_block"] == 0.0


def test_rules_only_and_zero_concept_fallback(app_config):
    r = predict(_feat("CARD", "LOST"), app_config, ModelBundle())
    assert r.top.intent == "card_block"
    r0 = predict(_feat(), app_config, ModelBundle())
    assert r0.top.intent == "out_of_scope" and r0.rule_scores == {}


def test_combination_and_I8(app_config):
    clf = FakeClf({"transfer_failed": -0.1, "card_block": -2.5, "fraud_report": -4.0, "out_of_scope": -3.0})
    r = predict(_feat("DEBITED", "NOT_RECEIVED"), app_config, ModelBundle(intent_clf=clf))
    assert r.top.intent == "transfer_failed"
    assert all(r.top.confidence >= a.confidence for a in r.alternatives) and len(r.alternatives) == 2
    assert r.signature_matches and r.signature_matches[0][1] == "transfer_failed"
    r2 = predict(_feat(), app_config, ModelBundle(intent_clf=clf))  # no rules -> classifier only
    assert abs(r2.top.confidence - apply_temperature(clf.logits, 1.0)["transfer_failed"]) < 1e-5


def test_AT_03_5_fraud_always_critical(app_config):
    rng = random.Random(7)
    pool = sorted(app_config.concepts)
    for _ in range(500):
        cs = set(rng.sample(pool, rng.randint(0, len(pool) - 1))) | {"FRAUD_SIGNAL"}
        for intent in app_config.intents:
            assert urgency(intent, _hits(*cs), app_config)[0] == "CRITICAL"


def test_fraud_pair_and_high_never_lowered(app_config):
    assert urgency("out_of_scope", _hits("OTP", "ASKED_BY_CALLER"), app_config) == ("CRITICAL", ("pair:ASKED_BY_CALLER+OTP",))
    assert urgency("out_of_scope", _hits("LOST"), app_config)[0] == "HIGH"
    assert urgency("transfer_failed", _hits(), app_config) == ("HIGH", ("intent_default",))


def test_AT_17_3_temperature_improves_ece():
    rng = random.Random(3)
    logits, gold = [], []
    for _ in range(300):  # overconfident classifier: right 70% of the time with huge margins
        right = rng.random() < 0.7
        g = rng.choice("abc")
        top = g if right else rng.choice([x for x in "abc" if x != g])
        logits.append({k: (6.0 if k == top else 0.0) for k in "abc"})
        gold.append(g)
    t = fit_temperature(logits, gold)
    before = ece([apply_temperature(x, 1.0) for x in logits], gold)
    after = ece([apply_temperature(x, t) for x in logits], gold)
    assert t > 1.0 and after <= before
