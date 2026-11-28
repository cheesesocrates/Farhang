"""Duplicates and near-duplicates across splits (R-05, UC-11 step 4)."""
from __future__ import annotations

import json

import build_support as support
from benchmark import build_benchmark


def _build(tmp_path, monkeypatch, test_rows=None):
    support.install_data_root(monkeypatch, tmp_path, test_rows=test_rows)
    return build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")


def _read(summary, name):
    return json.loads((summary["out_dir"] / name).read_text(encoding="utf-8"))


def test_exact_duplicate_of_train_message_is_dropped(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    items = _read(summary, "items.json")
    ids = {row["item_id"] for row in items}

    assert "ur-000004" not in ids
    assert "ur-000102" not in ids
    duplicates = _read(summary, "near_duplicates.json")["exact_duplicates"]
    assert duplicates == [{"item_id": "ur-000004", "matched_with": "ur-000102"}]
    assert summary["n_items"] == len(support.UR_TEST_RECORDS) - 1


def test_exact_duplicate_within_test_split_kept_once(tmp_path, monkeypatch):
    records = list(support.UR_TEST_RECORDS)
    records.append(support.record("ur-000006", "Card block karo please!",
                                  "card_block", "HIGH", "WT06"))
    summary = _build(tmp_path, monkeypatch, records)
    ids = {row["item_id"] for row in _read(summary, "items.json")}
    assert "ur-000006" not in ids
    assert "ur-000004" not in ids


def test_near_duplicate_is_flagged_not_dropped(tmp_path, monkeypatch):
    records = list(support.UR_TEST_RECORDS)
    records.append(
        support.record(
            "ur-000007",
            "statement chahiye pichhle mahine kaa",
            "statement_request",
            "NORMAL",
            "WT07",
        )
    )
    summary = _build(tmp_path, monkeypatch, records)
    ids = {row["item_id"] for row in _read(summary, "items.json")}
    flags = _read(summary, "near_duplicates.json")["near_duplicates"]

    assert "ur-000007" in ids
    match = next(flag for flag in flags if flag["item_id"] == "ur-000007")
    assert match["matched_split"] == "train"
    assert match["matched_item_id"] == "ur-000101"
    assert match["char_3gram_jaccard"] >= 0.9


def test_near_duplicate_flags_are_deterministically_ordered(tmp_path, monkeypatch):
    first = _build(tmp_path / "a", monkeypatch)
    second = _build(tmp_path / "b", monkeypatch)
    assert _read(first, "near_duplicates.json") == _read(second, "near_duplicates.json")
    flags = _read(first, "near_duplicates.json")["near_duplicates"]
    keys = [(flag["item_id"], flag["matched_split"], flag["matched_item_id"]) for flag in flags]
    assert keys == sorted(keys)


def test_items_are_sorted_by_item_id(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    ids = [row["item_id"] for row in _read(summary, "items.json")]
    assert ids == sorted(ids)


def test_label_counts_and_critical_count(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    assert summary["label_counts"] == {
        "balance_inquiry": 1,
        "fraud_report": 1,
        "transfer_failed": 1,
    }
    assert summary["critical_count"] == 1
    metadata = _read(summary, "benchmark.json")
    assert metadata["label_counts"] == summary["label_counts"]
    assert metadata["n_writers"] == 3
