wp: WP-M1
status: review
updated_at: 2026-11-28T02:12:04+05:00
branch: wp/WP-M1-config
head_commit: e5570bf2f5121fe3824ec5427a78d8f19868faa1

## Done
- Added all 32 domain-model §4 concepts with non-empty English and Roman Urdu glosses; no additional concepts were needed by the §5 signatures.
- Added BR-02 fraud concepts and all three fraud pairs, plus the contract's standalone high-urgency concepts.
- Added all 15 DESIGN §8.1 banking intents with default urgencies, discriminative required alternatives and optional concepts, action templates, and `combine.alpha: 0.6`.
- Left `out_of_scope`, `fraud_report`, and `unauthorized_transaction` templates empty; `talk_to_human` has a normal hand-off template per BR-05.
- Added router defaults: `tau: 0.80`, `target_precision: 0.95`, `max_payload_chars: 1500`, and prompt id `farhang-banking-v1`.
- Added nine PyYAML/stdlib contract tests covering parsing, exact keys, all intent ids, concept references, empty templates, urgencies, glosses, unique signatures, and defaults.

## Tests
- command: `"D:/5th Sem/Projects/Farhang/.venv/Scripts/python.exe" -m pytest tests/config -q`
- result:
  ```text
  .........                                                                [100%]
  9 passed in 0.24s
  ```
- full suite command: `"D:/5th Sem/Projects/Farhang/.venv/Scripts/python.exe" -m pytest -q`
- full suite result:
  ```text
  .........                                                                [100%]
  9 passed in 0.14s
  ```

## Contract
- changes requested: none
- deviations: none

## Rules check
- R-IDs consciously considered: R-23, R-24, R-25, R-26, R-32, R-50, R-51, R-52, R-57
- Concepts and intents remain shared and language-independent; thresholds and templates are configuration; no dependencies or network calls were added.

## Open items / risks
- `config/schemas/` was not present in this worktree because WP-00 is developing it in parallel. Structural and semantic tests pass, but JSON Schema validation and `load_config` integration still need to run after WP-00 is merged.

## For the integrator
- Re-run schema validation and the full suite after merging WP-00.
- After release, `config/concepts.yaml` becomes Integrator-owned as specified by the config contract.
- No generated files or additional concept ids require follow-up.
