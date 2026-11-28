"""WP-G1: canonical graph.json read/write and overlay replay (knowledge-graph §2, ADR-0017)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from farhang.config import load_config
from farhang.graph.store import load_store, overlay_path, write_graph_json
from farhang.types import OverlayEdge

PKT = timezone(timedelta(hours=5))
ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]


def _graph() -> dict:
    return {
        "pack": "xx-mini",
        "version": "0.1",
        "surfaces": {"pese": {"freq": 41, "script": "latin"},
                     "paise": {"freq": 100, "script": "latin"}},
        "canonicals": {"UR:paise": {"text": "paise", "lid": "UR"}},
        "variant_of": [["pese", "UR:paise", 0.91, "cluster", 41],
                       ["paise", "UR:paise", 1.0, "seed", 100]],
        "phrases": [["kat gaye", ["kat", "gaye"]]],
        "expresses": [["kat gaye", "DEBITED", 0.9, "seed"]],
        "keys": {"ps": ["UR:paise"]},
    }


def test_write_is_canonical_sorted_keys_lf(tmp_path):
    path = tmp_path / "graph.json"
    write_graph_json(path, _graph())
    raw = path.read_bytes()
    assert raw.endswith(b"\n") and b"\r\n" not in raw
    text = raw.decode("utf-8")
    # sorted keys: "canonicals" appears before "expresses" before "keys" before "pack"
    order = [text.index(f'"{key}"') for key in ("canonicals", "expresses", "keys", "pack", "surfaces")]
    assert order == sorted(order)
    assert json.loads(text) == _graph()


def test_roundtrip_through_store(tmp_path):
    path = tmp_path / "graph.json"
    write_graph_json(path, _graph())
    store = load_store(path)
    assert store.canonical_of("pese") == ("UR:paise", 0.91, "cluster")
    assert store.canonical_of("paise")[2] == "seed"
    assert store.concepts_of("kat gaye") == [("DEBITED", 0.9, "seed")]
    assert store.surfaces_of("UR:paise")[0] == ("paise", 100, "seed")
    assert store.clusters_by_key("ps") == ["UR:paise"]
    assert store.stats()["surfaces"] == 2


def test_overlay_path_from_config(app_config):
    assert overlay_path(app_config, "xx-mini") == app_config.paths.state / "overlays" / "xx-mini.jsonl"


def test_overlay_replay_applies_human_edge(tmp_path):
    path = tmp_path / "graph.json"
    write_graph_json(path, _graph())
    overlay = tmp_path / "overlay.jsonl"
    edge = OverlayEdge(ts=datetime(2026, 11, 28, 12, 0, tzinfo=PKT), pack="xx-mini",
                       edge="VARIANT_OF", frm="pese", to="UR:paisa", reviewer="rev1")
    overlay.write_text(edge.model_dump_json() + "\n", encoding="utf-8")
    store = load_store(path, overlay)
    assert store.canonical_of("pese") == ("UR:paisa", 1.0, "human")


def test_overlay_last_wins_regardless_of_file_order(tmp_path):
    path = tmp_path / "graph.json"
    write_graph_json(path, _graph())
    overlay = tmp_path / "overlay.jsonl"
    newer = OverlayEdge(ts=datetime(2026, 11, 28, 12, 5, tzinfo=PKT), pack="xx-mini",
                        edge="VARIANT_OF", frm="pese", to="UR:new", reviewer="r")
    older = OverlayEdge(ts=datetime(2026, 11, 28, 11, 0, tzinfo=PKT), pack="xx-mini",
                        edge="VARIANT_OF", frm="pese", to="UR:old", reviewer="r")
    overlay.write_text(newer.model_dump_json() + "\n" + older.model_dump_json() + "\n",
                       encoding="utf-8")
    store = load_store(path, overlay)
    assert store.canonical_of("pese")[0] == "UR:new"


def test_overlay_supports_expresses_and_lid_override(tmp_path):
    path = tmp_path / "graph.json"
    write_graph_json(path, _graph())
    overlay = tmp_path / "overlay.jsonl"
    edges = [
        OverlayEdge(ts=datetime(2026, 11, 28, 12, 0, tzinfo=PKT), pack="xx-mini",
                    edge="EXPRESSES", frm="pese", to="MONEY", reviewer="r"),
        OverlayEdge(ts=datetime(2026, 11, 28, 12, 1, tzinfo=PKT), pack="xx-mini",
                    edge="LID_OVERRIDE", frm="pese", to="EN", reviewer="r"),
    ]
    overlay.write_text("\n".join(e.model_dump_json() for e in edges) + "\n", encoding="utf-8")
    store = load_store(path, overlay)
    assert store.concepts_of("pese") == [("MONEY", 1.0, "human")]
    assert store.lid_override("pese") == "EN"


def test_overlay_ignored_when_absent(tmp_path):
    path = tmp_path / "graph.json"
    write_graph_json(path, _graph())
    store = load_store(path, tmp_path / "does-not-exist.jsonl")
    assert store.canonical_of("pese")[2] == "cluster"


def test_overlay_blank_lines_and_bad_json(tmp_path):
    path = tmp_path / "graph.json"
    write_graph_json(path, _graph())
    overlay = tmp_path / "overlay.jsonl"
    overlay.write_text("\n\nnot-json\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_store(path, overlay)


def test_malformed_graph_rejected(tmp_path):
    bad = tmp_path / "graph.json"
    bad.write_text('[1, 2, 3]', encoding="utf-8")
    with pytest.raises(ValueError):
        load_store(bad)
