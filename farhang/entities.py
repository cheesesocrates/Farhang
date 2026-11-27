"""STUB (WP-00), owned by WP-E7 after claim. Entities, amounts, dates."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from farhang.types import EntityMatch, NormToken, Pack


def resolve(tokens: Sequence[NormToken], pack: Pack, now: datetime) -> list[EntityMatch]:
    return []
