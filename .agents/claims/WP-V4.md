wp: WP-V4
agent: codex (launched by integrator)
claimed_at: 2026-11-28T11:56:49+05:00
branch: wp/WP-V4-analysis
worktree: ../farhang-wt/WP-V4
status: in_progress
write_set:
  - benchmark/predict_farhang.py
  - benchmark/analyse.py
  - scripts/bench_latency.py
  - results/scores.*
  - results/critical_misses.md
  - results/figures/
  - results/predictions/farhang*.jsonl
  - results/metrics/latency.jsonl
  - tests/benchmark/analyse/
