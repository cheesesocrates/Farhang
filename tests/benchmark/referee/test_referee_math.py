import copy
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


def _value(metric):
    return metric["value"]


@pytest.mark.parametrize(
    "b,c,expected",
    [
        (0, 0, 1.0),
        (1, 0, 1.0),
        (5, 0, 0.0625),
        (4, 1, 0.375),
        (3, 3, 1.0),
    ],
)
def test_exact_mcnemar_known_values(referee, b, c, expected):
    result = referee.exact_mcnemar(b, c)
    assert result["b"] == b
    assert result["c"] == c
    assert result["p"] == pytest.approx(expected)


def test_exact_mcnemar_rejects_invalid_arguments(referee):
    with pytest.raises(ValueError):
        referee.exact_mcnemar(-1, 0)
    with pytest.raises(ValueError):
        referee.exact_mcnemar(True, 0)


def test_hand_computed_intent_macro_f1(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    rows = copy.deepcopy(perfect_rows)
    by_id = {row["item_id"]: row for row in rows}
    by_id["i3"]["intent"] = "balance_inquiry"
    by_id["i6"]["intent"] = "login_otp_issue"

    code, out = run_referee(benchmark, [write_jsonl(rows)])

    assert code == 0
    metrics = json.loads((out / "scores.json").read_text(encoding="utf-8"))["systems"]["farhang@test"]["metrics"]
    assert _value(metrics["intent"]["accuracy"]) == pytest.approx(4 / 6, abs=1e-4)
    assert _value(metrics["intent"]["macro_f1"]) == pytest.approx(3.666666 / 6, abs=1e-4)
    per_label = metrics["intent"]["per_label"]
    assert _value(per_label["balance_inquiry"]["precision"]) == pytest.approx(0.5, abs=1e-4)
    assert _value(per_label["balance_inquiry"]["recall"]) == pytest.approx(1.0, abs=1e-4)
    assert _value(per_label["login_otp_issue"]["f1"]) == pytest.approx(0.0, abs=1e-4)
    assert _value(per_label["card_block"]["f1"]) == pytest.approx(0.0, abs=1e-4)


def test_mcnemar_between_two_systems(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    alpha_rows = copy.deepcopy(perfect_rows)
    beta_rows = copy.deepcopy(perfect_rows)
    beta_by_id = {row["item_id"]: row for row in beta_rows}
    beta_by_id["i3"]["intent"] = "balance_inquiry"
    beta_by_id["i6"]["intent"] = "balance_inquiry"
    for row in beta_rows:
        row["system"] = "beta"
    for row in alpha_rows:
        row["system"] = "alpha"

    alpha = write_jsonl(alpha_rows, name="alpha.jsonl")
    beta = write_jsonl(beta_rows, name="beta.jsonl")

    code, out = run_referee(benchmark, [alpha, beta])

    assert code == 0
    scores = json.loads((out / "scores.json").read_text(encoding="utf-8"))
    comparison = scores["mcnemar"]["alpha vs beta"]
    assert comparison["b"] == 2
    assert comparison["c"] == 0
    assert comparison["p"] == pytest.approx(0.5)
