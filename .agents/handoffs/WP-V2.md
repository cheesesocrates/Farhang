wp: WP-V2
status: review
updated_at: 2026-11-28T03:15:00+05:00
branch: wp/WP-V2-referee
head_commit: 787589ec7bce48c89a7ed923b09592d9662136dd

## Done
- `benchmark/referee.py`: CLI per UC-12 (`--benchmark`, `--pred` repeatable, `--metrics` repeatable, `--out`, optional `--items`/`--gold`/`--tokenizer-version`/`--privacy-version`), stdlib only.
- Verifies `items_sha256` and `gold_sha256` against `benchmark.json`, plus `n_items` and (when supplied) `tokenizer_version`/`privacy_version`; refuses with exit 2 and writes no scores on mismatch (AT-12.2).
- Strict prediction validation: exact tokens in order and text, allowed LID/intent/urgency/route sets, one line per item, duplicates; missing and extra items counted as invalid; invalid items count wrong for every metric (AT-12.3).
- Metrics per DESIGN §9.3: token LID accuracy, macro-F1 over UR/EN/OTH, per-label P/R/F1, OTH precision/recall, UR/EN-only accuracy with IGN gold tokens excluded (AT-12.1); intent accuracy/macro-F1/confusion matrix; CRITICAL recall and precision; route shares and HANDLE precision; efficiency (tokens/calls/cost per 1k, p50/p95 latency) from an optional telemetry JSONL.
- 95% CIs by message-level bootstrap, 1,000 resamples, seed 20261128, percentile method, shared resample indices across systems (AT-12.4). Exact McNemar via `math.comb` for every system pair.
- Deterministic byte-identical `scores.json`/`scores.md`/`critical_misses.md` (sorted keys, 4 dp floats, `\n` endings).
- Write set only: `benchmark/referee.py`, `tests/benchmark/referee/`, `tests/benchmark/test_stdlib_only.py`, claim/handoff.

## Tests
- command: python -m pytest tests/benchmark -q
- result: `30 passed in 2.14s`
- full suite: `353 passed in 12.92s` (after this branch's changes; no pre-existing failures observed)

## Contract
- changes requested: none
- deviations: none. Referee does not import `farhang`, so current tokenizer/privacy versions are supplied via optional CLI flags for the freeze check; the metadata digests are always verified.

## Rules check
- R-02/R-09: every reported number comes from the referee and digests are enforced.
- R-53/NFR-08: `tests/benchmark/test_stdlib_only.py` parses the referee with `ast` and asserts every import is in `sys.stdlib_module_names`.
- R-03/R-51: no files in `benchmark/v1/` created or touched; fixtures are built inside the test folder.
- R-50: commits use the configured identity and only the `Refs:` trailer.

## Notes for the integrator
- The previous uncommitted 878-line draft at `benchmark/referee.py` was finished; the only behavioural refinement was restricting intent macro-F1 to the benchmark's gold label set (out-of-set predictions map to `INVALID`).
- Test fixtures use a uniquely named `referee_support.py` rather than `conftest.py`; an extra `tests/benchmark/referee/conftest.py` collided with `tests/privacy`'s `from conftest import CANARIES` under pytest's prepend import mode.
- Hinglish (`benchmark/v1-hi/`) is scored by running the referee on that benchmark separately; no pooling happens by construction.
