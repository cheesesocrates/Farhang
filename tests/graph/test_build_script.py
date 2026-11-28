"""WP-G1: scripts/build_graph.py — canonical output, seed-only fallback, report (§4)."""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from farhang.graph.store import load_store

ROOT = Path(__file__).resolve().parents[2]
UR = ROOT / "packs" / "ur-roman-en"
SCRIPT = ROOT / "scripts" / "build_graph.py"


def _load_script():
    spec = importlib.util.spec_from_file_location("build_graph_mod", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def build_graph():
    return _load_script()


def test_build_pack_seed_only_shapes(build_graph, tmp_path):
    pack_dir = tmp_path / "ur-roman-en"
    shutil.copytree(UR, pack_dir)
    result = build_graph.build_pack(pack_dir, seed=13)
    graph = result["graph"]
    report = result["report"]
    assert graph["pack"] == "ur-roman-en"
    assert graph["seed"] == 13
    assert graph["mode"] in {"seed-only", "clustered"}
    assert graph["canonicals"]["UR:paise"] == {"text": "paise", "lid": "UR"}
    assert any(row[0] == "pese" and row[1] == "UR:paise" for row in graph["variant_of"])
    assert any(row[0] == "kat gaye" and row[1] == "DEBITED" for row in graph["expresses"])
    assert report["surfaces"] == len(graph["surfaces"])
    assert report["variant_edges"] == len(graph["variant_of"])
    assert report["graph_sha256"]


def test_build_pack_is_deterministic(build_graph, tmp_path):
    pack_dir = tmp_path / "ur-roman-en"
    shutil.copytree(UR, pack_dir)
    first = build_graph.build_pack(pack_dir, seed=13)
    second = build_graph.build_pack(pack_dir, seed=13)
    strip = {"built_at"}
    assert ({k: v for k, v in first["graph"].items() if k not in strip}
            == {k: v for k, v in second["graph"].items() if k not in strip})


def test_cli_writes_graph_and_report(build_graph, tmp_path, capsys):
    pack_dir = tmp_path / "packs" / "ur-roman-en"
    pack_dir.parent.mkdir(parents=True)
    shutil.copytree(UR, pack_dir)
    code = build_graph.main(["--root", str(tmp_path), "--pack", "ur-roman-en"])
    assert code == 0
    graph_path = pack_dir / "build" / "graph.json"
    report_path = pack_dir / "build" / "build_report.md"
    assert graph_path.is_file() and report_path.is_file()
    store = load_store(graph_path)
    assert store.canonical_of("pese") == ("UR:paise", 1.0, "seed")
    assert store.concepts_of("kat gaye") == [("DEBITED", 1.0, "seed")]
    text = report_path.read_text(encoding="utf-8")
    assert "seed-only" in text or "clustered" in text
    out = capsys.readouterr().out
    assert "ur-roman-en" in out and "ok:" in out


def test_cli_missing_pack_fails(build_graph, tmp_path):
    (tmp_path / "packs").mkdir()
    assert build_graph.main(["--root", str(tmp_path), "--pack", "ghost"]) == 1


def test_graph_is_canonical_json(build_graph, tmp_path):
    pack_dir = tmp_path / "ur-roman-en"
    shutil.copytree(UR, pack_dir)
    build_graph.main(["--root", str(tmp_path), "--pack", "ur-roman-en", "--quiet"])
    raw = (pack_dir / "build" / "graph.json").read_bytes()
    assert raw.endswith(b"\n") and b"\r\n" not in raw
    data = json.loads(raw.decode("utf-8"))
    assert data == json.loads(json.dumps(data, sort_keys=True))


def test_seed_only_fallback_is_reported(build_graph, tmp_path):
    # WP-E5's cluster module is still a stub: the build must succeed and say so.
    pack_dir = tmp_path / "ur-roman-en"
    shutil.copytree(UR, pack_dir)
    result = build_graph.build_pack(pack_dir, seed=13)
    if result["graph"]["mode"] == "seed-only":
        assert "seed-only" in result["report"]["note"]
        assert all(row[3] == "seed" for row in result["graph"]["variant_of"])


def test_cluster_backend_edges_are_used(build_graph, tmp_path, monkeypatch):
    def fake_build_clusters(surfaces, pairs, pack):  # noqa: ANN001, ARG001
        # one fake new cluster joining two non-seed surfaces, plus a homograph that must be skipped
        return {"UR:paise": ["pese", "paise", "newspell"], "UR:main": ["main", "mein"]}

    pack_dir = tmp_path / "ur-roman-en"
    shutil.copytree(UR, pack_dir)
    monkeypatch.setattr(build_graph, "_cluster_module_backend", lambda: fake_build_clusters)
    result = build_graph.build_pack(pack_dir, seed=13)
    graph = result["graph"]
    assert graph["mode"] == "clustered"
    cluster_rows = [row for row in graph["variant_of"] if row[3] == "cluster"]
    assert ["newspell", "UR:paise", 1.0, "cluster", 1] in cluster_rows
    # "main" is a homograph in ur-roman-en and never receives a cluster edge (BR-12)
    assert not any(row[0] == "main" and row[3] == "cluster" for row in graph["variant_of"])
