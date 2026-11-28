wp: WP-M6
status: review
updated_at: 2026-11-28T12:22:00+05:00
branch: wp/WP-M6-learning
head_commit: bbb2739

## Done
- `ReviewQueue` (in-memory, capped 1000, thread-safe, FIFO eviction): `offer`, `list`,
  `get`, `set_status`, `dismiss`. Queue items carry masked text, normalised text,
  `unknown_variant` flagged tokens, top-3 intents, status, `created_at` (PKT).
- `apply_feedback()`: validates the queued item, pack and intent; rejects unknown
  canonicals unless `create_canonical`; appends one human `OverlayEdge` JSON line per
  new edge to `overlay_path(cfg, pack)`; applies every edge to the live in-memory
  `GraphStore` immediately; appends corrected intents to
  `state/labels/<pack>.jsonl` with masked normalised text only; marks the item
  `resolved`.
- File locking without new dependencies: `msvcrt.locking` on Windows, `fcntl.flock`
  elsewhere, plus a per-path `threading.Lock` and `os.fsync`. Payload is written in one
  unbuffered append so concurrent writers never interleave.
- Homograph guard: a `VARIANT_OF` correction for a surface in `pack.homographs` raises
  `HomographError` unless `confirm_homograph=True`; `LID_OVERRIDE` corrections are
  allowed. Seed files are never mutated (R-35).
- Overlay format matches WP-G1's replay (`OverlayEdge` field `frm`, not `from`), verified
  by reloading with `load_store(graph_json, overlay)`.
- v1.1 `set_status`/`dismiss` retained and working for `api/main.py`.

## Tests
- command: `python -m pytest tests/learning -q`
- result: `18 passed in 0.22s`
- full suite: `1 failed, 171 passed in 6.96s`
  - sole failure: `tests/api/test_contract.py::test_review_feedback_and_dismiss`
    (owner WP-P1). It asserts the old stub's `503 overlay_unavailable`; with the real
    `apply_feedback` an empty feedback request now resolves the item and returns 200.
    Not edited here (R-51). Change request:
    `.agents/requests/20261128-1215-WP-M6-api-feedback-test.md`.
- learning test ids: `test_AT_06_1_...` (queue), `test_AT_06_2_...` (feedback + next
  lookup), `test_AT_06_3_...` (overlay replay after restart), `test_AT_06_4_...` (20
  concurrent appends, valid JSON lines), `test_AT_06_5_...` (homograph guard).

## Contract
- changes requested: `.agents/requests/20261128-1215-WP-M6-api-feedback-test.md`
  (WP-P1 test only; no production contract change)
- deviations: none

## Rules check
- R-13: file writes are the sanctioned learning-loop exception; no network.
- R-17: only human feedback attaches surfaces; inference is never persisted.
- R-20/R-21: no raw PII written; labels store masked normalised text only; logs contain
  only `message_id`/`pack` (allowed fields).
- R-35: seed lexicon/phrases untouched; corrections go to the overlay.
- R-50/R-51: only `farhang/learning.py`, `tests/learning/**`, claim, handoff and a
  request file touched; no attribution trailers.
- R-57: public behaviour (`ReviewQueue`, `apply_feedback`) has tests.

## Open items / risks
- The WP-P1 API test above must be updated (change request filed) for the full suite to
  go green. It is the only red test on this branch.
- `tests/learning/_support.py` deliberately holds the fixtures instead of a
  `tests/learning/conftest.py`: a per-directory conftest shadows `tests/conftest.py` and
  breaks `tests/privacy/*` (`from conftest import CANARIES`).
- Unknown canonical currently raises `PackError` and unknown message/intent raise
  `ValueError`; `api/main.py` only maps `HomographError`/`OSError`/`NotImplementedError`,
  so those would surface as 500 if reached through the API. The API's own pre-checks
  (message in queue, intent in config) cover them today; a future WP-P1 pass may map
  `PackError`/`ValueError` to 422.

## For the integrator
- Merge after WP-G1 (present) and WP-P1 test update. No dependency or contract changes.
- The lock shim was exercised on Windows (msvcrt) by the concurrent test; the POSIX
  branch uses `fcntl.flock` and is untested on this machine.
