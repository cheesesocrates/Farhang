# UC-15: View Insights

| Field | Value |
|---|---|
| Scope | `farhang/insights.py`, `GET /v1/insights`, UI Insights tab |
| Level | User goal |
| Primary actor | Reviewer / Demo User |
| Priority | Should (cut item 2; keep one chart on Live if cut) |
| Traces | FR-43; NFR-03; DESIGN §5.2 [9], §14.3 |
| Owning WPs | WP-M7, WP-P1, WP-P2 |

## Preconditions

`ResultRecord`s have been appended by UC-01 to `state/insights/<pack>.jsonl` (masked, no text by default: only ids, concepts, intent, urgency, route, region, hour, new-surface flags).

## Trigger

User opens Insights, optionally with `from`, `to`, `region`.

## Success guarantee

The response and view contain:

- Counts by hour of intents, concepts, urgency.
- Top rising intents (today vs trailing mean), e.g. "transfer_failed up 3× today".
- Top new spellings this week (surfaces added with `source: human`, or `unknown_variant` frequency).
- Share handled without LLM (`HANDLE / total`).

## Main success scenario

1. UI calls `GET /v1/insights?from=…&to=…&region=…`.
2. The insights module streams the JSONL, aggregates in memory (small volumes) and returns the series.
3. UI renders compact charts.

## Extensions

- **2a. No records in range:** empty series, UI empty state.
- **2b. Demo needs data:** `scripts/seed_insights.py` replays **training/dev** messages (never test) through the pipeline. Records are marked `source: replay` and the UI shows a "includes replayed demo traffic" banner.

## Do / Don't

- **Do** store aggregates-ready records without raw text.
- **Don't** present replayed traffic as real usage.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-15.1 | 10 fixture records | correct hourly counts | `tests/insights/test_aggregate.py` |
| AT-15.2 | records file content | contains no `text` field with raw message | `tests/insights/test_no_text.py` |
