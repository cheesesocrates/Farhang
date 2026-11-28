wp: WP-D1
status: review
updated_at: 2026-11-28T02:13:44+05:00
branch: wp/WP-D1-guidelines
head_commit: ecfc3ba

## Done
- Added `data/guidelines.md` with `Status: draft, awaiting owner sign-off` as the first line; labelling remains blocked until owner approval.
- Defined the ordered UR/EN/OTH/IGN token policy and 62 worked contextual examples, including every requested homograph, single letters, names/brands, laughter, emoji, amounts, and placeholders.
- Defined all 15 DESIGN §8.1 intents with one-line definitions, two explicitly illustrative non-data messages each, and specific tie-breaks.
- Added default-and-raise-only urgency rules aligned with BR-01–BR-06, including every configured fraud signal/pair forcing CRITICAL.
- Added independent human-writer rules: own wording, no AI/peer copying, one message per situation prompt, natural variation, random writer ids, and only the five UC-02 fake PII canaries.
- Added the independent seeded 20% double-annotation procedure, pre-adjudication Cohen's kappa calculations, reconciliation, gold-only IGN handling, and BR-14 scoring treatment.

## Tests
- WP-D1 area tests: none applicable; its exclusive write set is documentation only and contains no `tests/<area>/` path.
- command: shared-venv Python inline structural assertions for status line, sequential example count, exact intent set/order, two illustrations per intent, canaries, amounts, kappa, and 20% sample
- result: `PASS: 62 worked LID examples; all 15 intents with two illustrations; required canaries and adjudication policy present.`
- command: `"D:/5th Sem/Projects/Farhang/.venv/Scripts/python.exe" -m pytest -q`
- full suite: `no tests ran in 0.02s` (pytest exit code 5: zero tests collected; no test failures). No existing tests were available in this worktree snapshot.
- command: `git diff --check -- data/guidelines.md`
- result: passed with no output.

## Contract
- changes requested: none
- deviations: none

## Rules check
- R-IDs consciously considered: R-03, R-11, R-12, R-20, R-21, R-23, R-24, R-50, R-51, R-55.
- Human-test integrity (R-03), common writer/template splitting responsibilities (R-05), frozen-benchmark token alignment (R-09/R-10), privacy masking (R-20–R-22), urgency/routing (R-23/R-24), and BR-01–BR-06/BR-14 are reflected without changing another WP's files.

## Open items / risks
- Owner sign-off is pending and must be obtained before any labelling, per WP-D1 acceptance.
- Full pytest could not demonstrate a green suite because it collected zero tests; this is recorded rather than represented as passing tests.

## For the integrator
- Deliverable: `data/guidelines.md`; substantive commit `ecfc3ba`. Claim and handoff are committed separately.
- Safe to review/merge on the WP branch. Do not start or approve labelling until the owner signs off the draft policy.
