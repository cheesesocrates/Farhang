import copy

from referee_support import make_benchmark, perfect_rows, run_referee, sample, write_jsonl


def test_markdown_outputs(make_benchmark, sample, perfect_rows, write_jsonl, run_referee, capsys):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    pred = write_jsonl(perfect_rows)

    code, out = run_referee(benchmark, [pred])

    assert code == 0
    printed = capsys.readouterr().out
    scores_md = (out / "scores.md").read_text(encoding="utf-8")
    assert printed == scores_md

    assert "# Referee scores" in scores_md
    assert "| System | Intent acc [95% CI] |" in scores_md
    assert "### Token LID" in scores_md
    assert "### Intent per-label scores" in scores_md
    assert "### Intent confusion matrix" in scores_md
    assert "| Label | Precision | Recall | F1 |" in scores_md
    assert "| UR |" in scores_md
    assert "farhang@test" in scores_md

    critical_md = (out / "critical_misses.md").read_text(encoding="utf-8")
    assert "# CRITICAL misses" in critical_md
    assert "None." in critical_md


def test_critical_miss_is_reported(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    rows = copy.deepcopy(perfect_rows)
    by_id = {row["item_id"]: row for row in rows}
    by_id["i5"]["urgency"] = "NORMAL"

    code, out = run_referee(benchmark, [write_jsonl(rows)])

    assert code == 0
    critical_md = (out / "critical_misses.md").read_text(encoding="utf-8")
    assert "| i5 | fraud_report | fraud_report | NORMAL | true |" in critical_md
