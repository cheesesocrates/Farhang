# UC-07: Explore Graph Neighbourhood

| Field | Value |
|---|---|
| Scope | `GET /v1/graph/explain`, `farhang/graph/queries.py`, UI graph view (Cytoscape.js) |
| Level | User goal |
| Primary actor | Demo User / Reviewer |
| Priority | Should (static path view is Must as part of UC-05; interactive graph is Should) |
| Traces | FR-25; DESIGN §6.3, §10.2, §14.3 item 6 |
| Owning WPs | WP-G1 (queries), WP-P1 (endpoint), WP-P2 (view) |

## Preconditions

The pack is loaded. The surface or canonical exists, or the query is a free surface.

## Trigger

User clicks a canonical or surface in the Live path, or a candidate in Review.

## Success guarantee

The response lists, for the queried node:

- `canonical`: the cluster it belongs to (or `null`), with `lid`.
- `surfaces`: other surfaces of that cluster with `freq`, `source`, `weight`.
- `concepts`: concepts the canonical (or phrases containing it) `EXPRESSES`, with weights.
- `intents`: intents whose signatures include those concepts, marked `required`/`optional`.
- `translations`: `TRANSLATES` links to other packs if present.
- `phonetic_key`, and for an unknown surface, `candidates` (top 5 with scores).

## Main success scenario

1. UI calls `GET /v1/graph/explain?surface=pese&pack=ur-roman-en`.
2. Query layer resolves surface → canonical (`paise`), collects neighbours up to depth 3 (Surface → Canonical → Concept → Intent).
3. API returns the JSON (≤ 200 nodes; truncated with `truncated: true` if larger).
4. UI draws the layered graph: bottom = surfaces, then canonical, concepts, intents. Edge labels show weights and `source`.

## Extensions

- **2a. Surface unknown:** `canonical: null`, plus `candidates` from phonetic key + scorer. Status 200, not 404.
- **2b. Pack unknown:** 404 with installed list.
- **4a. Cytoscape fails to load (offline CDN):** fall back to a nested list rendering.

## Do / Don't

- **Do** keep the query read-only. **Do** cap result size.
- **Don't** expose `state/labels` contents. **Don't** run clustering inside this query.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-07.1 | `surface=pese` | canonical `paise`, ≥ 1 concept `MONEY` | `tests/graph/test_explain_query.py` |
| AT-07.2 | `surface=zzqx` | `canonical:null`, `candidates` list (may be empty), 200 | `tests/graph/test_explain_query.py` |
