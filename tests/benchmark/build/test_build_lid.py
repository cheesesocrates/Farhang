"""Token LID gold: present in the record or the sidecar, else the task is absent."""
from __future__ import annotations

import json

import pytest

import build_support as support
from benchmark import build_benchmark


def _build(tmp_path, monkeypatch, lang="ur", records=None):
    root = support.install_data_root(monkeypatch, tmp_path, lang=lang, test_rows=records)
    return root, build_benchmark.build(version="v1", lang=lang, benchmark_root=tmp_path / "bench")


def _gold(summary):
    return json.loads((summary["out_dir"] / "gold.json").read_text(encoding="utf-8"))


def test_lid_absent_marks_every_token_ign(tmp_path, monkeypatch):
    _, summary = _build(tmp_path, monkeypatch)
    for row in _gold(summary):
        assert set(row["lid"]) == {"IGN"}
    assert summary["lid_items"] == 0
    assert summary["metadata"]["kappa"] is None


def test_lid_sidecar_is_aligned_and_used(tmp_path, monkeypatch):
    root = support.install_data_root(monkeypatch, tmp_path)
    expected = ["UR", "EN", "OTH", "UR", "UR", "EN", "UR"]
    assert len(expected) == len(support.tokens_for(support.UR_TEST_RECORDS[1]["text"]))
    rows = support.lid_gold_for(
        support.UR_TEST_RECORDS,
        lambda tokens: expected if len(tokens) == len(expected) else ["UR"] * len(tokens),
    )
    support.write_lid_gold(root, "ur", rows)

    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    gold = {row["item_id"]: row for row in _gold(summary)}

    assert gold["ur-000002"]["lid"] == expected
    assert summary["lid_items"] == len(gold)


def test_lid_inline_field_is_accepted(tmp_path, monkeypatch):
    records = []
    for row in support.UR_TEST_RECORDS:
        copy = dict(row)
        copy["lid"] = ["UR"] * len(support.tokens_for(row["text"]))
        records.append(copy)
    root, summary = _build(tmp_path, monkeypatch, records=records)
    assert root.is_dir()
    for row in _gold(summary):
        assert all(label == "UR" for label in row["lid"])


def test_lid_misalignment_aborts_with_item_id(tmp_path, monkeypatch):
    root = support.install_data_root(monkeypatch, tmp_path)
    rows = support.lid_gold_for(support.UR_TEST_RECORDS, lambda tokens: ["UR"] * len(tokens))
    rows[0]["lid"] = rows[0]["lid"][:-1]
    support.write_lid_gold(root, "ur", rows)

    with pytest.raises(build_benchmark.BenchmarkBuildError) as excinfo:
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    assert support.UR_TEST_RECORDS[0]["msg_id"] in str(excinfo.value)


def test_lid_token_mismatch_aborts(tmp_path, monkeypatch):
    root = support.install_data_root(monkeypatch, tmp_path)
    rows = support.lid_gold_for(support.UR_TEST_RECORDS, lambda tokens: ["UR"] * len(tokens))
    rows[1]["tokens"] = ["different"] + rows[1]["tokens"][1:]
    support.write_lid_gold(root, "ur", rows)

    with pytest.raises(build_benchmark.BenchmarkBuildError, match="tokens misaligned"):
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")


def test_lid_invalid_label_aborts(tmp_path, monkeypatch):
    root = support.install_data_root(monkeypatch, tmp_path)
    rows = support.lid_gold_for(support.UR_TEST_RECORDS, lambda tokens: ["XX"] * len(tokens))
    support.write_lid_gold(root, "ur", rows)
    with pytest.raises(build_benchmark.BenchmarkBuildError, match="invalid LID label"):
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")


def test_two_annotators_disagree_to_ign_and_kappa_is_reported(tmp_path, monkeypatch):
    root = support.install_data_root(monkeypatch, tmp_path)
    rows = support.lid_gold_for(support.UR_TEST_RECORDS, lambda tokens: ["UR"] * len(tokens))
    second = [dict(row) for row in rows]
    for row in second:
        row["annotator_id"] = "A2"
    second[0]["lid"] = list(second[0]["lid"])
    second[0]["lid"][1] = "EN"
    support.write_lid_gold(root, "ur", rows + second)

    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    gold = {row["item_id"]: row for row in _gold(summary)}

    assert gold["ur-000001"]["lid"][1] == "IGN"
    assert summary["metadata"]["kappa"] is not None
    assert -1.0 <= summary["metadata"]["kappa"] <= 1.0


def test_full_agreement_kappa_is_one(tmp_path, monkeypatch):
    root = support.install_data_root(monkeypatch, tmp_path)
    rows = support.lid_gold_for(support.UR_TEST_RECORDS, lambda tokens: ["UR"] * len(tokens))
    second = [dict(row, annotator_id="A2") for row in rows]
    support.write_lid_gold(root, "ur", rows + second)

    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    assert summary["metadata"]["kappa"] == 1.0


def test_kappa_only_covers_frozen_items(tmp_path, monkeypatch):
    """Disagreement on a dropped duplicate must not change the reported κ."""
    root = support.install_data_root(monkeypatch, tmp_path)
    rows = support.lid_gold_for(support.UR_TEST_RECORDS, lambda tokens: ["UR"] * len(tokens))
    second = [dict(row, annotator_id="A2") for row in rows]
    dropped = "ur-000004"
    for row in second:
        if row["msg_id"] == dropped:
            row["lid"] = ["EN"] * len(row["lid"])
    support.write_lid_gold(root, "ur", rows + second)

    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    assert dropped not in {row["item_id"] for row in _gold(summary)}
    assert summary["metadata"]["kappa"] == 1.0


def test_error_message_names_item_but_never_its_text(tmp_path, monkeypatch):
    records = [dict(row) for row in support.UR_TEST_RECORDS]
    records[0]["source"] = "synthetic"
    support.install_data_root(monkeypatch, tmp_path, test_rows=records)
    with pytest.raises(build_benchmark.BenchmarkBuildError) as excinfo:
        build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    message = str(excinfo.value)
    assert "ur-000001" in message
    assert "35202-1234567-1" not in message
    assert "CNIC" not in message
