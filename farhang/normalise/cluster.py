"""Offline variant clustering; homograph filtering is the graph builder's responsibility."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from types import SimpleNamespace

from farhang.normalise.variants import score_pair
from farhang.types import PhoneticRules


def build_clusters(
    surfaces: Iterable[str],
    pairs: Iterable[tuple[str, str]],
    weights: Sequence[float] | None = None,
    *,
    threshold: float = 0.75,
    freq: Mapping[str, int] | None = None,
    rules: PhoneticRules | None = None,
    split_threshold: float | None = None,
) -> dict[str, list[str]]:
    """Group candidate edges and split chains with weak internal links.

    ``threshold`` defaults to the preset attach threshold (0.75); callers should
    supply their pack's edge threshold, weights, rules and split threshold.
    Without a separate split threshold, the edge threshold is also used for the
    pairwise guard. Frequencies default to zero. Homographs must be excluded by
    the caller before cluster edges are written (BR-12).
    """
    nodes = sorted(set(surfaces))
    node_set = set(nodes)
    pack = SimpleNamespace(
        weights=tuple(weights) if weights is not None else (0.30, 0.30, 0.25, 0.15),
        phonetic=rules if rules is not None else PhoneticRules(substitutions=()),
    )
    minimum = threshold if split_threshold is None else split_threshold
    scores: dict[tuple[str, str], float] = {}

    def similarity(a: str, b: str) -> float:
        key = tuple(sorted((a, b)))
        if key not in scores:
            scores[key] = score_pair(key[0], key[1], pack)
        return scores[key]

    adjacency = {node: set() for node in nodes}
    for a, b in pairs:
        if a in node_set and b in node_set and a != b and similarity(a, b) >= threshold:
            adjacency[a].add(b)
            adjacency[b].add(a)

    components: list[list[str]] = []
    unseen = set(nodes)
    while unseen:
        start = min(unseen)
        unseen.remove(start)
        pending = [start]
        component = []
        while pending:
            node = pending.pop()
            component.append(node)
            neighbours = adjacency[node] & unseen
            unseen.difference_update(neighbours)
            pending.extend(sorted(neighbours, reverse=True))
        components.append(sorted(component))

    groups: list[tuple[str, ...]] = []
    for component in components:
        # Average-linkage agglomeration with a minimum-link guard ensures every
        # resulting group satisfies the split threshold, including non-edges.
        parts = [(node,) for node in component]
        while True:
            choices = []
            for i, left in enumerate(parts):
                for j in range(i + 1, len(parts)):
                    right = parts[j]
                    links = [similarity(a, b) for a in left for b in right]
                    if min(links) >= minimum:
                        choices.append((-sum(links) / len(links), left, right, i, j))
            if not choices:
                break
            _, left, right, i, j = min(choices)
            parts = [part for k, part in enumerate(parts) if k not in (i, j)]
            parts.append(tuple(sorted(left + right)))
            parts.sort()
        groups.extend(parts)

    counts = freq if freq is not None else {}
    result = {}
    for group in groups:
        canonical = min(group, key=lambda member: (-counts.get(member, 0), member))
        result[f"UR:{canonical}"] = list(group)
    return dict(sorted(result.items()))
