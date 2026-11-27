"""STUB (WP-00), owned by WP-M4 after claim. Intent prediction (ADR-0009)."""

from __future__ import annotations

from farhang.intent.rules import urgency
from farhang.types import AppConfig, IntentFeatures, IntentResult, IntentScore, ModelBundle


def predict(features: IntentFeatures, cfg: AppConfig, models: ModelBundle) -> IntentResult:
    """Stub: always out_of_scope with confidence 1.0; alternatives padded with 0.0 (I-8)."""
    top = "out_of_scope"
    alts = tuple(IntentScore(intent=i, confidence=0.0) for i in sorted(cfg.intents) if i != top)[:2]
    urg, reasons = urgency(top, features.concepts, cfg)
    return IntentResult(top=IntentScore(intent=top, confidence=1.0), alternatives=alts,
                        clf_scores={}, rule_scores={}, urgency=urg, urgency_reasons=reasons,
                        signature_matches=())
