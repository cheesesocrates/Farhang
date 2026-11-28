wp: WP-D7  
status: review
updated_at: 2026-11-28T11:49:52+05:00  
branch: wp/WP-D7-splits  
head_commit: 055ae886d39cce18c007d5303b93924b41c7e7d3

## Done

- Implemented writer-disjoint splits, explicit `template_id` grouping, normalized exact deduplication, near-duplicate flags, and manifests with counts and hashes in [data/splits.py](</D:/5th Sem/Projects/farhang-wt/WP-D7/data/splits.py>).
- Implemented test-split, held-out-writer and benchmark-path guards, plus synthetic-data loading, in [data/loaders.py](</D:/5th Sem/Projects/farhang-wt/WP-D7/data/loaders.py>).
- Added AT-16.2 coverage in [test_splits.py](</D:/5th Sem/Projects/farhang-wt/WP-D7/tests/data/test_splits.py>) and AT-17.1 coverage in [test_loader_guard.py](</D:/5th Sem/Projects/farhang-wt/WP-D7/tests/data/test_loader_guard.py>).

## Tests

- Area suite: **not run**; Python execution was prohibited for this session.
- Full suite: **not run** for the same reason.
- Tests written: `test_AT_16_2_writer_template_and_exact_deduplication`, `test_near_duplicates_flagged_across_splits`, `test_all_test_hinglish`, `test_AT_17_1_test_writer_and_test_split_are_refused`, `test_benchmark_path_is_refused`, and `test_load_synthetic_accepts_only_training_sources`.

## Contract

- Changes requested: none.
- Deviations: none identified; implementation remains unverified.

## Rules check

- Considered R-03, R-05, R-50, R-51 and R-52.

## Open items / risks

- The cleaned record schema does not specify a template identifier. Grouping applies when records contain `template_id`; the integrator should confirm that convention.
- The four files are **untracked and uncommitted**. Git staging and commits were prohibited for this session.
- No generated split data exists yet.

## For the integrator

Run the area and full suites, review the template identifier convention, and commit the four listed files. Update the claim and handoff after verification.
## Integrator verification
- Full suite: 402 passed (6 new).
- template_id grouping accepted as an optional convention (clean.py does not emit it; writer grouping is the primary guard).
