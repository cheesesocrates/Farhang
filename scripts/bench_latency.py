"""Measure warm pipeline stage timings on masked benchmark items."""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _percentile(values, p):
    ordered = sorted(values)
    pos = (len(ordered) - 1) * p
    lo, hi = math.floor(pos), math.ceil(pos)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)


def _measure(pipeline, items, count, warmup, pack=None):
    if not items or count < 1 or warmup < 0:
        raise ValueError('items and count must be non-empty; warmup must be non-negative')
    samples = {}
    for i in range(warmup + count):
        item = items[i % len(items)]
        result = pipeline.understand(item['masked_text'], pack or item['pack'])
        if i >= warmup:
            for stage, value in result.timing_ms.model_dump().items():
                samples.setdefault(stage, []).append(value)
    return {stage: {f'p{p}': _percentile(values, p / 100) for p in (50, 95, 99)}
            for stage, values in samples.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--benchmark', type=Path, default=ROOT / 'benchmark/v1')
    parser.add_argument('--out', type=Path, default=ROOT / 'results/metrics/latency.jsonl')
    parser.add_argument('--count', type=int, default=1000)
    parser.add_argument('--warmup', type=int, default=10)
    parser.add_argument('--pack')
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location('farhang_benchmark_runner', ROOT / 'benchmark/predict_farhang.py')
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    items = json.loads((args.benchmark / 'items.json').read_text(encoding='utf-8'))
    stages = _measure(runner._pipeline(), items, args.count, args.warmup, args.pack)
    sha = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    row = {'count': args.count, 'warmup': args.warmup, 'source_items': len(items),
           'git_sha': sha, 'pack': args.pack, 'stages_ms': stages}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(row, sort_keys=True) + '\n', encoding='utf-8')
    print(f'Wrote latency summary for {args.count} messages to {args.out}')


if __name__ == '__main__':
    main()
