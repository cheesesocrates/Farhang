"""WP-G1: the committed ``packs/*/build/graph.json`` loads into a working store.

These exercise the generated artifacts (``packs/*/build/``) as the API would at startup:
``load_store`` then the UC-07 / normalise-style reads. If the build has not been run the
test rebuilds in place is *not* attempted here (that would write into the repo); instead
the test skips.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from farhang.config import load_config
from farhang.graph.queries import explain_surface
from farhang.graph.store import load_store, overlay_path

ROOT = Path(__file__).resolve().parents[2]
PACKS = ("ur-roman-en", "hi-roman-en")


@pytest.fixture(scope="module")
def cfg():
    return load_config(ROOT)


@pytest.mark.parametrize("pack_id", PACKS)
def test_built_graph_loads(pack_id, cfg):
    graph_json = ROOT / "packs" / pack_id / "build" / "graph.json"
    if not graph_json.is_file():
        pytest.skip(f"{pack_id}: build/graph.json not generated")
    store = load_store(graph_json, overlay_path(cfg, pack_id))
    assert store.stats()["surfaces"] > 0
    assert store.canonical_of("pese") is not None or store.canonical_of("paise") is not None


@pytest.mark.parametrize("pack_id", PACKS)
def test_built_graph_phrases_and_concepts(pack_id):
    graph_json = ROOT / "packs" / pack_id / "build" / "graph.json"
    if not graph_json.is_file():
        pytest.skip(f"{pack_id}: build/graph.json not generated")
    store = load_store(graph_json)
    phrases = store.phrases()
    assert phrases and all(isinstance(word, str) for words, _p in phrases for word in words)
    lengths = [len(words) for words, _p in phrases]
    assert lengths == sorted(lengths, reverse=True)
    assert store.concepts_of("kat gaye")


def test_built_ur_pack_answers_uc07(cfg):
    graph_json = ROOT / "packs" / "ur-roman-en" / "build" / "graph.json"
    if not graph_json.is_file():
        pytest.skip("ur-roman-en: build/graph.json not generated")
    from farhang.packs import load_pack

    pack = load_pack(ROOT / "packs" / "ur-roman-en", cfg).model_copy(
        update={"graph": load_store(graph_json)})
    payload = explain_surface(pack.graph, "pese", cfg, pack)
    assert payload["canonical"]["text"] == "paise"
    assert "MONEY" in {item["concept"] for item in payload["concepts"]}
