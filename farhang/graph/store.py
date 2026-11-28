"""In-memory ``GraphStore`` (WP-G1, ADR-0006, BR-11, BR-12).

One store per pack holds the Surface/Canonical/Phrase layers and links to the shared
concept ids. ``graph.json`` is the on-disk form; ``load_store`` reads it and replays the
append-only human overlay (ADR-0017) so the in-memory graph always reflects human
corrections. Edge precedence is human > seed > cluster, with the latest human edge
winning (BR-11). All lookups are dict reads; nothing is written at request time.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

from pydantic import ValidationError

from farhang.types import AppConfig, EdgeSource, GraphStore, Lid, OverlayEdge

__all__ = [
    "GraphStore",
    "MemoryGraphStore",
    "OverlayEdge",
    "load_store",
    "overlay_path",
    "write_graph_json",
]

_RANK: dict[EdgeSource, int] = {"human": 0, "seed": 1, "cluster": 2}
_SOURCES = frozenset({"human", "seed", "cluster"})
_LIDS = frozenset({"UR", "EN", "OTH"})


def _norm(text: str) -> str:
    """Lower-case and collapse internal whitespace for keys and surface forms."""
    return " ".join(str(text).lower().split())


def _epoch(dt: datetime) -> float:
    """Comparable timestamp for mixed naive/aware datetimes (naive is treated as UTC)."""
    return (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt).timestamp()


class MemoryGraphStore:
    """Dict-backed ``GraphStore``.

    ``variants``: surface -> winning ``(cluster_id, weight, source)``.
    ``expresses``: canonical/phrase -> ``[(concept, weight, source)]``.
    ``keys``: phonetic key -> cluster ids.
    ``overrides``: surface -> ``Lid``.

    The richer ``freq``, ``canonicals``, ``translations`` and ``aliases`` maps are carried
    from ``graph.json`` so queries can describe nodes without re-reading the file.
    """

    def __init__(
        self,
        variants: dict[str, tuple[str, float, EdgeSource]] | None = None,
        expresses: dict[str, list[tuple[str, float, EdgeSource]]] | None = None,
        keys: dict[str, list[str]] | None = None,
        overrides: dict[str, Lid] | None = None,
        *,
        freq: Mapping[str, int] | None = None,
        canonicals: Mapping[str, tuple[str, str]] | None = None,
        translations: Mapping[str, Sequence[tuple[str, str]]] | None = None,
        aliases: Mapping[str, tuple[str, str]] | None = None,
    ) -> None:
        self.variants: dict[str, tuple[str, float, EdgeSource]] = {}
        self.expresses: dict[str, list[tuple[str, float, EdgeSource]]] = {}
        self.keys: dict[str, list[str]] = {k: list(v) for k, v in (keys or {}).items()}
        self.overrides: dict[str, Lid] = {k: cast(Lid, v) for k, v in (overrides or {}).items()}
        self.freq: dict[str, int] = {k: int(v) for k, v in (freq or {}).items()}
        self.canonicals: dict[str, tuple[str, str]] = dict(canonicals or {})
        self.translations: dict[str, list[tuple[str, str]]] = {
            k: list(v) for k, v in (translations or {}).items()
        }
        self.aliases: dict[str, tuple[str, str]] = dict(aliases or {})

        self._var_ts: dict[str, float] = {}
        self._surface_index: dict[str, list[tuple[str, int, EdgeSource]]] | None = None
        self._phrases_cache: list[tuple[tuple[str, ...], str]] | None = None

        for surface, (cluster, weight, source) in (variants or {}).items():
            self._apply_variant(surface, cluster, float(weight), cast(EdgeSource, source), None)
        for frm, links in (expresses or {}).items():
            for concept, weight, source in links:
                self._apply_express(frm, concept, float(weight), cast(EdgeSource, source))

    # ------------------------------------------------------------- internal writes
    def _outranks(
        self,
        key: str,
        weight: float,
        source: EdgeSource,
        ts: float | None,
        current: tuple[str, float, EdgeSource],
    ) -> bool:
        cur_source = current[2]
        if _RANK[source] != _RANK[cur_source]:
            return _RANK[source] < _RANK[cur_source]
        if source == "human":
            return ts is not None and ts >= self._var_ts.get(key, float("-inf"))
        return weight > current[1]

    def _apply_variant(
        self, surface: str, cluster: str, weight: float, source: EdgeSource, ts: float | None
    ) -> None:
        key = _norm(surface)
        if not key:
            return
        current = self.variants.get(key)
        if current is not None and not self._outranks(key, weight, source, ts, current):
            return
        self.variants[key] = (cluster, weight, source)
        if source == "human" and ts is not None:
            self._var_ts[key] = ts
        self._surface_index = None

    def _apply_express(self, frm: str, concept: str, weight: float, source: EdgeSource) -> None:
        key = _norm(frm)
        concept = str(concept)
        if not key or not concept:
            return
        links = self.expresses.setdefault(key, [])
        for i, (existing, cur_weight, cur_source) in enumerate(links):
            if existing != concept:
                continue
            if _RANK[source] != _RANK[cur_source]:
                if _RANK[source] < _RANK[cur_source]:
                    links[i] = (concept, weight, source)
            elif weight > cur_weight:
                links[i] = (concept, weight, source)
            self._phrases_cache = None
            return
        links.append((concept, weight, source))
        self._phrases_cache = None

    # ------------------------------------------------------------- GraphStore API
    def canonical_of(self, surface: str) -> tuple[str, float, EdgeSource] | None:
        """Winning ``(cluster_id, weight, source)`` for a surface, or ``None``."""
        return self.variants.get(_norm(surface))

    def surfaces_of(self, cluster_id: str) -> list[tuple[str, int, EdgeSource]]:
        """Surfaces of a cluster as ``(surface, freq, source)``, most frequent first."""
        if self._surface_index is None:
            index: dict[str, list[tuple[str, int, EdgeSource]]] = defaultdict(list)
            for surface, (cluster, _weight, source) in self.variants.items():
                index[cluster].append((surface, int(self.freq.get(surface, 1)), source))
            for members in index.values():
                members.sort(key=lambda item: (-item[1], item[0]))
            self._surface_index = dict(index)
        return list(self._surface_index.get(cluster_id, []))

    def concepts_of(self, canonical_or_phrase: str) -> list[tuple[str, float, EdgeSource]]:
        """Concepts a canonical or phrase expresses, highest weight first."""
        links = list(self.expresses.get(_norm(canonical_or_phrase), []))
        links.sort(key=lambda item: (-item[1], item[0]))
        return links

    def phrases(self) -> Sequence[tuple[tuple[str, ...], str]]:
        """All phrases as ``(token tuple, phrase)``, longest first then lexicographic."""
        if self._phrases_cache is None:
            phrases = [
                (tuple(key.split()), key) for key in self.expresses if key.split()
            ]
            phrases.sort(key=lambda item: (-len(item[0]), item[1]))
            self._phrases_cache = phrases
        return list(self._phrases_cache)

    def clusters_by_key(self, key: str) -> list[str]:
        """Cluster ids sharing a phonetic key (inference candidates)."""
        return list(self.keys.get(key, []))

    def lid_override(self, surface: str) -> Lid | None:
        """Human LID override for a surface, if any."""
        return self.overrides.get(_norm(surface))

    def add_edge(self, edge: OverlayEdge) -> None:
        """Apply one human overlay edge in memory (caller persists it first)."""
        if edge.edge == "VARIANT_OF":
            self._apply_variant(edge.frm, edge.to, 1.0, "human", _epoch(edge.ts))
        elif edge.edge == "EXPRESSES":
            self._apply_express(edge.frm, edge.to, 1.0, "human")
        else:
            if edge.to not in _LIDS:
                raise ValueError("overlay: lid: invalid value")
            self.overrides[_norm(edge.frm)] = cast(Lid, edge.to)

    def stats(self) -> dict[str, int]:
        """Counts for the packs endpoint and diagnostics."""
        canonicals = {cluster for cluster, _w, _s in self.variants.values()} | set(self.canonicals)
        return {
            "surfaces": len(self.variants),
            "canonicals": len(canonicals),
            "phrases": len(self.expresses),
            "keys": len(self.keys),
            "overrides": len(self.overrides),
            "variant_edges": len(self.variants),
            "expresses_edges": sum(len(links) for links in self.expresses.values()),
        }

    # ------------------------------------------------------------- extra reads
    def canonical_text(self, cluster_id: str) -> tuple[str, str] | None:
        """``(text, lid)`` for a cluster id, from ``canonicals`` or the id itself."""
        known = self.canonicals.get(cluster_id)
        if known is not None:
            return known
        text = str(cluster_id)
        if ":" in text:
            lid, surface = text.split(":", 1)
            return surface, lid
        return None

    def translations_of(self, canonical: str) -> list[tuple[str, str]]:
        """``TRANSLATES`` links ``(other_pack, other_canonical)`` for a canonical."""
        return list(self.translations.get(_norm(canonical), []))

    def aliases_of(self, surface: str) -> tuple[str, str] | None:
        """``(entity_id, entity_type)`` for a gazetteer surface, if known."""
        return self.aliases.get(_norm(surface))


def _canonical_json(data: Mapping[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"


def write_graph_json(path: Path, data: Mapping[str, Any]) -> None:
    """Write ``graph.json`` as canonical JSON (sorted keys, UTF-8, LF)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(_canonical_json(dict(data)))


