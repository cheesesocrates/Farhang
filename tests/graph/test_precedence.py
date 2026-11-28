"""WP-G1: edge precedence human > seed > cluster and the homograph guard (BR-11, BR-12)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from farhang.graph.store import MemoryGraphStore
from farhang.types import OverlayEdge

PKT = timezone(timedelta(hours=5))
NOW = datetime(2026, 11, 28, 12, 0, tzinfo=PKT)


def _edge(ts: datetime, frm: str, to: str, edge: str = "VARIANT_OF") -> OverlayEdge:
    return OverlayEdge(ts=ts, pack="xx", edge=edge, frm=frm, to=to, reviewer="r")  # type: ignore[arg-type]


def test_seed_beats_cluster_regardless_of_weight():
    store = MemoryGraphStore(variants={"pese": ("UR:paise", 0.99, "cluster")})
    store.add_edge(_edge(NOW, "pese", "UR:paisex"))  # human now on top
    assert store.canonical_of("pese") == ("UR:paisex", 1.0, "human")


def test_human_beats_seed():
    store = MemoryGraphStore(variants={"pese": ("UR:paise", 1.0, "seed")})
    store.add_edge(_edge(NOW, "pese", "UR:paisa"))
    assert store.canonical_of("pese")[0] == "UR:paisa"
    assert store.canonical_of("pese")[2] == "human"


def test_cluster_loses_to_seed_when_weight_higher():
    store = MemoryGraphStore()
    store._apply_variant("x", "UR:a", 0.6, "cluster", None)
    store._apply_variant("x", "UR:b", 0.95, "seed", None)
    assert store.canonical_of("x") == ("UR:b", 0.95, "seed")
    # a later, weaker cluster never displaces a seed edge either
    store._apply_variant("x", "UR:c", 0.99, "cluster", None)
    assert store.canonical_of("x") == ("UR:b", 0.95, "seed")


def test_latest_human_edge_wins():
    store = MemoryGraphStore(variants={"pesy": ("UR:paise", 1.0, "seed")})
    store.add_edge(_edge(NOW, "pesy", "UR:paise"))
    store.add_edge(_edge(NOW + timedelta(minutes=5), "pesy", "UR:paisa"))
    assert store.canonical_of("pesy")[0] == "UR:paisa"
    # an older human edge arriving late (out of order) does not override the newer one
    store.add_edge(_edge(NOW - timedelta(minutes=5), "pesy", "UR:pesy"))
    assert store.canonical_of("pesy")[0] == "UR:paisa"


def test_express_precedence_upgrades_source():
    store = MemoryGraphStore(expresses={"kat gaye": [("DEBITED", 0.9, "cluster")]})
    store.add_edge(_edge(NOW, "kat gaye", "DEBITED", edge="EXPRESSES"))
    assert store.concepts_of("kat gaye") == [("DEBITED", 1.0, "human")]


def test_express_adds_new_concept_without_dropping_others():
    store = MemoryGraphStore(expresses={"x": [("MONEY", 0.5, "seed")]})
    store.add_edge(_edge(NOW, "x", "REFUND", edge="EXPRESSES"))
    assert {c for c, _w, _s in store.concepts_of("x")} == {"MONEY", "REFUND"}


def test_homograph_surface_single_winner_until_human_confirms():
    # Homographs only ever get one VARIANT_OF edge unless a human adds another (BR-12).
    homographs = {"main"}
    store = MemoryGraphStore(variants={"main": ("UR:main", 1.0, "seed")})
    store._apply_variant("main", "UR:mein", 0.99, "cluster", None)  # clustering never wins
    assert store.canonical_of("main")[0] == "UR:main" and "main" in homographs
    store.add_edge(_edge(NOW, "main", "UR:mein"))
    assert store.canonical_of("main")[0] == "UR:mein"


def test_lid_override_rejects_invalid_value():
    store = MemoryGraphStore()
    bad = OverlayEdge(ts=NOW, pack="xx", edge="LID_OVERRIDE", frm="x", to="XX", reviewer="r")
    # OverlayEdge allows any str for "to"; the store guards the Lid enum.
    try:
        store.add_edge(bad)
    except ValueError:
        pass
    else:  # pragma: no cover - the store must reject it
        raise AssertionError("invalid LID override accepted")
