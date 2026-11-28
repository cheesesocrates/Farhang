"""WP-G1: load a synthetic 50k-surface graph in under 2 s (NFR-02, R-34)."""

from __future__ import annotations

import time

import pytest

from farhang.graph.store import load_store, write_graph_json


def _synthetic_graph(n_surfaces: int = 50_000) -> dict:
    surfaces = {}
    canonicals = {}
    variant_of = []
    keys: dict[str, list[str]] = {}
    expresses = []
    for i in range(n_surfaces):
        surface = f"surf{i:05d}"
        cluster = f"UR:canon{i // 4:05d}"
        surfaces[surface] = {"freq": i % 500 + 1, "script": "latin"}
        if i % 4 == 0:
            canonicals[cluster] = {"text": f"canon{i // 4:05d}", "lid": "UR"}
            keys.setdefault(f"k{i % 20000:05d}", []).append(cluster)
            expresses.append([f"canon{i // 4:05d}", f"CONCEPT{i % 50}", 0.9, "seed"])
        variant_of.append([surface, cluster, 0.9, "cluster", i % 500 + 1])
    return {"pack": "synthetic-50k", "version": "1.0", "surfaces": surfaces,
            "canonicals": canonicals, "variant_of": variant_of, "phrases": [],
            "expresses": expresses, "keys": keys}


@pytest.mark.slow
def test_load_50k_surfaces_under_2s(tmp_path):
    path = tmp_path / "graph.json"
    write_graph_json(path, _synthetic_graph())
    start = time.perf_counter()
    store = load_store(path)
    elapsed = time.perf_counter() - start
    assert store.stats()["surfaces"] == 50_000
    assert store.canonical_of("surf49999") is not None
    assert elapsed < 2.0, f"load took {elapsed:.2f}s (limit 2.0s)"
