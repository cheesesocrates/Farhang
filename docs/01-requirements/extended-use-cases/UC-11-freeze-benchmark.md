# UC-11: Freeze the Benchmark

| Field | Value |
|---|---|
| Scope | `benchmark/build_benchmark.py`, `benchmark/v1/` |
| Level | User goal |
| Primary actor | Evaluator |
| Priority | Must (never cut; precedes any model tuning, R-01) |
| Traces | FR-34, FR-44, FR-45; R-01, R-03, R-05, R-09; BR-14; DESIGN §0.1, §9.1, §8.4; ADR-0013 |
| Owning WP | WP-V1 |

## Stakeholders and interests

- **Jury / public:** numbers cannot be quietly improved by editing the test set.
- **Team:** one fixed target everyone measures against.

## Preconditions

1. Human-written messages exist in `data/human/ur/` with `writer_id`, gold intent and urgency (UC-16).
2. Token-level LID gold exists for the test messages (per `data/guidelines.md`).
3. `data/splits/` assigns writers to `train | dev | test` (WP-D7).
4. The tokenizer (WP-E1) and privacy (WP-E2) are merged. The benchmark uses them to fix the token lists.

## Trigger

`python benchmark/build_benchmark.py --version v1 --lang ur --split test`

## Success guarantee

1. `benchmark/v1/items.json`: `[{item_id, pack, masked_text, tokens:[str,...]}]`. Tokens come from the shared tokenizer on **masked** text.
2. `benchmark/v1/gold.json`: `[{item_id, lid:[UR|EN|OTH|IGN,...], intent, urgency, entities:[...], writer_id, source:"human"}]`.
3. `benchmark/v1/benchmark.json`: `{version, created_at, items_sha256, gold_sha256, tokenizer_version, privacy_version, n_items, n_writers, label_counts, kappa}`.
4. A git tag `benchmark-v1` is created by the **owner** (agents propose it in the handoff).
5. From this moment, `benchmark/v1/*` is read-only for everyone (R-09).

## Main success scenario

1. Load the test-split human messages. Assert every record has `source == "human"` (else abort).
2. Mask each message (UC-02) and tokenize it.
3. Align the token-level gold to the tokens. Any misalignment aborts with the item id.
4. Drop exact duplicates against train/dev. Flag near duplicates (Jaccard ≥ 0.9) into `benchmark/v1/near_duplicates.json`.
5. Compute Cohen's κ on the 20% double-annotated subset. Tokens without agreement → `IGN`.
6. Write the three files with canonical JSON (sorted keys, UTF-8, `\n` line endings, no trailing spaces) so the digests are stable.
7. Compute SHA-256 of `items.json` and `gold.json` and write `benchmark.json`.
8. Print the summary: items, writers, intent distribution, CRITICAL count, κ.

## Extensions

- **1a. Any synthetic record in the test split:** abort with its id (R-03).
- **1b. Fewer than 150 Urdish test items:** warn loudly. The owner decides whether to freeze. The count goes in Limitations.
- **2a. Tokenizer version changes after freeze:** the referee detects the `tokenizer_version` mismatch and refuses. A new version `v2` must be built with owner approval.
- **5a. No double annotation available:** κ = `null` and it is stated in the README.
- **\*a. Someone edits `items.json` after freezing:** the referee refuses (digest mismatch). Restore from git.

## Do / Don't

- **Do** freeze before any tuning. **Do** keep the Hinglish test as a separate benchmark `benchmark/v1-hi/` with its own digests.
- **Don't** look at test predictions while developing models. **Don't** regenerate v1 because a score is low.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-11.1 | fixture with one synthetic record | abort | `tests/benchmark/test_build_guards.py` |
| AT-11.2 | build twice | byte-identical files and digests | `tests/benchmark/test_build_determinism.py` |
| AT-11.3 | message with CNIC | `items.json` token list has `<CNIC_1>`, no digits | `tests/benchmark/test_build_masked.py` |
