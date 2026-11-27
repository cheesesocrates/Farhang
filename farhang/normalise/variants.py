"""Variant scoring and candidate search (WP-E5, DESIGN §6.2.2).

Without corpus embeddings (WP-G1 build), the context and LID terms of the edge score are
neutral (0.5), so ranking is driven by key match and edit similarity, weighted by the
pack's w1..w4.
"""

from __future__ import annotations

from farhang.normalise.phonetic import phonetic_key
from farhang.types import Pack


def _edit_sim(a: str, b: str) -> float:
    if a == b:
        return 1.0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return 1.0 - prev[-1] / max(len(a), len(b), 1)


def score_pair(a: str, b: str, pack: Pack) -> float:
    """score = w1*key_match + w2*(1-ned) + w3*context + w4*lid_agreement, normalised to [0,1]."""
    w1, w2, w3, w4 = pack.weights
    key = 1.0 if phonetic_key(a, pack.phonetic) == phonetic_key(b, pack.phonetic) else 0.0
    total = (w1 + w2 + w3 + w4) or 1.0
    return (w1 * key + w2 * _edit_sim(a.lower(), b.lower()) + w3 * 0.5 + w4 * 0.5) / total


def candidates(surface: str, pack: Pack, k: int = 5) -> list[tuple[str, float]]:
    """Clusters sharing the surface's phonetic key, scored against the cluster canonical."""
    key = phonetic_key(surface, pack.phonetic)
    scored = [(cid, score_pair(surface, cid.split(":", 1)[1], pack)) for cid in pack.graph.clusters_by_key(key)]
    return sorted(scored, key=lambda x: (-x[1], x[0]))[:k]
