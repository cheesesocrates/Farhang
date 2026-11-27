"""STUB (WP-00), owned by WP-E3 after claim. Deterministic LID rule layer (ADR-0004)."""

from __future__ import annotations

from farhang.types import LidTag, Pack, Token

_RULE_KINDS = {"number", "amount", "url", "hashtag", "mention", "laughter", "emoji", "placeholder", "punct"}


def rule_tag(token: Token, pack: Pack) -> LidTag | None:
    """OTH for conventions, UR for Arabic script, override from graph; None => tagger."""
    if token.kind in _RULE_KINDS:
        return LidTag(idx=token.idx, lid="OTH", p=1.0, source="rule", rule=token.kind)
    if token.kind == "arabic_script":
        return LidTag(idx=token.idx, lid="UR", p=1.0, source="rule", rule="script_arabic")
    ov = pack.graph.lid_override(token.text.lower())
    if ov is not None:
        return LidTag(idx=token.idx, lid=ov, p=1.0, source="override", rule="override")
    return None
