wp: WP-V4  
status: partial
updated_at: 2026-11-28  
branch: wp/WP-V4-analysis  
head_commit: 23bc994509ff50cbe97ce756b52bcfa809f53c7e

## Done

- Added [predict_farhang.py](</D:/5th Sem/Projects/farhang-wt/WP-V4/benchmark/predict_farhang.py>) to run the pipeline and reject predictions whose tokens do not align with benchmark tokens.
- Added [analyse.py](</D:/5th Sem/Projects/farhang-wt/WP-V4/benchmark/analyse.py>) to render a score table, masked CRITICAL misses, an intent F1 SVG, and H1–H5 as **not testable yet**.
- Added [bench_latency.py](</D:/5th Sem/Projects/farhang-wt/WP-V4/scripts/bench_latency.py>) to summarize warm pipeline stage timings.
- Added [test_tools.py](</D:/5th Sem/Projects/farhang-wt/WP-V4/tests/benchmark/analyse/test_tools.py>) with tests named `test_scores_report_intervals_and_unknown_hypotheses`, `test_critical_misses_only_include_masked_text_and_id`, `test_svg_escapes_labels`, `test_prediction_alignment_and_referee_fields`, and `test_latency_excludes_warmup_and_reports_percentiles`.

## Tests

- Area suite: **not run**, as instructed.
- Full suite: **not run**, as instructed. No test summary is available.

## Contract

- Changes requested: none; `.agents/` was read-only.
- Deviations: acceptance remains incomplete. Referee reproduction cannot be verified without the frozen benchmark and predictions. Analysis does not yet compute hypothesis outcomes or produce reliability and coverage-versus-precision diagrams; the referee’s aggregate output lacks the required confidence and threshold data.

## Rules check

- Considered R-02, R-09, R-10, R-14, R-20, R-21, R-51 and R-53.

## Open items / risks

- The implementation is unexecuted and needs integrator verification.
- No benchmark results or latency measurements were generated.
- Files remain uncommitted because git staging and commits were prohibited in this session.

## For the integrator

Run the area and full test suites, resolve the missing analysis inputs and outputs, verify referee reproducibility once the benchmark is frozen, and commit the four files above.
## Integrator verification
- Fixed latency test fake (warm-up value was consumed by the wrong call); code was correct.
- Full suite: 437 passed.
- PARTIAL: H1-H5 verdicts, reliability and coverage-vs-precision figures not done; integrator finishes them against the frozen benchmark.
