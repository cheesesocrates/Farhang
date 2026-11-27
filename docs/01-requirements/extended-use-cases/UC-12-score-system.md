# UC-12: Score a System with the Referee

| Field | Value |
|---|---|
| Scope | `benchmark/referee.py` (stdlib only) |
| Level | User goal |
| Primary actor | Evaluator |
| Priority | Must (never cut) |
| Traces | FR-34–FR-37; NFR-06, NFR-08; BR-13, BR-14, BR-15; R-02, R-09, R-53; DESIGN §9.2, §9.3 |
| Owning WP | WP-V2 |

## Preconditions

A frozen benchmark exists. A prediction file exists for each system.

**Prediction file format** (`results/predictions/<system>.jsonl`, one line per item):

```json
{"item_id":"u0001","tokens":["mere","acc"],"lid":["UR","EN"],"intent":"transfer_failed",
 "intent_scores":{"transfer_failed":0.94},"urgency":"HIGH","route":"HANDLE",
 "valid":true,"system":"farhang@<git-sha>","prompt_sha256":null}
```

## Trigger

`python benchmark/referee.py --benchmark benchmark/v1 --pred results/predictions/farhang.jsonl --pred results/predictions/llm-<model>.jsonl --out results/`

## Success guarantee

1. `results/scores.json`: per system, every §9.3 metric with `{value, ci_low, ci_high}`, plus pairwise McNemar `{b, c, p}`.
2. `results/scores.md`: the §9.7 table plus per-label F1 and the confusion matrix.
3. `results/critical_misses.md`: every gold-CRITICAL item a system missed.
4. Exit code 0.

## Main success scenario

1. Load `benchmark.json`. Recompute SHA-256 of items and gold. Compare.
2. Load each prediction file and validate every line: `item_id` exists, `tokens` equals the benchmark token list exactly (length, order, strings), labels in the allowed sets, one line per item, no extras.
3. Mark items with `valid:false` or structural errors as **wrong for every metric** (BR-15). Count them in `invalid_items`.
4. Token LID metrics, excluding `IGN` gold tokens (BR-14): accuracy, macro-F1 over UR/EN/OTH, per-label P/R/F1, OTH precision and recall, UR/EN-only accuracy.
5. Intent: accuracy, macro-F1, confusion matrix. Urgency: CRITICAL recall and precision. Routing: shares and HANDLE precision (HANDLE decisions where the predicted intent = gold).
6. Bootstrap 95% CIs: 1,000 resamples over **messages** (seed 20261128), percentile method.
7. Exact McNemar (binomial on discordant pairs) for intent correctness between each pair of systems.
8. Write the outputs. Print the markdown table.

## Extensions

- **1a. Digest mismatch:** exit 2, message `benchmark modified: items_sha256 expected X got Y`. No scores written.
- **2a. Missing item lines:** missing items count as invalid (wrong). Reported.
- **2b. Token list mismatch on an item:** that item is invalid (wrong), the mismatch is logged with item id, and scoring continues.
- **2c. Whole file unparseable:** exit 3.
- **4a. System has no LID output (e.g. intent-only baseline):** LID metrics `null` for that system, clearly marked.
- **\*a. Hinglish benchmark passed alongside Urdish:** scored and reported in separate sections. Never pooled (BR-13).

## Special requirements

- Imports from the standard library only (NFR-08). Runs on Python 3.11 without installing anything.
- Deterministic output: sorted keys, fixed float formatting (4 dp).

## Do / Don't

- **Do** unit-test with scripted predictions: perfect, all-wrong, invalid shapes, missing items.
- **Don't** import numpy/scipy. **Don't** let a system "skip" items.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-12.1 | perfect predictions | all metrics 1.0 | `tests/benchmark/test_referee_perfect.py` |
| AT-12.2 | tampered items.json | exit 2 | `tests/benchmark/test_referee_digest.py` |
| AT-12.3 | one token-mismatch item | counted wrong, others scored | `tests/benchmark/test_referee_invalid.py` |
| AT-12.4 | hand-computed tiny example (6 items) | macro-F1, McNemar p match hand values | `tests/benchmark/test_referee_math.py` |
| AT-12.5 | AST scan | only stdlib imports | `tests/benchmark/test_stdlib_only.py` |
