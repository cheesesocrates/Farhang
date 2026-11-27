"""STUB (WP-00), owned by WP-E5 after claim. Variant scoring."""

from __future__ import annotations

from farhang.types import Pack


def score_pair(a: str, b: str, pack: Pack) -> float:
    raise NotImplementedError("WP-E5")


def candidates(surface: str, pack: Pack, k: int = 5) -> list[tuple[str, float]]:
    return []
