# UC-09: Author and Install a Language Pack

| Field | Value |
|---|---|
| Scope | `packs/<id>/`, `farhang/packs.py` (loader/validator), `scripts/build_graph.py` |
| Level | User goal |
| Primary actor | Pack Author |
| Priority | Must |
| Traces | FR-12, FR-30, FR-31; NFR-02, NFR-09; R-30–R-35, R-55; DESIGN §7; ADR-0008 |
| Owning WPs | WP-E6 (schema + loader), WP-G1 (build_graph), WP-K1/K2/K3 (pack contents) |

## Stakeholders and interests

- **Pack Author:** a clear checklist and fast validation errors.
- **Team:** zero code changes per language.

## Preconditions

The pack schema exists in `packs/_schema/`. Shared concepts are in `config/concepts.yaml`.

## Trigger

The author decides to add a language pair (e.g. `pa-roman-en`).

## Success guarantee

1. `packs/<id>/` contains all required files (DESIGN §7.2) and passes `python -m farhang.packs validate <id>`.
2. `python scripts/build_graph.py --pack <id>` produces `packs/<id>/build/graph.json` (git-ignored if > 5 MB) and a build report.
3. On restart, `GET /v1/packs` lists the new pack. `git diff --stat farhang/` is empty.

## Main success scenario

1. Author copies `packs/_template/` to `packs/<id>/`.
2. Fills in `pack.yaml`: `id`, `languages`, `scripts`, `version`, `phonetic.substitutions` (ordered), `lid.model`, `normalise.thresholds`, `slang_map`.
3. Writes `seed_lexicon.tsv` (`surface<TAB>canonical<TAB>lid`, a few hundred high-frequency words).
4. Writes `homographs.txt` (one surface per line, `#` comments with meanings).
5. Writes `phrases.tsv` (`canonical_phrase<TAB>concept_ids` comma-separated). **Only concept ids that exist in `config/concepts.yaml`.**
6. Writes `gazetteer.tsv` (`surface<TAB>entity_id<TAB>type`) and `numbers.yaml`.
7. Collects and prepares the unlabelled corpus for the new pack. Records source in `pack.yaml: corpus.sources`.
8. Provides `variant_dev.tsv` (≥ 100 pairs for a stretch pack, 300 for a primary pack) and optional `lid_train/`.
9. Runs validate. The validator checks the schema, file presence, TSV column counts, unknown concept ids, duplicate surfaces with conflicting canonicals, and homographs present in the seed with > 1 canonical.
10. Runs tuning (**includes UC-10**). Tuned values are written to `pack.yaml`.
11. Runs `build_graph.py`.
12. Restarts the service. The pack loads in < 2 s.

## Extensions

- **5a. A phrase needs a concept that does not exist:** the author files a change request for `config/concepts.yaml` (Integrator-owned). Phrases with unknown ids fail validation. **Never** define concepts in the pack (R-32).
- **7a. Corpus not ready:** the pack ships without embeddings; `pack.yaml` records `corpus: null`.
- **9a. Validation fails:** the validator prints `file:line: field: problem` for every error (not only the first) and exits non-zero.
- **10a. No GPU / limited time:** keep the preset rule set and default thresholds, and mark `tuned: false` in `pack.yaml`. Reported as such.
- **12a. Pack fails to load at startup:** the service refuses to start and names the pack (FR-30). The operator removes the folder or fixes it.

## Do / Don't

- **Do** follow `packs/CONTRACT.md` exactly. **Do** record every data source.
- **Don't** touch `farhang/`. **Don't** copy test messages into the seed lexicon or phrases.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-09.1 | `packs/_template` copied, unchanged | validate fails with the list of missing values | `tests/packs/test_validator.py` |
| AT-09.2 | phrase with unknown concept `FOO` | validation error names the file, line and `FOO` | `tests/packs/test_validator.py` |
| AT-09.3 | valid fixture pack `tests/fixtures/packs/xx-mini` | loads in < 2 s, `GET /v1/packs` lists it | `tests/packs/test_loader.py` |