def overlay_path(cfg: AppConfig, pack_id: str) -> Path:
    """Overlay file for a pack under the runtime state directory (ADR-0017)."""
    base = cfg.paths.state
    plural = base / "overlays" / f"{pack_id}.jsonl"
    singular = base / "overlay" / f"{pack_id}.jsonl"
    if not plural.exists() and singular.exists():
        return singular
    return plural


def _replay_overlay(store: MemoryGraphStore, path: Path) -> None:
    edges: list[tuple[int, OverlayEdge]] = []
    with path.open("r", encoding="utf-8") as handle:
        for number, raw in enumerate(handle, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError(f"overlay: line {number}: invalid json") from None
            try:
                edges.append((number, OverlayEdge.model_validate(payload)))
            except ValidationError:
                raise ValueError(f"overlay: line {number}: invalid edge") from None
    edges.sort(key=lambda item: (_epoch(item[1].ts), item[0]))
    for _, edge in edges:
        store.add_edge(edge)


def load_store(graph_json: Path, overlay: Path | None = None) -> MemoryGraphStore:
    """Load ``graph.json`` (built by ``scripts/build_graph.py``) and replay the overlay."""
    data = json.loads(Path(graph_json).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("graph.json: root: must be an object")

    surfaces: Mapping[str, Any] = data.get("surfaces") or {}
    freq = {
        str(name): int((entry or {}).get("freq", 1))
        for name, entry in surfaces.items()
        if isinstance(entry, dict)
    }
    canonicals = {
        str(cid): (str(body.get("text", "")), str(body.get("lid", "")))
        for cid, body in (data.get("canonicals") or {}).items()
        if isinstance(body, dict)
    }
    keys = {
        str(key): [str(cid) for cid in (ids or [])]
        for key, ids in (data.get("keys") or {}).items()
    }
    translations = {
        str(canonical): [(str(pack), str(other)) for pack, other in (links or [])]
        for canonical, links in (data.get("translations") or {}).items()
    }
    aliases = {
        str(surface): (str(body[0]), str(body[1]))
        for surface, body in (data.get("aliases") or {}).items()
        if isinstance(body, (list, tuple)) and len(body) >= 2
    }

    store = MemoryGraphStore(
        keys=keys,
        freq=freq,
        canonicals=canonicals,
        translations=translations,
        aliases=aliases,
    )

    variant_rows = list(data.get("variant_of") or [])
    variant_rows.sort(
        key=lambda row: (
            _RANK.get(str(row[3]), 9) if len(row) > 3 else 9,
            -float(row[2]) if len(row) > 2 else 0.0,
            str(row[0]),
            str(row[1]) if len(row) > 1 else "",
        )
    )
    for row in variant_rows:
        if len(row) < 4:
            raise ValueError("graph.json: variant_of: malformed row")
        surface, cluster, weight, source = str(row[0]), str(row[1]), float(row[2]), str(row[3])
        if source not in _SOURCES:
            raise ValueError("graph.json: variant_of: invalid source")
        store._apply_variant(surface, cluster, weight, cast(EdgeSource, source), None)

    for row in data.get("expresses") or []:
        if len(row) < 4:
            raise ValueError("graph.json: expresses: malformed row")
        frm, concept, weight, source = str(row[0]), str(row[1]), float(row[2]), str(row[3])
        if source not in _SOURCES:
            raise ValueError("graph.json: expresses: invalid source")
        store._apply_express(frm, concept, weight, cast(EdgeSource, source))

    if overlay is not None and Path(overlay).exists():
        _replay_overlay(store, Path(overlay))
    return store
