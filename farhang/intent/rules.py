"""STUB (WP-00), owned by WP-M4 after claim. Concept-signature scores and urgency."""

from __future__ import annotations

from collections.abc import Sequence

from farhang.types import AppConfig, ConceptHit, Urgency


def rule_scores(concepts: Sequence[ConceptHit], cfg: AppConfig) -> dict[str, float]:
    return {}


def urgency(top_intent: str, concepts: Sequence[ConceptHit], cfg: AppConfig) -> tuple[Urgency, tuple[str, ...]]:
    present = {c.concept for c in concepts}
    if present & cfg.fraud_concepts or any(p <= present for p in cfg.fraud_pairs):
        return "CRITICAL", ("concept:fraud",)
    d = cfg.intents[top_intent].default_urgency if top_intent in cfg.intents else "NORMAL"
    return d, ("intent_default",)
