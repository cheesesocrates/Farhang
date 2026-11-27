"""Temperature scaling (WP-M4, ADR-0010)."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

__all__ = ["apply_temperature", "ece", "fit_temperature"]


def apply_temperature(logits: Mapping[str, float], t: float) -> dict[str, float]:
    """softmax(logits / t); ``t`` > 0."""
    if not logits:
        return {}
    t = max(t, 1e-6)
    m = max(logits.values())
    ex = {k: math.exp((v - m) / t) for k, v in logits.items()}
    z = sum(ex.values())
    return {k: v / z for k, v in ex.items()}


def _nll(logits: Sequence[Mapping[str, float]], gold: Sequence[str], t: float) -> float:
    total = 0.0
    for lg, g in zip(logits, gold):
        total -= math.log(max(apply_temperature(lg, t).get(g, 0.0), 1e-12))
    return total / max(len(gold), 1)


def fit_temperature(logits: Sequence[Mapping[str, float]], gold: Sequence[str]) -> float:
    """Temperature minimising dev NLL over a fixed grid 0.25..5.0 (deterministic)."""
    if not logits:
        return 1.0
    grid = [round(0.25 + 0.05 * i, 2) for i in range(96)]
    return min(grid, key=lambda t: (_nll(logits, gold, t), abs(t - 1.0)))


def ece(probs: Sequence[Mapping[str, float]], gold: Sequence[str], bins: int = 15) -> float:
    """Expected calibration error of the top prediction."""
    buckets: list[list[tuple[float, bool]]] = [[] for _ in range(bins)]
    for p, g in zip(probs, gold):
        top = max(p, key=lambda k: p[k])
        buckets[min(int(p[top] * bins), bins - 1)].append((p[top], top == g))
    n = max(len(gold), 1)
    return sum(len(b) / n * abs(sum(c for c, _ in b) / len(b) - sum(o for _, o in b) / len(b)) for b in buckets if b)
