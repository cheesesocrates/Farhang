import json

import pytest

from referee_support import (
    make_benchmark,
    perfect_rows,
    run_referee,
    sample,
    write_jsonl,
)


def _write_metrics(path, item_ids, latencies, tokens, costs):
    lines = []
    for item_id, latency, prompt_tokens, cost in zip(item_ids, latencies, tokens, costs):
        row = {
            "item_id": item_id,
            "model": "mock",
            "provider": "mock",
            "prompt_tokens": prompt_tokens,
            "completion_tokens": 1,
            "latency_ms": latency,
            "cost_usd": cost,
            "retries": 0,
            "valid": True,
        }
        lines.append(json.dumps(row))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_efficiency_from_telemetry(make_benchmark, sample, perfect_rows, write_jsonl, run_referee, tmp_path):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    pred = write_jsonl(perfect_rows)
    item_ids = [item["item_id"] for item in items]
    metrics_path = _write_metrics(
        tmp_path / "metrics.jsonl",
        item_ids,
        latencies=[10, 20, 30, 40, 50, 60],
        tokens=[100, 200, 300, 400, 500, 600],
        costs=[0.01, 0.02, 0.03, 0.04, 0.05, 0.06],
    )

    code, out = run_referee(benchmark, [pred], metrics=[metrics_path])

    assert code == 0
    efficiency = json.loads((out / "scores.json").read_text(encoding="utf-8"))["systems"]["farhang@test"]["metrics"]["efficiency"]
    assert efficiency["available"] is True
    assert efficiency["llm_tokens_per_1000"]["value"] == pytest.approx(2100 * 1000 / 6, abs=1e-4)
    assert efficiency["llm_calls_per_1000"]["value"] == pytest.approx(1000.0, abs=1e-4)
    assert efficiency["cost_per_1000"]["value"] == pytest.approx(0.21 * 1000 / 6, abs=1e-4)
    assert efficiency["p50_latency_ms"]["value"] == pytest.approx(35.0, abs=1e-4)
    assert efficiency["p95_latency_ms"]["value"] == pytest.approx(57.5, abs=1e-4)


def test_metrics_count_must_match_predictions(make_benchmark, sample, perfect_rows, write_jsonl, run_referee, tmp_path):
    items, gold = sample
    benchmark = make_benchmark(items, gold)
    pred = write_jsonl(perfect_rows)
    metrics_path = _write_metrics(tmp_path / "metrics.jsonl", ["i1"], [1], [1], [0.0])

    code, _ = run_referee(benchmark, [pred, pred], metrics=[metrics_path])

    assert code == 3
