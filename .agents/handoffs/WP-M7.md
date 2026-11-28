wp: WP-M7  
status: review
updated_at: 2026-11-28T11:33:59+05:00  
branch: wp/WP-M7-insights  
head_commit: 7c317a1a02f25007583a6a7e7164a717764e685e

## Done

- **AT-15.1:** Implemented hourly intent, concept and urgency counts by region, plus top intents, handled share, replay indication and rising intents when a seven-day baseline is available. Added `test_AT_15_1_hourly_counts_and_filters` and `test_rising_requires_complete_baseline`.
- **AT-15.2:** Implemented `JsonlSink` using the text-free `ResultRecord` contract. Preserved `NullSink` and `load_records`. Added `test_AT_15_2_sink_never_stores_message_or_token_text`.
- Added a replay CLI that validates all input before processing, rejects benchmark and human test paths, and requires human writer IDs to match a supplied split manifest. Added `test_replay_input_rejects_test_writers_and_unlabelled_rows` and `test_replay_forbids_benchmark_and_human_test_paths`.

## Tests

- `python -m pytest tests/insights -q`: **not run**, as instructed.
- `python -m pytest -q`: **not run**, as instructed.
- `git diff --check`: passed for tracked changes, with a line-ending warning.

## Contract

- Changes requested: none; `.agents/` is read-only.
- Deviations: the replay script reads validated JSONL directly because `data/loaders.py` does not yet exist. Its human-writer protection depends on the supplied manifest being authoritative.

## Rules check

Considered R-03, R-05, R-13, R-20, R-21, R-51 and R-57.

## Open items / risks

- **Tests and commits remain for the integrator.** Changes are uncommitted.
- `ResultRecord` carries only an unknown-surface count, so `new_spellings` is empty: individual spellings cannot be recovered from the contract.
- The replay loader should be reconciled with WP-D7’s leakage guard when available. Review the trusted writer manifest before replaying human data.

## For the integrator

Changed files:

- [farhang/insights.py](</D:/5th Sem/Projects/farhang-wt/WP-M7/farhang/insights.py>)
- [scripts/seed_insights.py](</D:/5th Sem/Projects/farhang-wt/WP-M7/scripts/seed_insights.py>)
- [tests/insights/test_aggregate.py](</D:/5th Sem/Projects/farhang-wt/WP-M7/tests/insights/test_aggregate.py>)
- [tests/insights/test_no_text.py](</D:/5th Sem/Projects/farhang-wt/WP-M7/tests/insights/test_no_text.py>)
- [tests/insights/test_seed.py](</D:/5th Sem/Projects/farhang-wt/WP-M7/tests/insights/test_seed.py>)
## Integrator verification
```
tests/insights: 5 passed; full suite: 107 passed
```
