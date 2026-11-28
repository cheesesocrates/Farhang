"""AT-11.1: any non-human record in the test split aborts the build (R-03)."""
from __future__ import annotations

import json

import pytest

import build_support as support
from benchmark import build_benchmark


@pytest.mark.parametrize("source", ["synthetic", "noise", "generated", "paraphrased", "", None])
def test_AT_11_1_synthetic_record_in_test_split_aborts(tmp_path, monkeypatch, source):
    records = list(support.UR_TEST_RECORDS)
    victim = dict(records[1])
    victim["source"] = source
    records[1] = victim
    root = support.install_data_root(monkeypatch, tmp_path, test_rows=records)
    assert root.is_dir()

    with pytest.raises(build_benchmark.BenchmarkBuildError) as excinfo:
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")

    assert victim["msg_id"] in str(excinfo.value)
    assert "non-human" in str(excinfo.value)
    assert not (tmp_path / "bench" / "v1").exists()


def test_AT_11_1_missing_source_is_refused(tmp_path, monkeypatch):
    records = [dict(row) for row in support.UR_TEST_RECORDS]
    del records[0]["source"]
    support.install_data_root(monkeypatch, tmp_path, test_rows=records)
    with pytest.raises(build_benchmark.BenchmarkBuildError, match="non-human"):
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")


def test_AT_11_1_cli_exit_code_and_no_files_written(tmp_path, monkeypatch, capsys):
    records = [dict(row) for row in support.UR_TEST_RECORDS]
    records[2]["source"] = "synthetic"
    support.install_data_root(monkeypatch, tmp_path, test_rows=records)
    out = tmp_path / "bench"

    code = build_benchmark.main(
        ["--version", "v1", "--lang", "ur", "--benchmark-root", str(out)]
    )

    assert code == 1
    assert "non-human" in capsys.readouterr().err
    assert not (out / "v1").exists()


def test_AT_11_1_missing_writer_is_refused(tmp_path, monkeypatch):
    records = [dict(row) for row in support.UR_TEST_RECORDS]
    records[0]["writer_id"] = ""
    support.install_data_root(monkeypatch, tmp_path, test_rows=records)
    with pytest.raises(build_benchmark.BenchmarkBuildError, match="writer_id"):
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")


def test_AT_11_1_invalid_urgency_is_refused(tmp_path, monkeypatch):
    records = [dict(row) for row in support.UR_TEST_RECORDS]
    records[0]["urgency"] = "SOON"
    support.install_data_root(monkeypatch, tmp_path, test_rows=records)
    with pytest.raises(build_benchmark.BenchmarkBuildError, match="urgency"):
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")


def test_AT_11_1_non_test_split_is_refused(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path)
    with pytest.raises(build_benchmark.BenchmarkBuildError, match="test split"):
        build_benchmark.build(version="v1", lang="ur", split="train",
                              benchmark_root=tmp_path / "bench")


def test_AT_11_1_every_gold_row_is_marked_human(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path)
    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    gold = json.loads((summary["out_dir"] / "gold.json").read_text(encoding="utf-8"))
    assert gold and all(row["source"] == "human" for row in gold)


def test_AT_11_1_duplicate_msg_id_is_refused(tmp_path, monkeypatch):
    records = list(support.UR_TEST_RECORDS)
    records.append(dict(records[0], text="a completely different message"))
    support.install_data_root(monkeypatch, tmp_path, test_rows=records)
    with pytest.raises(build_benchmark.BenchmarkBuildError, match="duplicate msg_id"):
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")


def test_AT_11_1_record_without_text_is_refused(tmp_path, monkeypatch):
    records = [dict(row) for row in support.UR_TEST_RECORDS]
    records[0]["text"] = "   "
    support.install_data_root(monkeypatch, tmp_path, test_rows=records)
    with pytest.raises(build_benchmark.BenchmarkBuildError, match="text"):
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")


def test_AT_11_1_empty_test_split_is_refused(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path, test_rows=[])
    with pytest.raises(build_benchmark.BenchmarkBuildError, match="no test records"):
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")


def test_AT_11_1_build_reads_through_the_loader_guard(tmp_path, monkeypatch):
    """Sanity: the builder must not bypass ``data.loaders``."""
    support.install_data_root(monkeypatch, tmp_path)
    calls: list[tuple[str, str, str]] = []
    original = build_benchmark.loaders.load_split

    def spy(lang, split, *, purpose):
        calls.append((lang, split, purpose))
        return original(lang, split, purpose=purpose)

    monkeypatch.setattr(build_benchmark.loaders, "load_split", spy)
    build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    assert calls and all(purpose == "eval" for _, _, purpose in calls)
    assert any(split == "test" for _, split, _ in calls)
