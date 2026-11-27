# UC-06: Review and Correct (Learning Loop)

| Field | Value |
|---|---|
| Scope | `farhang/learning.py`, `farhang/graph/store.py`, `POST /v1/feedback`, `GET /v1/review`, UI Review tab |
| Level | User goal |
| Primary actor | Reviewer |
| Priority | Must (demo step 3) |
| Traces | FR-26, FR-27, FR-28, FR-29; NFR-22; BR-11, BR-12; R-17, R-35; DESIGN §5.2 [8], §11.3 step 3; ADR-0017 |
| Owning WPs | WP-M6 (learning), WP-G1 (graph overlay), WP-P1 (endpoints), WP-P2 (Review UI) |

## Stakeholders and interests

- **Reviewer:** fast, one-click corrections.
- **Bank:** the system improves daily without ML retraining cycles.
- **Jury:** sees "fail → correct once → succeed" live.

## Preconditions

1. At least one item is in the review queue (from FR-27: confidence < τ or any `unknown_variant` token).
2. The pack overlay file `state/overlays/<pack>.jsonl` is writable.

## Trigger

The Reviewer opens the Review tab, or clicks "Send to review" on a token in the Live tab.

## Minimal guarantee

A failed correction leaves the graph and overlay exactly as before (append is atomic per line; the in-memory graph is updated only after the append succeeds).

## Success guarantee

1. Overlay gains one JSON line per new edge: `{"ts", "pack", "edge":"VARIANT_OF"|"EXPRESSES", "from", "to", "source":"human", "reviewer":"<id>", "message_id"}`.
2. The in-memory graph for that pack includes the edge immediately.
3. If an intent was corrected, `state/labels/<pack>.jsonl` gains `{"message_id", "masked_normalised_text", "intent", "source":"human"}`.
4. The queue item status = `resolved`.
5. Re-sending the same (or a near-identical) message now normalises/classifies using the new edge, with no restart and no retraining.

## Main success scenario

1. UI calls `GET /v1/review?pack=<id>&status=open`. The API returns the queue: items with masked text, flagged tokens, top-3 intents.
2. Reviewer selects an item.
3. For an `unknown_variant` token (e.g. "pesy"), the UI shows candidate canonicals (from phonetic key + scorer, top 5) and the graph neighbourhood (**includes UC-07**).
4. Reviewer picks canonical "paise" (or types a new canonical).
5. Optionally the reviewer picks the correct intent from the 15.
6. UI sends `POST /v1/feedback {message_id, correct_intent?, corrections:[{surface:"pesy", canonical:"paise"}], reviewer}`.
7. API validates: the message id exists in the queue, the canonical exists in the pack (or `create_canonical: true`), the intent is valid.
8. Learning module checks homograph rules (step 8a), then appends overlay lines (file lock).
9. Graph store applies the edges in memory with precedence `human` > `seed` > `cluster` (BR-11).
10. API returns `{applied:[...], item_status:"resolved"}`.
11. Reviewer (or demo presenter) re-sends the original message in Live. "pesy" now resolves by `lookup` to `UR:paise`, and the intent is correct.

## Extensions

- **3a. No candidates:** the UI offers a free-text canonical input.
- **4a. Reviewer marks the token "not Urdu" (actually EN or OTH):** writes a `LID_OVERRIDE` overlay line `{surface, lid}`, consulted by the LID rule layer as an exact-match override for that pack.
- **7a. Unknown message id (expired; queue is in memory, capped at 1,000 items):** 404 `{"error":"unknown_message"}`.
- **7b. Invalid intent id:** 422.
- **8a. Surface is on the homograph list:** allowed only with `confirm_homograph: true` in the request. The UI shows a warning dialog inside the page (not a browser alert) (BR-12).
- **8b. Overlay write fails (disk):** 503 `{"error":"overlay_unavailable"}`. The in-memory graph is unchanged.
- **\*a. Two reviewers correct the same surface differently:** both lines are appended. The latest `ts` wins at load time. The conflict is listed by `GET /v1/review/conflicts` (Could).

## Special requirements

- Correction-to-effect latency < 1 s.
- The overlay is replayed at startup after the built graph is loaded (ADR-0017).
- Retraining the classifier from `state/labels` is a batch script (`scripts/train_intent.py --include-labels`), never on the request path.

## Do / Don't

- **Do** append-only, file-locked writes. **Do** store only masked normalised text in labels.
- **Don't** edit `seed_lexicon.tsv` or `phrases.tsv` from the API (R-35). **Don't** retrain inside a request.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-06.1 | "pesy nahi mile" → `unknown_variant` on "pesy" | item in queue | `tests/learning/test_queue.py` |
| AT-06.2 | feedback pesy→paise | overlay +1 line; re-understand gives `lookup`, `UR:paise` | `tests/learning/test_loop_end_to_end.py` |
| AT-06.3 | restart after feedback | edge still present | `tests/learning/test_overlay_replay.py` |
| AT-06.4 | 20 concurrent feedback calls | 20 valid JSON lines, no interleaving | `tests/learning/test_concurrent_feedback.py` |
| AT-06.5 | homograph "main" without confirm | 409 `homograph_requires_confirmation` | `tests/learning/test_homograph_guard.py` |
