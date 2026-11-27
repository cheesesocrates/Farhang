"""Stage 5: concept extraction (WP-M2, FR-15, R-16).

Longest-first phrase matching over normalised tokens using the pack graph's phrases
(single words are phrases of length 1). A token is used by at most one phrase. Between two
phrase tokens one gap token is allowed if it is punctuation/OTH or one of the pack's
homographs (particles such as "ho"/"hai" live in the pack, not in code). A phrase linked to
several concepts yields one hit per concept with the same token indices. Concepts unknown
to ``cfg`` are skipped (I-9).
"""

from __future__ import annotations

from collections.abc import Sequence

from farhang.types import AppConfig, ConceptHit, NormToken, Pack

__all__ = ["extract"]


def _match_at(norms: list[str], used: list[bool], gap_ok: list[bool], start: int,
              phrase: tuple[str, ...]) -> list[int] | None:
    if used[start] or norms[start] != phrase[0]:
        return None
    idxs = [start]
    pos = start + 1
    gaps = 0
    for word in phrase[1:]:
        if pos < len(norms) and not used[pos] and norms[pos] == word:
            idxs.append(pos)
            pos += 1
        elif (gaps == 0 and pos + 1 < len(norms) and gap_ok[pos] and not used[pos + 1]
              and norms[pos + 1] == word):
            gaps += 1
            idxs.append(pos + 1)
            pos += 2
        else:
            return None
    return idxs


def extract(tokens: Sequence[NormToken], pack: Pack, cfg: AppConfig) -> list[ConceptHit]:
    norms = [t.norm.lower() for t in tokens]
    gap_ok = [t.lid == "OTH" or n in pack.homographs for t, n in zip(tokens, norms)]
    used = [False] * len(tokens)
    hits: list[ConceptHit] = []
    for words, phrase in pack.graph.phrases():  # longest first
        if not words:
            continue
        concepts = [(c, w, s) for c, w, s in pack.graph.concepts_of(phrase) if c in cfg.concepts]
        if not concepts:
            continue
        for start in range(len(norms)):
            idxs = _match_at(norms, used, gap_ok, start, words)
            if idxs is None:
                continue
            for i in idxs:
                used[i] = True
            tidx = tuple(tokens[i].idx for i in idxs)
            hits.extend(ConceptHit(concept=c, phrase=phrase, token_idxs=tidx, weight=w, source=s)
                        for c, w, s in concepts)
    return sorted(hits, key=lambda h: (h.token_idxs[0], h.concept))
