import json

import pytest

from referee_support import (
    make_benchmark,
    perfect_rows,
    run_referee,
    sample,
    write_jsonl,
)


def test_tampered_items_refuses_to_run(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    (benchmark / "items.json").write_text(
        json.dumps(items, sort_keys=True, indent=2) + "\n\n", encoding="utf-8"
    )
    pred = write_jsonl(perfect_rows)

    code, out = run_referee(benchmark, [pred])

    assert code == 2
    assert not (out / "scores.json").exists()


def test_tampered_gold_refuses_to_run(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    (benchmark / "gold.json").write_text("[]\n", encoding="utf-8")
    pred = write_jsonl(perfect_rows)

    code, out = run_referee(benchmark, [pred])

    assert code == 2
    assert not (out / "scores.json").exists()


def test_tokenizer_version_mismatch_refuses(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    pred = write_jsonl(perfect_rows)

    code, out = run_referee(
        benchmark, [pred], extra_args=["--tokenizer-version", "tok-2"]
    )

    assert code == 2
    assert not (out / "scores.json").exists()


def test_privacy_version_match_runs(make_benchmark, sample, perfect_rows, write_jsonl, run_referee):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    pred = write_jsonl(perfect_rows)

    code, _ = run_referee(
        benchmark,
        [pred],
        extra_args=["--tokenizer-version", "tok-1", "--privacy-version", "priv-1"],
    )

    assert code == 0
