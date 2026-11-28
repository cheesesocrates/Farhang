"""Deterministic language-ID rules for token conventions (ADR-0004)."""

from __future__ import annotations

import re

from farhang.types import LidTag, Pack, Token

_RULE_KINDS = frozenset({"number", "amount", "url", "hashtag", "mention", "laughter", "emoji", "placeholder", "punct"})
_DEFAULT_LAUGHTER = (r"(ha){2,}h?", r"(he){2,}", r"lol+", r"lmao+", r"xd+")


def rule_tag(token: Token, pack: Pack) -> LidTag | None:
    """Tag conventions and explicit overrides; leave other words to the model."""
    if token.kind in _RULE_KINDS:
        return LidTag(idx=token.idx, lid="OTH", p=1.0, source="rule", rule=token.kind)
    if token.kind == "arabic_script":
        return LidTag(idx=token.idx, lid="UR", p=1.0, source="rule", rule="script_arabic")
    if any(re.fullmatch(pattern, token.text, flags=re.IGNORECASE)
           for pattern in (pack.laughter_patterns or _DEFAULT_LAUGHTER)):
        return LidTag(idx=token.idx, lid="OTH", p=1.0, source="rule", rule="laughter")
    override = pack.graph.lid_override(token.text)
    if override is not None:
        return LidTag(idx=token.idx, lid=override, p=1.0, source="override", rule="override")
    return None
