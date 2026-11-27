# ADR-0013: Digest-Frozen Benchmark and Stdlib-Only Referee

**Status:** Accepted

**Context.** "Build the measurement before the product" and "never claim what we did not measure" (DESIGN §0.1–§0.2).

**Decision.**
- `benchmark/v1/{items,gold,benchmark}.json` in canonical JSON (sorted keys, UTF-8, `\n`), with SHA-256 digests of items and gold and the tokenizer/privacy versions in `benchmark.json`.
- The referee verifies digests and versions, validates exact token alignment, scores every DESIGN §9.3 metric, computes message-level bootstrap 95% CIs (1,000 resamples, seed 20261128, percentile) and exact McNemar between systems. It uses the standard library only.
- The Hinglish benchmark is separate: `benchmark/v1-hi/`.
- Freezing is approved by the owner and marked with git tag `benchmark-v1`.

**Consequences.**
- \+ Anyone can reproduce the numbers on plain Python 3.11. Tampering is detectable.
- − Metric code is hand-written and must be tested against hand-computed examples.
