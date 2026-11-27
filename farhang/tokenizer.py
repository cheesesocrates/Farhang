"""STUB (WP-00), owned by WP-E1 after claim. Single system tokenizer (ADR-0002)."""

from __future__ import annotations

import re
from collections.abc import Sequence

from farhang.types import Token, TokenKind

TOKENIZER_VERSION = "0.0-stub"

_RX = re.compile(r"<[A-Z]+_\d+>|\w+|[^\w\s]", re.UNICODE)


def _kind(t: str) -> TokenKind:
    if t.startswith("<") and t.endswith(">") and len(t) > 2:
        return "placeholder"
    if t.isdigit():
        return "number"
    if re.fullmatch(r"\w+", t):
        return "word"
    return "punct"


def tokenize(masked_text: str, offset_map: Sequence[int]) -> list[Token]:
    """Split masked text into tokens; offsets map back to the original via ``offset_map``."""
    out: list[Token] = []
    for i, m in enumerate(_RX.finditer(masked_text)):
        out.append(Token(idx=i, text=m.group(), start=offset_map[m.start()],
                         end=offset_map[m.end()], kind=_kind(m.group())))
    return out


def tokenize_plain(text: str) -> list[str]:
    """Strings only, identity offsets (for data tools)."""
    return [t.text for t in tokenize(text, range(len(text) + 1))]
