"""STUB (WP-00), owned by WP-G1 after claim. In-memory GraphStore."""

from __future__ import annotations

from collections.abc import Sequence

from farhang.types import EdgeSource, GraphStore, Lid, OverlayEdge

__all__ = ["GraphStore", "MemoryGraphStore", "OverlayEdge"]


class MemoryGraphStore:
    """Dict-backed GraphStore. ``variants``: surface -> (cluster_id, weight, source);
    ``expresses``: canonical/phrase -> [(concept, weight, source)];
    ``keys``: phonetic key -> [cluster ids]; ``overrides``: surface -> Lid."""

    def __init__(self, variants: dict[str, tuple[str, float, EdgeSource]] | None = None,
                 expresses: dict[str, list[tuple[str, float, EdgeSource]]] | None = None,
                 keys: dict[str, list[str]] | None = None,
                 overrides: dict[str, Lid] | None = None) -> None:
        self.variants = dict(variants or {})
        self.expresses = {k: list(v) for k, v in (expresses or {}).items()}
        self.keys = {k: list(v) for k, v in (keys or {}).items()}
        self.overrides = dict(overrides or {})

    def canonical_of(self, surface: str) -> tuple[str, float, EdgeSource] | None:
        return self.variants.get(surface)

    def surfaces_of(self, cluster_id: str) -> list[tuple[str, int, EdgeSource]]:
        return [(s, 1, v[2]) for s, v in self.variants.items() if v[0] == cluster_id]

    def concepts_of(self, canonical_or_phrase: str) -> list[tuple[str, float, EdgeSource]]:
        return list(self.expresses.get(canonical_or_phrase, []))

    def phrases(self) -> Sequence[tuple[tuple[str, ...], str]]:
        ph = [(tuple(p.split()), p) for p in self.expresses]
        return sorted(ph, key=lambda x: (-len(x[0]), x[1]))

    def clusters_by_key(self, key: str) -> list[str]:
        return list(self.keys.get(key, []))

    def lid_override(self, surface: str) -> Lid | None:
        return self.overrides.get(surface)

    def add_edge(self, edge: OverlayEdge) -> None:
        if edge.edge == "VARIANT_OF":
            self.variants[edge.frm] = (edge.to, 1.0, "human")
        elif edge.edge == "EXPRESSES":
            self.expresses.setdefault(edge.frm, []).append((edge.to, 1.0, "human"))
        else:
            self.overrides[edge.frm] = edge.to  # type: ignore[assignment]

    def stats(self) -> dict[str, int]:
        return {"surfaces": len(self.variants), "phrases": len(self.expresses),
                "keys": len(self.keys), "overrides": len(self.overrides)}
