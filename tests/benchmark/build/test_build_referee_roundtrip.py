"""The built benchmark must be accepted by WP-V2's referee (UC-11 -> UC-12).

Builds a fixture benchmark, feeds it to ``benchmark/referee.py`` with a perfect
prediction file, and checks every metric is 1.0 with zero invalid items.  This
is the contract seam between WP-V1 and WP-V2.
"""
from __future__ import annotations

import json

import build_support as support
from benchmark import build_benchmark

referee = support.load_referee()


def _build(tmp_path, monkeypatch, lang="ur", with_lid=True):
    root = support.install_data_root(monkeypatch, tmp_path, lang=lang)
    if with_lid:
        records = support.UR_TEST_RECORDS if lang == "ur" else support.HI_TEST_RECORDS
        support.write_lid_gold(
            root,
            lang,
            support.lid_gold_for(records, lambda tokens: ["UR"] * len(tokens)),
        )
    return build_benchmark.build(version="v1", lang=lang, benchmark_root=tmp_path / "bench")


def _read(summary, name):
    return json.loads((summary["out_dir"] / name).read_text(encoding="utf-8"))


def _score(tmp_path, summary, predictions, extra_args=()):
    pred_path = support.write_jsonl(tmp_path / "pred.jsonl", predictions)
    out = tmp_path / "scores"
    code = referee.main(
        [
            "--benchmark", str(summary["out_dir"]),
            "--pred", str(pred_path),
            "--out", str(out),
            *extra_args,
        ]
    )
    assert code == 0
    return json.loads((out / "scores.json").read_text(encoding="utf-8"))


def test_perfect_predictions_score_exactly_one(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    items = _read(summary, "items.json")
    gold = _read(summary, "gold.json")
    scores = _score(tmp_path, summary, support.perfect_predictions(items, gold))

    system = scores["systems"]["fixture@perfect"]
    assert system["invalid_items"] == 0
    assert system["missing_items"] == 0
    assert system["extra_items"] == 0
    assert system["metrics"]["intent"]["accuracy"]["value"] == 1.0
    assert system["metrics"]["intent"]["macro_f1"]["value"] == 1.0
    assert system["metrics"]["lid"]["accuracy"]["value"] == 1.0
    assert system["metrics"]["lid"]["macro_f1"]["value"] == 1.0
    assert system["metrics"]["urgency"]["critical_recall"]["value"] == 1.0
    assert system["metrics"]["urgency"]["critical_precision"]["value"] == 1.0
    assert system["critical_misses"] == []
    assert scores["benchmark"]["n_items"] == summary["n_items"]
    assert scores["benchmark"]["items_sha256"] == summary["items_sha256"]
    assert scores["benchmark"]["gold_sha256"] == summary["gold_sha256"]


def test_referee_accepts_recorded_versions(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    items = _read(summary, "items.json")
    gold = _read(summary, "gold.json")
    scores = _score(
        tmp_path,
        summary,
        support.perfect_predictions(items, gold),
        extra_args=(
            "--tokenizer-version", summary["metadata"]["tokenizer_version"],
            "--privacy-version", summary["metadata"]["privacy_version"],
        ),
    )
    assert scores["benchmark"]["tokenizer_version"] == build_benchmark.TOKENIZER_VERSION
    assert scores["benchmark"]["privacy_version"] == build_benchmark.PRIVACY_VERSION


def test_referee_rejects_a_stale_tokenizer_version(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    items = _read(summary, "items.json")
    gold = _read(summary, "gold.json")
    pred_path = support.write_jsonl(tmp_path / "pred.jsonl", support.perfect_predictions(items, gold))
    code = referee.main(
        [
            "--benchmark", str(summary["out_dir"]),
            "--pred", str(pred_path),
            "--out", str(tmp_path / "scores"),
            "--tokenizer-version", "0.0-stale",
        ]
    )
    assert code == 2


def test_referee_rejects_a_tampered_items_file(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    items = _read(summary, "items.json")
    gold = _read(summary, "gold.json")
    pred_path = support.write_jsonl(tmp_path / "pred.jsonl", support.perfect_predictions(items, gold))

    items_path = summary["out_dir"] / "items.json"
    items_path.write_text(
        json.dumps(items, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tampered = json.loads(items_path.read_text(encoding="utf-8"))
    tampered[0]["masked_text"] = tampered[0]["masked_text"] + " extra"
    items_path.write_text(
        json.dumps(tampered, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    code = referee.main(
        [
            "--benchmark", str(summary["out_dir"]),
            "--pred", str(pred_path),
            "--out", str(tmp_path / "scores"),
        ]
    )
    assert code == 2
    assert not (tmp_path / "scores" / "scores.json").exists()


def test_lid_absent_benchmark_still_scores_intent(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch, with_lid=False)
    items = _read(summary, "items.json")
    gold = _read(summary, "gold.json")
    assert all(set(row["lid"]) == {"IGN"} for row in gold)

    rows = support.perfect_predictions(items, gold)
    for row in rows:
        row.pop("lid")
    scores = _score(tmp_path, summary, rows)
    system = scores["systems"]["fixture@perfect"]
    assert system["metrics"]["lid"]["available"] is False
    assert system["metrics"]["lid"]["accuracy"]["value"] is None
    assert system["metrics"]["intent"]["accuracy"]["value"] == 1.0


def test_hinglish_benchmark_scores_on_its_own(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch, lang="hi")
    items = _read(summary, "items.json")
    gold = _read(summary, "gold.json")
    scores = _score(tmp_path, summary, support.perfect_predictions(items, gold))
    assert scores["benchmark"]["n_items"] == len(support.HI_TEST_RECORDS)
    assert scores["systems"]["fixture@perfect"]["metrics"]["intent"]["accuracy"]["value"] == 1.0


def test_a_wrong_prediction_lowers_intent_accuracy(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    items = _read(summary, "items.json")
    gold = _read(summary, "gold.json")
    rows = support.perfect_predictions(items, gold)
    rows[0]["intent"] = "out_of_scope"
    scores = _score(tmp_path, summary, rows)
    accuracy = scores["systems"]["fixture@perfect"]["metrics"]["intent"]["accuracy"]["value"]
    assert 0.0 < accuracy < 1.0
