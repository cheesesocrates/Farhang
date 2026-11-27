# Traceability Matrix

Requirement → use case → module → WP → test. Reviewers use this to confirm nothing is orphaned.

| FR | Summary | UC | Module(s) | WP | Test(s) |
|---|---|---|---|---|---|
| FR-01 | Input limits | UC-01 | `api/` | P1 | `tests/api/test_validation.py` |
| FR-02 | Shared tokenizer, offsets | UC-01 | `tokenizer.py` | E1 | `tests/tokenizer/` |
| FR-03 | PII detection | UC-02 | `privacy.py` | E2 | `tests/privacy/test_detectors.py` |
| FR-04 | Vault request-scoped | UC-02 | `privacy.py`, `types.py` | E2, 00 | `tests/privacy/test_serialisation.py` |
| FR-05 | Masked-only downstream | UC-02, UC-04 | `pipeline.py` | 00 | `tests/privacy/test_no_leak.py` |
| FR-06 | LID labels + p | UC-01 | `lid/` | E4 | `tests/lid/tagger/` |
| FR-07 | Rule layer OTH | UC-01 | `lid/rules.py` | E3 | `tests/lid/rules/` |
| FR-08 | Trained tagger per pack | UC-17 | `lid/crf.py` | E4 | `tests/lid/tagger/` |
| FR-09 | UR-only normalisation | UC-01 | `normalise/` | E5 | `tests/normalise/` |
| FR-10 | EN lower + slang | UC-01 | `normalise/` | E5 | `tests/normalise/test_en_untouched.py` |
| FR-11 | Unseen variant inference | UC-01, UC-06 | `normalise/variants.py` | E5 | `tests/normalise/test_inference.py` |
| FR-12 | Homograph guard | UC-09 | `normalise/`, `cluster.py` | E5 | `tests/normalise/test_homographs.py` |
| FR-13 | Gazetteer entities | UC-01 | `entities.py` | E7 | `tests/entities/` |
| FR-14 | Amounts and dates | UC-01 | `entities.py` | E7 | `tests/entities/test_amounts.py` |
| FR-15 | Concepts longest-first | UC-01 | `concepts.py` | M2 | `tests/concepts/` |
| FR-16 | 15 intents + top-3 | UC-01 | `intent/` | M3, M4 | `tests/intent/` |
| FR-17 | Hybrid scoring | UC-01, UC-08 | `intent/__init__.py`, `rules.py` | M4 | `tests/intent/rules/` |
| FR-18 | Urgency, fraud forces CRITICAL | UC-03 | `intent/rules.py` | M4 | `tests/intent/test_urgency_property.py` |
| FR-19 | CRITICAL → HUMAN_PRIORITY | UC-03 | `router.py` | M5 | `tests/router/test_critical.py` |
| FR-20 | HANDLE vs LLM | UC-01, UC-04 | `router.py` | M5 | `tests/router/` |
| FR-21 | Compact masked payload | UC-04 | `router.py` | M5 | `tests/router/test_llm_payload.py` |
| FR-22 | τ/templates from config | UC-01 | `config.py`, `router.py` | 00, M1, M5 | `tests/router/test_config_driven.py` |
| FR-23 | Explanation path | UC-05 | `graph/queries.py`, `pipeline.py` | G1, 00 | `tests/api/test_explain.py` |
| FR-24 | timing_ms + pack_version | UC-01 | `pipeline.py` | 00 | `tests/pipeline/` |
| FR-25 | Other endpoints | UC-06/07/15/18 | `api/` | P1 | `tests/api/` |
| FR-26 | message_id | UC-06 | `api/`, `pipeline.py` | P1, 00 | `tests/api/` |
| FR-27 | Review queue | UC-06 | `learning.py` | M6 | `tests/learning/test_queue.py` |
| FR-28 | Feedback writes edges | UC-06 | `learning.py`, `graph/store.py` | M6, G1 | `tests/learning/test_loop_end_to_end.py` |
| FR-29 | Immediate effect | UC-06 | `graph/store.py` | G1 | `tests/learning/test_loop_end_to_end.py` |
| FR-30 | Pack validation, fail fast | UC-09, UC-18 | `packs.py` | E6 | `tests/packs/` |
| FR-31 | No code per pack | UC-09 | all | E6 | `tests/packs/test_no_pack_branches.py` |
| FR-32 | Tuning write-back | UC-10 | `scripts/tune_pack.py` | E8 | `tests/scripts/tune/` |
| FR-33 | Pack selection, 404 | UC-08 | `api/` | P1 | `tests/api/test_validation.py` |
| FR-34 | Digest lock | UC-11, UC-12 | `benchmark/` | V1, V2 | `tests/benchmark/referee/` |
| FR-35 | Token alignment check | UC-12 | `referee.py` | V2 | `tests/benchmark/referee/` |
| FR-36 | Metrics + CI + McNemar | UC-12 | `referee.py` | V2 | `tests/benchmark/referee/test_referee_math.py` |
| FR-37 | scores.json/md | UC-12, UC-14 | `referee.py` | V2 | `tests/benchmark/referee/` |
| FR-38 | Fair baseline | UC-13 | `run_llm.py`, `prompt.py` | V3 | `tests/benchmark/runner/` |
| FR-39 | Probe | UC-13 | `probe.py` | V3 | `tests/benchmark/runner/` |
| FR-40 | Four tabs | UC-05/08/14/15 | `web/` | P2 | `tests/web/` |
| FR-41 | Live panel content | UC-05 | `web/js/live.js` | P2 | `tests/web/` |
| FR-42 | Benchmark from scores.json | UC-14 | `web/js/benchmark.js` | P2 | `tests/web/test_no_literals.py` |
| FR-43 | Insights aggregation | UC-15 | `insights.py` | M7 | `tests/insights/` |
| FR-44 | Source labels | UC-16 | `data/` | D2, D3 | `tests/data/` |
| FR-45 | Splits by writer | UC-16 | `data/splits.py` | D7 | `tests/data/test_splits.py` |

## NFR coverage

| NFR | Verified by | WP |
|---|---|---|
| NFR-01 latency | `scripts/bench_latency.py` | V4 |
| NFR-02 startup | startup log, `tests/graph/test_load_time.py` | G1, P1 |
| NFR-03 no PII leak | `tests/privacy/test_no_leak.py` | E2 |
| NFR-04 baseline masked | `tests/benchmark/runner/test_baseline_masked.py` | V3 |
| NFR-05 CRITICAL recall | referee + `critical_misses.md` | V2, V4 |
| NFR-06 reproducible scores | CI referee re-run | V4 |
| NFR-07 training determinism | determinism tests | E4, M3 |
| NFR-08 stdlib measurement | `tests/benchmark/test_stdlib_only.py` | V2 |
| NFR-09 zero-code pack | K2 handoff diff | K2 |
| NFR-10 inspectability | UC-05 tests | P2, 00 |
| NFR-11–13 deploy | WP-P3 checklist | P3 |
| NFR-14 secrets | hook + review | 00 |
| NFR-15 typed contracts | mypy | 00 |
| NFR-16 coverage | pytest-cov | all |
| NFR-17 demo flow | rehearsal | P4 |
| NFR-18 accessibility | manual checklist | P2 |
| NFR-19 cost cap | `tests/benchmark/runner/test_runner_cap.py` | V3 |
| NFR-20 claims traceable | P4 cross-check list | P4 |
| NFR-21 robustness | `tests/api/test_robustness.py` | P1 |
| NFR-22 concurrent feedback | `tests/learning/test_concurrent_feedback.py` | M6 |
