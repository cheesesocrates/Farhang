import json

import pytest

from data import loaders


def _write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_AT_17_1_test_writer_and_test_split_are_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(loaders, "_ROOT", tmp_path)
    directory = tmp_path / "splits" / "ur"
    _write(directory / "train.jsonl", [{"writer_id": "held-out"}])
    (directory / "manifest.json").write_text(json.dumps({"writers": {"test": ["held-out"]}}), encoding="utf-8")
    with pytest.raises(loaders.LeakageError):
        loaders.load_split("ur", "train", purpose="train")
    with pytest.raises(loaders.LeakageError):
        loaders.load_split("ur", "test", purpose="tune")
    _write(directory / "train.jsonl", [{"writer_id": "safe"}])
    assert loaders.load_split("ur", "train", purpose="train") == [{"writer_id": "safe"}]


def test_benchmark_path_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(loaders, "_ROOT", tmp_path / "benchmark")
    with pytest.raises(loaders.LeakageError):
        loaders.load_split("ur", "train", purpose="train")
    with pytest.raises(loaders.LeakageError):
        loaders.load_synthetic()
    with pytest.raises(loaders.LeakageError):
        loaders.load_split("../benchmark", "test", purpose="eval")


def test_load_synthetic_accepts_only_training_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(loaders, "_ROOT", tmp_path)
    path = tmp_path / "synthetic" / "samples.jsonl"
    _write(path, [{"source": "synthetic"}, {"source": "noise"}])
    assert len(loaders.load_synthetic()) == 2
    _write(path, [{"source": "human"}])
    with pytest.raises(loaders.LeakageError):
        loaders.load_synthetic()
