wp: WP-D2  
status: review
updated_at: 2026-11-28T11:45:24+05:00  
branch: wp/WP-D2-collection  
head_commit: c71189d42da2d5dfe63459dba063025c426e70a3

## Done

- Added Roman Urdu and Hindi-English writer briefs with 15 situation prompts, fake PII values and anonymous writer-code instructions.
- Added a Google Form specification, WhatsApp invitation and manual CSV template.
- Added a standard-library cleaner for wide Form exports and long manual CSVs. It assigns provisional scenario labels and default urgency, removes duplicates, replaces detected PII with canaries and emits the contracted JSONL fields.
- Added tests for both CSV shapes, schema, deduplication, timestamps, PII replacement and invalid metadata.

Files changed:

- [writer_brief_ur.md](<D:/5th Sem/Projects/farhang-wt/WP-D2/data/forms/writer_brief_ur.md>)
- [writer_brief_hi.md](<D:/5th Sem/Projects/farhang-wt/WP-D2/data/forms/writer_brief_hi.md>)
- [google_form_spec.md](<D:/5th Sem/Projects/farhang-wt/WP-D2/data/forms/google_form_spec.md>)
- [whatsapp_message.txt](<D:/5th Sem/Projects/farhang-wt/WP-D2/data/forms/whatsapp_message.txt>)
- [manual_template.csv](<D:/5th Sem/Projects/farhang-wt/WP-D2/data/forms/manual_template.csv>)
- [clean.py](<D:/5th Sem/Projects/farhang-wt/WP-D2/data/clean.py>)
- [test_clean.py](<D:/5th Sem/Projects/farhang-wt/WP-D2/tests/data/human/test_clean.py>)

## Tests

- Area suite: **not run**; the session instructions prohibit Python and pytest.
- Full suite: **not run** for the same reason.
- Tests written: `test_wide_bom_dedupe_schema_and_timestamp`, `test_long_shape_and_determinism`, `test_pii_replacement_and_canary_preservation`, `test_invalid_metadata_fails_without_writing`.
- `git diff --check` reported no errors, but the new files are untracked and therefore were not covered by that check.

## Contract

- Changes requested: none.
- Deviations: free responses are counted but excluded from JSONL until a human assigns a scenario; the record schema has no unlabelled intent value. City remains in the CSV because the JSONL schema has no region field.

## Rules check

- Considered R-03, R-05, R-07, R-20, R-21, R-51 and R-52.

## Open items / risks

- Automated PII detection is pattern-based and cannot guarantee detection of every format; review cleaned records before use.
- Intent and urgency are provisional. Human labelling and token gold remain for a later pass after guideline sign-off.
- Collection and acceptance counts are not yet available.
- Changes remain **uncommitted and untested** under the session restrictions.

## For the integrator

Run the area and full test suites, review the cleaner against real export headers, and commit the listed files using `Refs: WP-D2, UC-16, R-03`. The integrator must also record the handoff and update the claim; `.agents/` was read-only in this session.
## Integrator verification
- Removed a stray diff "+" in data/clean.py that broke record building.
- tests/data/human: 4 passed; full suite 396 passed.
- Collection tooling only; no human messages, labels or token gold yet (await guideline sign-off and team collection).
