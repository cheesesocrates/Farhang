"""WP-G1: GraphStore protocol conformance and core lookups (knowledge-graph §1, §6)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from farhang.graph.store import MemoryGraphStore
from farhang.types import GraphStore, OverlayEdge

PKT = timezone(timedelta(hours=5))


def _store() -> MemoryGraphStore:
    return MemoryGraphStore(
        variants={
            "pese": ("UR:paise", 0.91, "cluster"),
            "paise": ("UR:paise", 1.0, "seed"),
            "nhi": ("UR:nahi", 1.0, "seed"),
        },
        expresses={
            "paise": [("MONEY", 0.8, "seed")],
            "kat gaye": [("DEBITED", 0.9, "seed")],
            "mila nahi": [("NOT_RECEIVED", 0.95, "seed")],
        },
        keys={"ps": ["UR:paise"], "nh": ["UR:nahi"]},
        freq={"pese": 41, "paise": 100},
    )


def test_implements_protocol(mini_pack):
    assert isinstance(MemoryGraphStore(), GraphStore)
    assert isinstance(mini_pack.graph, GraphStore)


def test_canonical_of_and_normalisation():
    store = _store()
    assert store.canonical_of("pese") == ("UR:paise", 0.91, "cluster")
    assert store.canonical_of("  PESE  ") == ("UR:paise", 0.91, "cluster")
    assert store.canonical_of("unknown") is None


def test_surfaces_of_sorted_by_freq():
    members = _store().surfaces_of("UR:paise")
    assert members[0] == ("paise", 100, "seed")
    assert {name for name, _freq, _src in members} == {"pese", "paise"}


def test_concepts_of_sorted_by_weight():
    assert _store().concepts_of("kat gaye") == [("DEBITED", 0.9, "seed")]
    assert _store().concepts_of("nothing") == []


def test_phrases_longest_first_then_lexicographic():
    phrases = _store().phrases()
    lengths = [len(words) for words, _phrase in phrases]
    assert lengths == sorted(lengths, reverse=True)
    single = [phrase for words, phrase in phrases if len(words) == 1]
    assert single == sorted(single)


def test_clusters_by_key_and_lid_override():
    store = _store()
    assert store.clusters_by_key("ps") == ["UR:paise"]
    assert store.clusters_by_key("zz") == []
    assert store.lid_override("pese") is None
    store.add_edge(OverlayEdge(ts=datetime.now(PKT), pack="xx", edge="LID_OVERRIDE",
                               frm="Pese", to="EN", reviewer="r"))
    assert store.lid_override("pese") == "EN"


def test_stats_shape():
    stats = _store().stats()
    assert stats["surfaces"] == 3
    assert stats["canonicals"] == 2
    assert stats["phrases"] == 3
    assert stats["variant_edges"] == 3


def test_empty_store_is_usable():
    store = MemoryGraphStore()
    assert store.canonical_of("x") is None
    assert store.surfaces_of("UR:x") == []
    assert store.phrases() == []
    assert store.stats()["surfaces"] == 0
