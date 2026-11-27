"""Stage 0: Unicode ingest with offsets into the original request text."""

from __future__ import annotations

import unicodedata

from farhang.types import Prepared


def prepare(text: str) -> Prepared:
    """NFC-normalise ``text`` and keep a map from normalised indices to original indices.

    The text is split into segments that each start with a combining-class-0 character;
    NFC never composes across such a boundary, so each segment normalises independently
    and every output character maps to its segment's start in the original.
    """
    out: list[str] = []
    starts: list[int] = []
    seg_start = 0
    for i in range(1, len(text) + 1):
        if i == len(text) or unicodedata.combining(text[i]) == 0:
            seg = unicodedata.normalize("NFC", text[seg_start:i])
            out.append(seg)
            starts.extend([seg_start] * len(seg))
            seg_start = i
    normalised = "".join(out)
    return Prepared(original=text, text=normalised, offset_map=tuple(starts + [len(text)]))
