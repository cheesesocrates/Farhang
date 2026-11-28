"""Concept-signature scores and urgency (WP-M4, ADR-0009 §2, BR-02, BR-03).

Rule score per intent (ADR-0009 §2, specificity amendment 2026-11-28): for every required
concept set fully present, 0.7 + 0.15 x min(set size, 2), i.e. 0.85 for a one-concept set and
1.0 for a two-concept set, so the most specific matching signature wins a tie ("balance kam hua"
+ NOT_RECEIVED is a failed transfer, not a balance question). Optional concepts add up to 0.05
but never lift a one-concept match to a two-concept one. 0 when no set matches.
Urgency never comes from these scores: fraud concepts or fraud pairs force CRITICAL; high
concepts raise to at least HIGH; the intent default is never lowered.
"""

from __future__ import annotations

from collections.abc import Sequence

from farhang.types import AppConfig, ConceptHit, Urgency

__all__ = ["rule_scores", "signature_matches", "urgency"]

_RANK = {"NORMAL": 0, "HIGH": 1, "CRITICAL": 2}


def _set_score(req: frozenset[str] | set[str], opt: set[str] | frozenset[str], found: set[str]) -> float:
    base = 0.7 + 0.15 * min(len(req), 2)
    bonus = 0.05 * len(opt & found) / len(opt) if opt else 0.0
    return min(1.0, base + bonus) if len(req) >= 2 else min(0.9, base + bonus)


def signature_matches(concepts: Sequence[ConceptHit], cfg: AppConfig) -> list[tuple[str, str, float]]:
    """(concept set "A+B", intent, score) for every required set fully present."""
    found = {c.concept for c in concepts}
    out: list[tuple[str, str, float]] = []
    for iid in sorted(cfg.intents):
        d = cfg.intents[iid]
        for req in d.signature_required:
            if req and req <= found:
                out.append(("+".join(sorted(req)), iid, round(_set_score(req, d.signature_optional, found), 4)))
    return out


def rule_scores(concepts: Sequence[ConceptHit], cfg: AppConfig) -> dict[str, float]:
    """Raw per-intent rule scores in [0, 1] (0 for intents with no matching signature)."""
    scores = {iid: 0.0 for iid in cfg.intents}
    found = {c.concept for c in concepts}
    for iid, d in cfg.intents.items():
        matched = [_set_score(req, d.signature_optional, found) for req in d.signature_required if req and req <= found]
        if matched:
            scores[iid] = max(matched)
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
