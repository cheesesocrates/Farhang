"""WP-M3: intent training determinism and leakage guard (AT-17.2)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("train_intent", ROOT / "scripts" / "train_intent.py")
ti = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ti)  # type: ignore[union-attr]
FIX = "tests/fixtures/intent/mini_train.jsonl"


def _train():
    recs = ti.load_records([FIX])
    feats, _ = ti.featurise([r["text"] for r in recs], "xx-none")
    y = [r["intent"] for r in recs]
    clf = ti.train_model("tfidf", feats, y, ["DEBITED", "NOT_RECEIVED"])
    return clf.predict_logits_batch(feats[:20])


def test_AT_17_2_same_seed_identical_predictions():
    assert _train() == _train()


def test_logits_are_log_probs():
    lg = _train()[0]
    import math
    assert abs(sum(math.exp(v) for v in lg.values()) - 1.0) < 1e-6


@pytest.mark.parametrize("bad", ["benchmark/v1/items.json", "data/human/ur/test.jsonl", "data/lid/splits/test.csv"])
def test_guard_refuses_test_and_benchmark(bad):
    from farhang.errors import LeakageError
    with pytest.raises(LeakageError):
        ti.guard(ROOT / bad)


def test_temperature_reduces_nll():
    logits = [{"a": 0.0, "b": -3.0}, {"a": -3.0, "b": 0.0}, {"a": 0.0, "b": -3.0}, {"a": 0.0, "b": -3.0}]
    gold = ["a", "b", "b", "a"]
    t = ti.fit_temperature(logits, gold)
    from farhang.intent.calibrate import apply_temperature
    assert ti.nll([apply_temperature(x, t) for x in logits], gold) <= ti.nll([apply_temperature(x, 1.0) for x in logits], gold)
