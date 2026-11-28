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


def test_ign_gold_tokens_are_excluded(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    rows = copy.deepcopy(perfect_rows)
    by_id = {row["item_id"]: row for row in rows}
    by_id["i2"]["lid"] = ["UR", "EN", "UR"]

    code, out = run_referee(benchmark, [write_jsonl(rows)])

    assert code == 0
    lid = json.loads((out / "scores.json").read_text(encoding="utf-8"))["systems"]["farhang@test"]["metrics"]["lid"]
    assert lid["accuracy"]["value"] == pytest.approx(1.0, abs=1e-4)
    assert lid["accuracy"]["value"] != pytest.approx(14 / 15, abs=1e-4)
    assert lid["ur_en_only_accuracy"]["value"] == pytest.approx(1.0, abs=1e-4)


def test_no_lid_output_marks_lid_unavailable(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    rows = copy.deepcopy(perfect_rows)
    for row in rows:
        row.pop("lid")

    code, out = run_referee(benchmark, [write_jsonl(rows)])

    assert code == 0
    lid = json.loads((out / "scores.json").read_text(encoding="utf-8"))["systems"]["farhang@test"]["metrics"]["lid"]
    assert lid["available"] is False
    assert lid["accuracy"]["value"] is None
    assert lid["accuracy"]["ci_low"] is None
