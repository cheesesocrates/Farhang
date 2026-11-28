import json

import pytest

from referee_support import (
    make_benchmark,
    perfect_rows,
    referee,
    run_referee,
    sample,
    write_jsonl,
)


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _value(metric):
    return metric["value"]


def test_perfect_predictions_score_one(referee, make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    pred = write_jsonl(perfect_rows)

    code, out = run_referee(benchmark, [pred])

    assert code == 0
    scores = _load(out / "scores.json")
    system = scores["systems"]["farhang@test"]
    metrics = system["metrics"]

    assert system["invalid_items"] == 0
    assert system["missing_items"] == 0
    assert system["extra_items"] == 0
    assert _value(metrics["lid"]["accuracy"]) == pytest.approx(1.0)
    assert _value(metrics["lid"]["macro_f1"]) == pytest.approx(1.0)
    assert _value(metrics["lid"]["oth_precision"]) == pytest.approx(1.0)
    assert _value(metrics["lid"]["oth_recall"]) == pytest.approx(1.0)
    assert _value(metrics["lid"]["ur_en_only_accuracy"]) == pytest.approx(1.0)
    assert _value(metrics["intent"]["accuracy"]) == pytest.approx(1.0)
    assert _value(metrics["intent"]["macro_f1"]) == pytest.approx(1.0)
    assert _value(metrics["urgency"]["critical_recall"]) == pytest.approx(1.0)
    assert _value(metrics["urgency"]["critical_precision"]) == pytest.approx(1.0)
    assert _value(metrics["routing"]["handle_precision"]) == pytest.approx(1.0)
    assert _value(metrics["routing"]["handle_share"]) == pytest.approx(2 / 6, abs=1e-4)
    assert _value(metrics["routing"]["llm_share"]) == pytest.approx(3 / 6, abs=1e-4)
    assert _value(metrics["routing"]["human_priority_share"]) == pytest.approx(1 / 6, abs=1e-4)
    assert metrics["efficiency"]["available"] is False


def test_scores_json_has_interval_shape(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    pred = write_jsonl(perfect_rows)

    code, out = run_referee(benchmark, [pred])

    assert code == 0
    scores = _load(out / "scores.json")
    accuracy = scores["systems"]["farhang@test"]["metrics"]["intent"]["accuracy"]
    assert set(accuracy) == {"value", "ci_low", "ci_high"}
    assert accuracy["ci_low"] == pytest.approx(1.0)
    assert accuracy["ci_high"] == pytest.approx(1.0)
    assert scores["bootstrap"]["resamples"] == 1000
    assert scores["bootstrap"]["seed"] == 20261128
    assert scores["bootstrap"]["confidence"] == 0.95


def test_missing_item_counts_as_invalid(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    pred = write_jsonl(perfect_rows[:-1])

    code, out = run_referee(benchmark, [pred])

    assert code == 0
    system = _load(out / "scores.json")["systems"]["farhang@test"]
    assert system["missing_items"] == 1
    assert system["invalid_items"] == 1
    assert system["metrics"]["intent"]["accuracy"]["value"] == pytest.approx(5 / 6, abs=1e-4)
