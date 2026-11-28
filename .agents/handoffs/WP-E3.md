wp: WP-E3  
status: review
updated_at: 2026-11-28  
branch: wp/WP-E3-lid-rules  
head_commit: bfab356 — changes are uncommitted

## Done

- Covered every `TokenKind`: convention kinds return `OTH`, Arabic script returns `UR`, and ordinary words return `None` unless overridden.
- Added case-insensitive, full-token laughter matching using `Pack.laughter_patterns`. When empty, the default patterns are `(ha){2,}h?`, `(he){2,}`, `lol+`, `lmao+`, and `xd+`.
- Added exact-surface graph override lookup. Deterministic convention rules take precedence, preserving the placeholder invariant.
- Changed [rules.py](</D:/5th Sem/Projects/farhang-wt/WP-E3/farhang/lid/rules.py>) and added [test_rules.py](</D:/5th Sem/Projects/farhang-wt/WP-E3/tests/lid/rules/test_rules.py>).

## Tests

- Test names written: `test_convention_kinds`, `test_arabic_script`, `test_default_laughter`, `test_configured_laughter_is_full_match_and_replaces_default`, `test_ordinary_words_are_left_to_model`, `test_graph_override_for_word`, and `test_convention_rules_take_precedence_over_overrides`.
- Area suite: **not run**, as instructed.
- Full suite: **not run**, as instructed. No test summary lines are available.

## Contract

- Changes requested: none.
- Deviations: none identified; the existing `rule_tag` signature is retained.

## Rules check

- Considered R-12, R-13, R-30, R-51 and R-57.

## Open items / risks

- Test results and runtime behavior remain unverified.
- Changes have not been staged or committed, as instructed.

## For the integrator

Run the area and full suites, review the exact-surface override behavior, and commit the two changed files. The claim and handoff under `.agents/` were not modified because the sandbox makes that directory read-only.
## Integrator verification
- Renamed tests/lid/rules/test_rules.py -> test_lid_rules.py (basename clash with tests/intent/rules/test_rules.py).
- Override test adjusted: WP-G1 store lookup is case-insensitive.
- Full suite: 179 passed.
- Kind-based rules (url, hashtag, mention, emoji, arabic_script) only fire once the WP-E1 tokenizer emits those kinds.
