"""Concept-signature scores and urgency (WP-M4, ADR-0009 §2, BR-02, BR-03).

Rule score per intent: base = 1 if any required concept set is a subset of the found
concepts, else 0; plus 0.1 x (optional found / optional count) when base > 0, capped at 1.
Urgency never comes from these scores: fraud concepts or fraud pairs force CRITICAL; high
concepts raise to at least HIGH; the intent default is never lowered.
"""

from __future__ import annotations

from collections.abc import Sequence

from farhang.types import AppConfig, ConceptHit, Urgency

__all__ = ["rule_scores", "signature_matches", "urgency"]

_RANK = {"NORMAL": 0, "HIGH": 1, "CRITICAL": 2}


def signature_matches(concepts: Sequence[ConceptHit], cfg: AppConfig) -> list[tuple[str, str, float]]:
    """(concept set "A+B", intent, score) for every required set fully present."""
    found = {c.concept for c in concepts}
    out: list[tuple[str, str, float]] = []
    for iid in sorted(cfg.intents):
        d = cfg.intents[iid]
        for req in d.signature_required:
            if req and req <= found:
                opt = d.signature_optional
                score = min(1.0, 1.0 + 0.1 * len(opt & found) / max(1, len(opt)))
                out.append(("+".join(sorted(req)), iid, round(score, 4)))
    return out


def rule_scores(concepts: Sequence[ConceptHit], cfg: AppConfig) -> dict[str, float]:
    """Raw per-intent rule scores in [0, 1] (0 for intents with no matching signature)."""
    scores = {iid: 0.0 for iid in cfg.intents}
    found = {c.concept for c in concepts}
    for iid, d in cfg.intents.items():
        if any(req and req <= found for req in d.signature_required):
            opt = d.signature_optional
            scores[iid] = min(1.0, 1.0 + 0.1 * len(opt & found) / max(1, len(opt))) if opt else 1.0
    return scores


def urgency(top_intent: str, concepts: Sequence[ConceptHit], cfg: AppConfig) -> tuple[Urgency, tuple[str, ...]]:
    found = {c.concept for c in concepts}
    reasons: list[str] = [f"concept:{c}" for c in sorted(found & cfg.fraud_concepts)]
    reasons += [f"pair:{'+'.join(sorted(p))}" for p in cfg.fraud_pairs if p <= found]
    if reasons:
        return "CRITICAL", tuple(reasons)
    default: Urgency = cfg.intents[top_intent].default_urgency if top_intent in cfg.intents else "NORMAL"
    high = sorted(found & cfg.high_concepts)
    if high and _RANK[default] < _RANK["HIGH"]:
        return "HIGH", tuple(f"concept:{c}" for c in high)
    return default, ("intent_default",)
