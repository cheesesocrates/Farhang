wp: WP-E1  
status: review
updated_at: 2026-11-28  
branch: wp/WP-E1-tokenizer  
head_commit: 79b01f714ef83079ffe4f055cfbe4efeb53ad90c

## Done

- Replaced the tokenizer stub in [farhang/tokenizer.py](</D:/5th Sem/Projects/farhang-wt/WP-E1/farhang/tokenizer.py>) with a precompiled regex tokenizer, original-offset mapping, token kinds and version constant.
- Added 45 table-driven cases, mixed-script and offset checks, seeded Unicode fuzzing, and a timing test in [test_tokenizer.py](</D:/5th Sem/Projects/farhang-wt/WP-E1/tests/tokenizer/test_tokenizer.py>).
- Added tests named `test_atomic_cases`, `test_mixed_script_punctuation_and_plain`, `test_AT_01_2_placeholder_original_offsets`, `test_AT_01_1_golden_tokenization`, `test_AT_01_6_deterministic`, `test_unicode_fuzz_seeded`, and `test_performance_200_chars`.

## Tests

- Area suite: **not run**, as instructed.
- Full suite: **not run**, as instructed.
- `git diff --check`: passed. No timing measurement is available.

## Contract

- Changes requested: none.
- Standalone emails use kind `url` because `TokenKind` has no `email` value. Masked emails use `placeholder`.
- `a/c` and internal apostrophes stay within word tokens; repeated punctuation becomes individual tokens. These decisions are documented in the module.
- The UC-01 test names cover tokenizer-relevant portions only; they do not verify the other stages’ end-to-end acceptance criteria.

## Rules check

- Considered R-10, R-12, R-13, R-20, R-51 and R-52.

## Open items / risks

- Acceptance, fuzzing and performance remain **unverified** until the integrator runs the tests. The test permits 1 ms per message; the 0.3 ms target has not been measured.
- Changes are uncommitted, as instructed.

## For the integrator

Run the tokenizer area and full suites, resolve any failures, then commit the two changed files. The `.agents/` claim and handoff were left unchanged as instructed.
## Integrator verification
- Number pattern fixed to accept both western (2,000,000) and lakh (1,50,000) comma grouping; required by tests/entities.
- Full suite: 374 passed. Measured 0.12 ms per 200-char message (target < 0.3 ms).
