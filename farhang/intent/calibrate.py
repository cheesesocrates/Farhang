"""STUB (WP-00), owned by WP-M4 after claim. Temperature scaling (ADR-0010)."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence


def apply_temperature(logits: Mapping[str, float], t: float) -> dict[str, float]:
    """Softmax(logits / t)."""
    if not logits:
        return {}
    m = max(logits.values())
    ex = {k: math.exp((v - m) / t) for k, v in logits.items()}
    z = sum(ex.values())
    return {k: v / z for k, v in ex.items()}


def fit_temperature(logits: Sequence[Mapping[str, float]], gold: Sequence[str]) -> float:
    return 1.0
