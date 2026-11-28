wp: WP-E5  
status: review
updated_at: 2026-11-28  
branch: wp/WP-E5-normalise  
head_commit: b5ddab44e84efd73fca404f77b9fa919000559eb

## Done

- Implemented offline candidate-edge clustering in [cluster.py](</D:/5th Sem/Projects/farhang-wt/WP-E5/farhang/normalise/cluster.py>), with connected components, a pairwise chaining guard, frequency-based canonical selection and deterministic output.
- Added configurable scoring weights, phonetic rules and edge/split thresholds. The graph builder remains responsible for excluding homographs from cluster edges.
- Added [test_cluster.py](</D:/5th Sem/Projects/farhang-wt/WP-E5/tests/normalise/test_cluster.py>) with `test_empty_and_singletons`, `test_chaining_guard_scores_missing_internal_pair`, `test_determinism_and_frequency_canonical`, `test_threshold_and_rules_are_forwarded`, and `test_separate_split_threshold_and_ignore_unknown_candidates`.
- Existing tests cover phonetic examples and homograph inference. AT-01.7 concerns the already-implemented normaliser and was outside this change’s restricted scope.

## Tests

- Area suite: **not run**; execution was prohibited by the task instructions.
- Full suite: **not run** for the same reason.
- `git diff --check`: passed.

## Contract

- Changes requested: none; `.agents/` is read-only.
- The existing graph builder calls the backend without pack weights, rules, frequencies or thresholds. It therefore uses documented defaults; integration with pack-specific settings remains open.

## Rules check

- Considered R-11, R-13, R-15, R-17, R-26, R-30, R-34, R-51 and R-57.

## Open items / risks

- Tests and clustering behavior require integrator verification.
- The changes are **uncommitted**: staging and commits were prohibited by the task instructions.
- The claim remains `in_progress`; the integrator must update it and record this handoff.

## For the integrator

- Review and run `tests/normalise` and the full suite, then commit the two changed files.
- Connect the graph builder’s pack-specific configuration and frequencies to the clustering backend under the owning WP.
## Integrator verification
- Full suite: 442 passed. build_graph.py --all: hi-roman-en clustered; ur-roman-en seed-only (corpus is one sample file, no non-seed surfaces).
- Earlier E5 work (phonetic, variants, normalise) was done by the integrator and merged before this pass.
