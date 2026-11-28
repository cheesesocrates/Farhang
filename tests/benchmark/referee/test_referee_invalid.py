import copy
import json

import pytest

from referee_support import (
    make_benchmark,
    perfect_rows,
    run_referee,
    sample,
    write_jsonl,
)


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _by_id(rows):
    return {row["item_id"]: row for row in rows}


def test_invalid_predictions_count_wrong_others_scored(
    make_benchmark, sample, perfect_rows, write_jsonl, run_referee
):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    rows = copy.deepcopy(perfect_rows)
    indexed = _by_id(rows)

    indexed["i1"]["tokens"] = ["mere", "acct"]
    indexed["i3"]["tokens"] = ["nahi", "otp", "aya"]
    indexed["i4"]["tokens"] = ["5000"]

    extra = {
        "item_id": "zzz",
        "tokens": ["unknown"],
        "lid": ["EN"],
        "intent": "balance_inquiry",
        "urgency": "NORMAL",
        "route": "LLM",
        "valid": True,
        "system": "farhang@test",
    }
    rows.append(extra)
    pred = write_jsonl(rows)

    code, out = run_referee(benchmark, [pred])

    assert code == 0
    system = _load(out / "scores.json")["systems"]["farhang@test"]
    assert system["invalid_benchmark_items"] == 3
    assert system["extra_items"] == 1
    assert system["invalid_items"] == 4
    assert system["missing_items"] == 0
    assert system["metrics"]["intent"]["accuracy"]["value"] == pytest.approx(3 / 6)

    mismatch_ids = {error["item_id"] for error in system["validation_errors"]}
    assert {"i1", "i3", "i4", "zzz"} <= mismatch_ids
    assert any(
        "tokens do not match" in message
        for error in system["validation_errors"]
        for message in error["errors"]
    )
    assert any(
        "extra item" in message
        for error in system["validation_errors"]
        for message in error["errors"]
    )


def test_altered_token_text_is_invalid(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    rows = copy.deepcopy(perfect_rows)
    _by_id(rows)["i1"]["tokens"] = ["mere", "ACC"]

    code, out = run_referee(benchmark, [write_jsonl(rows)])

    assert code == 0
    system = _load(out / "scores.json")["systems"]["farhang@test"]
    assert system["invalid_benchmark_items"] == 1
    assert system["metrics"]["intent"]["accuracy"]["value"] == pytest.approx(5 / 6, abs=1e-4)


def test_invalid_label_and_valid_false(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    rows = copy.deepcopy(perfect_rows)
    indexed = _by_id(rows)
    indexed["i2"]["lid"] = ["UR", "XYZ", "UR"]
    indexed["i5"]["valid"] = False

    code, out = run_referee(benchmark, [write_jsonl(rows)])

    assert code == 0
    system = _load(out / "scores.json")["systems"]["farhang@test"]
    assert system["invalid_benchmark_items"] == 2


def test_duplicate_item_lines_are_invalid(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    rows = copy.deepcopy(perfect_rows)
    rows.append(copy.deepcopy(_by_id(rows)["i1"]))

    code, out = run_referee(benchmark, [write_jsonl(rows)])

    assert code == 0
    system = _load(out / "scores.json")["systems"]["farhang@test"]
    assert system["invalid_benchmark_items"] == 1
    assert system["duplicate_items"] == 1


def test_unparseable_prediction_file_exits_three(make_benchmark, sample, tmp_path, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    path = tmp_path / "broken.jsonl"
    path.write_text("{not json}\n", encoding="utf-8")

    code, out = run_referee(benchmark, [path])

    assert code == 3
    assert not (out / "scores.json").exists()
