# Non-Functional Requirements

Every NFR has a measurable fit criterion and a way to verify it.

| ID | Quality | Requirement | Fit criterion | Verified by |
|---|---|---|---|---|
| NFR-01 | Performance | Pipeline latency on CPU, excluding any LLM call | p50 < 50 ms, p95 < 150 ms over the benchmark, warm process | `scripts/bench_latency.py` → `results/metrics/latency.jsonl` |
| NFR-02 | Performance | Startup time | All packs loaded, graph < 2 s per pack, process ready < 20 s | Startup log line `ready in X s` |
| NFR-03 | Privacy | No raw PII outside the request | 0 occurrences of any test PII string in logs, responses, overlay files, telemetry or the LLM payload | `tests/privacy/test_no_leak.py` (canary values) |
| NFR-04 | Privacy | Baseline input parity | Baseline receives exactly the masked text the router would send | `tests/benchmark/test_baseline_masked.py` |
| NFR-05 | Safety | CRITICAL recall | Reported with CI. Every miss listed in `results/critical_misses.md` | Referee |
| NFR-06 | Reproducibility | Scores reproducible from committed predictions | `python benchmark/referee.py …` regenerates `scores.json` byte-identical | CI step |
| NFR-07 | Reproducibility | Training determinism | Fixed seeds in every training script; the seed is recorded in the model card | Code review |
| NFR-08 | Portability | Measurement code has no third-party deps | `benchmark/*.py` import only the stdlib | `tests/benchmark/test_stdlib_only.py` (AST import scan) |
| NFR-09 | Extensibility | New pack needs zero code changes | Hinglish pack added with no diff under `farhang/` | `git diff --stat` in WP-E8 handoff |
| NFR-10 | Inspectability | Every stage's output is visible | API `explain=true` returns every stage's output; UI renders it | UC-05 acceptance test |
| NFR-11 | Availability (demo) | Deployment reachable from a phone on mobile data | Manual check, logged in the WP-P3 handoff with timestamp | Checklist |
| NFR-12 | Deployability | One container | `docker build` + `docker run -p 7860:7860` serves API + UI | WP-P3 |
| NFR-13 | Size | Image size | < 2.5 GB. Models loaded from the image, no download at request time | `docker images` |
| NFR-14 | Security | Secrets | No secret in git history. Keys only via env vars | Hook + review |
| NFR-15 | Maintainability | Typed contracts | All stage I/O uses `farhang/types.py`. `mypy --strict farhang/types.py` passes | CI |
| NFR-16 | Maintainability | Test coverage of stage modules | ≥ 80% line coverage on `farhang/` (excluding training code) | `pytest --cov` |
| NFR-17 | Usability | Demo flow | §11.3 steps 1–5 complete in ≤ 2 minutes with no reload | Rehearsal |
| NFR-18 | Accessibility | UI contrast and keyboard | Text contrast ≥ 4.5:1. All controls reachable by keyboard. Urgency is not shown by colour alone (badge text too) | Manual check |
| NFR-19 | Cost control | Baseline spending | The runner stops at the configured cost cap. Runs are resumable without re-billing completed items | `tests/benchmark/test_runner_cap.py` |
| NFR-20 | Honesty | Claims traceable | Every number in README/deck/video exists in `results/scores.json` | WP-P4 checklist, owner sign-off |
| NFR-21 | Robustness | Hostile input | Empty, whitespace-only, emoji-only, 2,000-char and mixed-script input return 200 or 4xx, never 500 | `tests/api/test_robustness.py` |
| NFR-22 | Concurrency | Learning-loop writes | Concurrent feedback requests never corrupt the overlay (file lock + append-only) | `tests/learning/test_concurrent_feedback.py` |
