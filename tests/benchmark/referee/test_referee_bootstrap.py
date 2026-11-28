import json

from referee_support import make_benchmark, perfect_rows, run_referee, sample, write_jsonl


def test_bootstrap_is_deterministic(make_benchmark, sample, perfect_rows, write_jsonl, run_referee, tmp_path):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    pred = write_jsonl(perfect_rows)

    code_a, out_a = run_referee(benchmark, [pred], out=tmp_path / "out_a")
    code_b, out_b = run_referee(benchmark, [pred], out=tmp_path / "out_b")

    assert code_a == 0 and code_b == 0
    for name in ("scores.json", "scores.md", "critical_misses.md"):
        assert (out_a / name).read_bytes() == (out_b / name).read_bytes()

    scores = json.loads((out_a / "scores.json").read_text(encoding="utf-8"))
    assert scores["bootstrap"] == {"confidence": 0.95, "resamples": 1000, "seed": 20261128}
