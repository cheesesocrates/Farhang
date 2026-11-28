"""AT-11.2: building twice yields byte-identical files and digests."""
from __future__ import annotations

import hashlib
import json
import os

import build_support as support
from benchmark import build_benchmark

OUTPUTS = ("items.json", "gold.json", "benchmark.json", "near_duplicates.json")


def _digests(directory):
    return {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in OUTPUTS}


def test_AT_11_2_two_builds_are_byte_identical(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path)
    first = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "a")
    second = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "b")

    assert first["items_sha256"] == second["items_sha256"]
    assert first["gold_sha256"] == second["gold_sha256"]
    assert _digests(first["out_dir"]) == _digests(second["out_dir"])
    assert first["metadata"] == second["metadata"]


def test_AT_11_2_rebuild_into_same_root_is_identical(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path)
    root = tmp_path / "bench"
    build_benchmark.build(version="v1", lang="ur", benchmark_root=root)
    before = _digests(root / "v1")
    rebuilt = build_benchmark.build(
        version="v1", lang="ur", benchmark_root=root, force_new_version=True
    )
    assert _digests(root / "v1") == before
    assert rebuilt["items_sha256"] == hashlib.sha256((root / "v1" / "items.json").read_bytes()).hexdigest()


def test_AT_11_2_metadata_digests_match_file_bytes(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path)
    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    out = summary["out_dir"]
    metadata = json.loads((out / "benchmark.json").read_text(encoding="utf-8"))

    assert metadata["items_sha256"] == hashlib.sha256((out / "items.json").read_bytes()).hexdigest()
    assert metadata["gold_sha256"] == hashlib.sha256((out / "gold.json").read_bytes()).hexdigest()
    assert metadata["n_items"] == len(json.loads((out / "items.json").read_text(encoding="utf-8")))


def test_AT_11_2_canonical_json_format(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path)
    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    for name in OUTPUTS:
        raw = (summary["out_dir"] / name).read_bytes()
        assert b"\r\n" not in raw, f"{name} must use \\n line endings"
        text = raw.decode("utf-8")
        payload = json.loads(text)
        assert text == json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=2) + "\n"


def test_AT_11_2_created_at_is_source_date_epoch_when_set(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1764187200")
    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "epoch")
    assert summary["metadata"]["created_at"] == "2025-11-27T01:00:00+05:00"

    monkeypatch.delenv("SOURCE_DATE_EPOCH")
    with_stamps = build_benchmark.build(
        version="v1", lang="ur", benchmark_root=tmp_path / "stamped"
    )
    # ur-000004 is dropped as a train duplicate, so ur-000003 carries the latest stamp.
    assert with_stamps["metadata"]["created_at"] == "2026-11-27T20:10:00+05:00"


def test_AT_11_2_versions_are_recorded(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path)
    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    metadata = summary["metadata"]
    assert metadata["tokenizer_version"] == build_benchmark.TOKENIZER_VERSION
    assert metadata["privacy_version"] == build_benchmark.PRIVACY_VERSION
    assert summary["lang"] == "ur"
    assert summary["pack"] == "ur-roman-en"


def test_AT_11_2_metadata_matches_the_documented_schema(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path)
    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    assert set(summary["metadata"]) == {
        "version",
        "created_at",
        "items_sha256",
        "gold_sha256",
        "tokenizer_version",
        "privacy_version",
        "n_items",
        "n_writers",
        "label_counts",
        "kappa",
    }


def test_AT_11_2_no_wall_clock_leaks_into_output(tmp_path, monkeypatch):
    """``created_at`` must come from data or SOURCE_DATE_EPOCH, never ``now``."""
    support.install_data_root(monkeypatch, tmp_path)
    no_env = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "one")
    assert "SOURCE_DATE_EPOCH" not in os.environ
    again = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "two")
    assert no_env["metadata"]["created_at"] == again["metadata"]["created_at"]
