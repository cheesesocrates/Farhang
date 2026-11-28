"""Stage 3: normalisation (WP-E5, ADR-0003, R-11).

Only UR-tagged tokens are normalised through the pack's variant graph: lookup first, then
phonetic-key inference above ``attach_threshold``, else ``unknown_variant`` (for the review
queue). Homographs are never inferred. EN tokens get lower-casing and the pack slang map;
OTH tokens pass through unchanged.
"""

from __future__ import annotations

from collections.abc import Sequence

from farhang.normalise.variants import candidates
from farhang.types import LidTag, NormToken, Pack, Token

__all__ = ["normalise"]


def normalise(tokens: Sequence[Token], tags: Sequence[LidTag], pack: Pack) -> list[NormToken]:
    attach = pack.thresholds.get("attach_threshold", 0.75)
    out: list[NormToken] = []
    for t, g in zip(tokens, tags):
        low = t.text.lower()
        if g.lid == "EN":
            if low in pack.slang_map:
                out.append(NormToken(idx=t.idx, text=t.text, lid="EN", norm=pack.slang_map[low], method="slang"))
            else:
                out.append(NormToken(idx=t.idx, text=t.text, lid="EN", norm=low, method="lower"))
            continue
        if g.lid == "OTH" or t.kind != "word":
            out.append(NormToken(idx=t.idx, text=t.text, lid=g.lid, norm=t.text, method="passthrough"))
            continue
        hit = pack.graph.canonical_of(low)
        if hit is not None and hit[0].startswith("UR:"):
            out.append(NormToken(idx=t.idx, text=t.text, lid="UR", norm=hit[0][3:], cluster=hit[0],
                                 score=hit[1], method="lookup"))
            continue
        if hit is not None:  # seed says it is an English word: keep UR tag, lower-case only
            out.append(NormToken(idx=t.idx, text=t.text, lid="UR", norm=low, method="lower"))
            continue
        cands = [] if low in pack.homographs else candidates(low, pack, k=2)
        if cands and cands[0][1] >= attach and (len(cands) == 1 or cands[0][1] - cands[1][1] > 0.05):
            cid, sc = cands[0]
            out.append(NormToken(idx=t.idx, text=t.text, lid="UR", norm=cid[3:], cluster=cid,
                                 score=round(sc, 4), method="inference"))
        else:
            out.append(NormToken(idx=t.idx, text=t.text, lid="UR", norm=low, method="unknown_variant", score=0.0))
    return out
