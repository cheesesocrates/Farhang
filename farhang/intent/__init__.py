"""Stage 6: intent + urgency (WP-M4, ADR-0009, ADR-0010).

p = alpha * p_clf_calibrated + (1 - alpha) * p_rules, renormalised; when no signature
matches, p = p_clf_calibrated. p_rules is softmax(rule scores / 0.5) over all intents, used
only when at least one intent has a base score. Without a classifier (rules-only), p = p_rules
when rules fire, else ``out_of_scope``. Urgency is computed separately (rules.urgency).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from farhang.intent.calibrate import apply_temperature
from farhang.intent.rules import rule_scores, signature_matches, urgency
from farhang.log import get_logger
from farhang.types import AppConfig, IntentFeatures, IntentResult, IntentScore, ModelBundle

__all__ = ["load_bundle", "predict"]

_LOG = get_logger("farhang.intent")
_RULE_T = 0.5


def _softmax(scores: dict[str, float], t: float) -> dict[str, float]:
    m = max(scores.values())
    ex = {k: math.exp((v - m) / t) for k, v in scores.items()}
    z = sum(ex.values())
    return {k: v / z for k, v in ex.items()}


def predict(features: IntentFeatures, cfg: AppConfig, models: ModelBundle) -> IntentResult:
    intents = sorted(cfg.intents)
    raw_rules = rule_scores(features.concepts, cfg)
    rules_fire = any(v > 0 for v in raw_rules.values())
    p_rules = _softmax(raw_rules, _RULE_T) if rules_fire else {i: 0.0 for i in intents}

    clf: dict[str, float] = {}
    if models.intent_clf is not None:
        logits = models.intent_clf.predict_logits(features)
        cal = apply_temperature(logits, models.temperature)
        clf = {i: cal.get(i, 0.0) for i in intents}

    if clf and rules_fire:
        a = cfg.combine_alpha
        p = {i: a * clf[i] + (1 - a) * p_rules[i] for i in intents}
    elif clf:
        p = dict(clf)
    elif rules_fire:
        p = dict(p_rules)
    else:
        p = {i: (1.0 if i == "out_of_scope" else 0.0) for i in intents}
    z = sum(p.values()) or 1.0
    p = {i: v / z for i, v in p.items()}

    ranked = sorted(intents, key=lambda i: (-p[i], i))
    top = IntentScore(intent=ranked[0], confidence=round(p[ranked[0]], 6))
    alts = tuple(IntentScore(intent=i, confidence=round(p[i], 6)) for i in ranked[1:3])
    urg, reasons = urgency(top.intent, features.concepts, cfg)
    return IntentResult(top=top, alternatives=alts,
                        clf_scores={i: round(v, 6) for i, v in clf.items()},
                        rule_scores={i: round(v, 6) for i, v in raw_rules.items() if v > 0},
                        urgency=urg, urgency_reasons=reasons,
                        signature_matches=tuple(signature_matches(features.concepts, cfg)))


def load_bundle(models_dir: Path, domain: str = "banking") -> ModelBundle:
    """Load the intent classifier and calibration if present; empty bundle otherwise."""
    d = models_dir / "intent" / domain
    if not (d / "classifier.pkl").exists():
        _LOG.info("no intent classifier; rules-only", extra={"stage": "intent"})
        return ModelBundle()
    from farhang.intent.classifier import load_classifier

    temp = 1.0
    if (d / "calibration.json").exists():
        temp = float(json.loads((d / "calibration.json").read_text(encoding="utf-8")).get("temperature", 1.0))
    meta = {}
    if (d / "model_card.json").exists():
        card = json.loads((d / "model_card.json").read_text(encoding="utf-8"))
        meta = {"intent_model": str(card.get("name", "")), "intent_sha256": str(card.get("sha256", ""))}
    return ModelBundle(intent_clf=load_classifier(d / "classifier.pkl"), temperature=temp, meta=meta)
