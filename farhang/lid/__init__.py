"""STUB (WP-00), owned by WP-E4 after claim. LID: rules, then tagger."""

from __future__ import annotations

from collections.abc import Sequence

from farhang.lid.rules import rule_tag
from farhang.types import LidTag, Pack, Token


def tag(tokens: Sequence[Token], pack: Pack) -> list[LidTag]:
    """Rules first; remaining tokens get a placeholder EN tag until the CRF lands."""
    out: list[LidTag] = []
    for t in tokens:
        r = rule_tag(t, pack)
        out.append(r if r is not None else LidTag(idx=t.idx, lid="EN", p=0.5, source="crf"))
    return out
