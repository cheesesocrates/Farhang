# CONTRACT: `scripts/` (offline tooling)

## Purpose
Command-line jobs that run **outside** the request path: building graphs, tuning packs, training models, benchmarking latency, seeding demo insights, fetching models at build time.

## Owners
| Script | WP |
|---|---|
| `build_graph.py` | WP-G1 |
| `tune_pack.py` | WP-E8 |
| `train_lid.py` | WP-E4 |
| `train_intent.py` | WP-M3 |
| `seed_insights.py` | WP-M7 |
| `bench_latency.py` | WP-V4 |
| `fetch_models.py` | WP-P3 |

## Normative rules
- Every script: `argparse` CLI, `--seed` where randomness exists (default 13), `--help` text, non-zero exit on failure, a printed summary.
- Read data only through `data/loaders.py` (leakage guard). Never read `benchmark/` (except `bench_latency.py`, which reads items for timing only, never gold).
- Write outputs only to the owner WP's paths (`models/…`, `packs/*/build/`, `results/…`, the `tuned:` block of `pack.yaml` for `tune_pack.py`).
- τ/α changes are written as proposals to `results/tuning/*.json`, never directly into `config/`.
- Deterministic given the same seed and data. Record seed, data counts by source, and git SHA in outputs.

## Must not
Run on import (use `if __name__ == "__main__":`), call LLM APIs, or modify seed pack files.

## Tests
`tests/scripts/<script>/`, owned by the script's WP.
