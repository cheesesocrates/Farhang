# UC-14: View Benchmark Results

| Field | Value |
|---|---|
| Scope | UI Benchmark tab, `GET /v1/benchmark` (serves `results/scores.json`) |
| Level | User goal |
| Primary actor | Demo User |
| Priority | Must |
| Traces | FR-37, FR-42; NFR-20; R-02, R-07, R-08; DESIGN §9.7, §11.1, §11.3 step 5 |
| Owning WPs | WP-P2 (UI), WP-P1 (endpoint), WP-V4 (figures data) |

## Preconditions

`results/scores.json` exists (committed) and was produced by the referee.

## Trigger

The user opens the Benchmark tab.

## Success guarantee

1. The §9.7 table: system rows × intent accuracy [95% CI], CRITICAL recall, LLM calls/1k, cost/1k, p50 latency.
2. Three charts: intent accuracy vs cost/1k; OTH precision vs recall per system; learning curve (accuracy vs training size).
3. Every displayed number is read from `scores.json` (and `results/figures/*.json` for chart series). No literals in UI code.
4. The Hinglish row is labelled "Hindi-English (zero intent labels)".
5. The footer shows the benchmark version, `items_sha256` (first 12 chars), the scores generation time, and links to the README Limitations.

## Main success scenario

1. UI calls `GET /v1/benchmark`.
2. The API returns `scores.json` and the figure series as-is.
3. UI renders the table and charts (Vega-Lite or light chart lib).

## Extensions

- **2a. `scores.json` missing:** the API returns 404 and the UI shows "No results yet: run the referee", not placeholder numbers.
- **3a. A metric is `null`:** show "n/a" with a tooltip giving the reason.

## Do / Don't

- **Do** show CIs. **Do** show negative results as they are.
- **Don't** hard-code, round favourably or hide a row.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-14.1 | grep `web/` for digits in table cells | no numeric literals in the results rendering code | `tests/web/test_no_literals.py` |
| AT-14.2 | missing scores file | 404 + empty-state UI | `tests/api/test_benchmark_endpoint.py` |
