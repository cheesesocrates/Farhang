"""STUB (WP-00), owned by WP-E5 after claim. Normalisation (ADR-0003)."""

from __future__ import annotations

from collections.abc import Sequence

from farhang.types import LidTag, NormToken, Pack, Token


def normalise(tokens: Sequence[Token], tags: Sequence[LidTag], pack: Pack) -> list[NormToken]:
    """Stub: EN tokens lower-cased/slang, everything else passthrough."""
    out: list[NormToken] = []
    for t, g in zip(tokens, tags):
        if g.lid == "EN":
            low = t.text.lower()
            if low in pack.slang_map:
                out.append(NormToken(idx=t.idx, text=t.text, lid="EN", norm=pack.slang_map[low], method="slang"))
            else:
                out.append(NormToken(idx=t.idx, text=t.text, lid="EN", norm=low, method="lower"))
        else:
            out.append(NormToken(idx=t.idx, text=t.text, lid=g.lid, norm=t.text, method="passthrough"))
    return out
