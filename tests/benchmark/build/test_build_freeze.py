"""Freeze protection, CLI behaviour and CLI refusal to overwrite a frozen version."""
from __future__ import annotations

import json
import shutil

import pytest

import build_support as support
from benchmark import build_benchmark


def _build(tmp_path, monkeypatch, **kwargs):
    support.install_data_root(monkeypatch, tmp_path)
    return build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench", **kwargs)


def test_refuses_to_overwrite_existing_version(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    before = (summary["out_dir"] / "items.json").read_bytes()

    with pytest.raises(build_benchmark.FrozenVersionError, match="--force-new-version"):
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")

    assert (summary["out_dir"] / "items.json").read_bytes() == before


def test_low_urdish_count_raises_a_warning_not_a_failure(tmp_path, monkeypatch, capsys):
    support.install_data_root(monkeypatch, tmp_path)
    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    assert summary["n_items"] < 150
    assert any("at least 150" in warning for warning in summary["warnings"])

    build_benchmark.main(["--version", "v2", "--lang", "ur",
                          "--benchmark-root", str(tmp_path / "cli")])
    assert "at least 150" in capsys.readouterr().err


def test_cli_refuses_overwrite_with_exit_2(tmp_path, monkeypatch, capsys):
    support.install_data_root(monkeypatch, tmp_path)
    root = tmp_path / "bench"
    assert build_benchmark.main(["--version", "v1", "--lang", "ur",
                                "--benchmark-root", str(root)]) == 0
    capsys.readouterr()

    code = build_benchmark.main(["--version", "v1", "--lang", "ur",
                                "--benchmark-root", str(root)])
    assert code == 2
    assert "--force-new-version" in capsys.readouterr().err


def test_force_new_version_overwrites(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    (summary["out_dir"] / "stale.json").write_text("{}", encoding="utf-8")
    rebuilt = build_benchmark.build(
        version="v1", lang="ur", benchmark_root=tmp_path / "bench", force_new_version=True
    )
    assert rebuilt["items_sha256"] == summary["items_sha256"]


def test_existing_empty_directory_is_allowed(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path)
    root = tmp_path / "bench"
    (root / "v1").mkdir(parents=True)
    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=root)
    assert (summary["out_dir"] / "items.json").is_file()


def test_cli_success_prints_summary(tmp_path, monkeypatch, capsys):
    support.install_data_root(monkeypatch, tmp_path)
    code = build_benchmark.main(["--version", "v1", "--lang", "ur",
                                "--benchmark-root", str(tmp_path / "bench")])
    out = capsys.readouterr().out
    assert code == 0
    assert "items=" in out
    assert "items_sha256=" in out
    assert "intents:" in out
    assert "kappa=" in out


def test_cli_rejects_unknown_lang(tmp_path):
    with pytest.raises(SystemExit):
        build_benchmark.main(["--version", "v1", "--lang", "pa",
                             "--benchmark-root", str(tmp_path / "bench")])


def test_cli_surfaces_missing_test_split(tmp_path, monkeypatch, capsys):
    root = tmp_path / "data"
    monkeypatch.setattr(build_benchmark.loaders, "_ROOT", root)
    code = build_benchmark.main(["--version", "v1", "--lang", "ur",
                                "--benchmark-root", str(tmp_path / "bench")])
    assert code == 1
    assert "no test records" in capsys.readouterr().err


def test_invalid_version_is_refused(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path)
    for version in ("", "..", "../escape", "a/b", "c:d"):
        with pytest.raises(build_benchmark.BenchmarkBuildError, match="version"):
            build_benchmark.build(version=version, lang="ur", benchmark_root=tmp_path / "bench")


def test_hinglish_goes_into_its_own_v1_hi_directory(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path, lang="hi")
    summary = build_benchmark.build(version="v1", lang="hi", benchmark_root=tmp_path / "bench")
    assert summary["out_dir"].name == "v1-hi"
    assert summary["pack"] == "hi-roman-en"
    assert summary["lang"] == "hi"


def test_ur_and_hi_never_share_a_directory(tmp_path, monkeypatch):
    support.install_data_root(monkeypatch, tmp_path, lang="ur")
    ur = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "ur-bench")
    support.install_data_root(monkeypatch, tmp_path / "hi", lang="hi")
    hi = build_benchmark.build(version="v1", lang="hi", benchmark_root=tmp_path / "hi-bench")
    assert ur["out_dir"] != hi["out_dir"]
