"""Graph store and queries (WP-G1, ADR-0006).

Convenience re-exports; the canonical access points remain ``farhang.graph.store`` and
``farhang.graph.queries`` as named in ``data-contracts.md`` §4.
"""

from __future__ import annotations

from farhang.graph.queries import explain_surface, path_for
from farhang.graph.store import (GraphStore, MemoryGraphStore, OverlayEdge, load_store,
                                 overlay_path, write_graph_json)

__all__ = [
    "GraphStore",
    "MemoryGraphStore",
    "OverlayEdge",
    "explain_surface",
    "load_store",
    "overlay_path",
    "path_for",
    "write_graph_json",
]
