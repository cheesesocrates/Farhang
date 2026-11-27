# UC-10: Tune a Pack

| Field | Value |
|---|---|
| Scope | `scripts/tune_pack.py` |
| Level | Subfunction (included by UC-09) |
| Primary actor | Pack Author |
| Priority | Should |
| Traces | FR-32; NFR-07; R-33; DESIGN §6.2, §7.3 |
| Owning WP | WP-E8 |

## Preconditions

The pack validates. `variant_dev.tsv` exists. For τ tuning, the intent dev split and a trained intent model exist.

## Trigger

`python scripts/tune_pack.py --pack <id> [--only phonetic,edges,embed,lid,tau] --seed 13`

## Success guarantee

1. `pack.yaml` is updated **in place** with the chosen values under `tuned:` (phonetic rule set id, `w1..w4`, `edge_threshold`, `split_threshold`, embedding dim, n-gram range, LID model, τ) plus `tuned_at`, `seed` and the objective scores.
2. `results/tuning/<pack>-<timestamp>.json` holds the full search log.
3. Re-running with the same seed and data gives identical values.

## Main success scenario

1. Load the pack and `variant_dev.tsv` (labelled same/different pairs). Split 80/20 (fixed seed) into tune/check.
2. For each preset phonetic rule set: compute key-match features, select by pair F1.
3. Grid/random search (≤ 200 trials) over `w1..w4` and `edge_threshold`, objective pair F1. Then `split_threshold` by cluster purity on the labelled sample.
4. Train FastText embeddings for 2–3 dims × n-gram ranges on the corpus, keeping the best pair F1.
5. If `lid_train/` exists: compare CRF vs encoder (if available) by macro-F1 on its dev split.
6. If the intent dev set exists: choose τ = the smallest threshold whose HANDLE precision ≥ `target_precision` (from `config/router.yaml`, default 0.95) on dev. Write it to `config/router.yaml` **only via a change request**. The script writes a proposal to `results/tuning/tau-proposal.json` (router config is not pack-owned).
7. Write the results to `pack.yaml` and print a summary table.

## Extensions

- **1a. Fewer than 100 pairs:** abort with a message (too small to tune). Defaults stay.
- **4a. Corpus missing:** skip embeddings, set `w3 = 0`, record `embedding: none`.
- **6a. No threshold reaches target precision:** propose τ = 1.01 (nothing auto-HANDLEs) and report it. Never lower the target silently.

## Do / Don't

- **Do** fix seeds, log everything, write values back.
- **Don't** tune on benchmark test items. **Don't** edit `config/router.yaml` directly.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-10.1 | fixture pack + 120 pairs, seed 13, twice | identical `tuned:` block | `tests/scripts/test_tune_determinism.py` |
| AT-10.2 | 50 pairs | non-zero exit, pack.yaml unchanged | `tests/scripts/test_tune_guards.py` |
