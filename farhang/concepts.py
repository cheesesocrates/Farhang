"""STUB (WP-00), owned by WP-M2 after claim. Concept extraction."""

from __future__ import annotations

from collections.abc import Sequence

from farhang.types import AppConfig, ConceptHit, NormToken, Pack


def extract(tokens: Sequence[NormToken], pack: Pack, cfg: AppConfig) -> list[ConceptHit]:
    return []
