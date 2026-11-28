wp: WP-E7
status: review
updated_at: 2026-11-28T13:10:00+05:00
branch: wp/WP-E7-entities
head_commit: da4b06c

## Done
- Replaced the `farhang/entities.py` stub with `resolve(tokens, pack, now)`, keeping the exact
  contract signature from `docs/02-architecture/data-contracts.md` §3.
- Gazetteer: longest-first multi-token exact match on normalised token forms **and** raw token
  text, so `hbl` / `HBL` / `habib bank` / `حبیب بینک` all resolve to `bank:hbl` with the fixture
  gazetteer. Wallets (`easypaisa`, `jazzcash`, `sadapay`), telcos, card brands and places resolve
  with their types. (FR-13, R-16)
- Fuzzy: padded character-bigram Dice over single tokens, length ≥ 4, one candidate per first
  letter. Threshold is `pack.thresholds["fuzzy_entity"]` with a documented 0.85 fallback when
  the key is absent. Exact hits stay `method="exact"`; only `< 1.0` scores become `fuzzy`.
  (FR-13, R-26)
- Amounts from `pack.numbers`: `5k`, `5K`, `5 hazar`, `5 hazaar`, `paanch sau`, `paanch hazaar`,
  `1.5 lakh`, `3 crore`, `500rs`, `rs 500`, `rs. 500`, `PKR 2,000`, `2,000,000`, `1,50,000`,
  `do hazar`, `rs paanch`. Values are exact floats, currency defaults to PKR (BR-07), and
  `k`/`lakh`/`lac`/`hazar`/`crore` follow the pack multipliers (BR-08, R-18).
- Relative dates from `pack.numbers.relative_days`: `aaj`, `aj`, `kal`, `parson`,
  `pichlay/pichle hafte`, resolved against `now` in Asia/Karachi (BR-09). ISO `YYYY-MM-DD`
  values. `kal` follows pack data; both shipped packs set `-1` (past), the complaint default;
  documented in the module docstring and tested.
- "N unit before/after" (`3 din pehle`, `2 hafte baad`, `2 weeks ago`) with day values for
  din/hafte/mahine/saal.
- Masked placeholders `<CARD_1>` and the privacy form `‹PHONE_1›` are never parsed as numbers
  (UC-02, BR-10).
- `EntityMatch.span`/`surface` are consistent: surface is the reconstructed-text slice at the
  span, and the stage prefers `NormToken.start/end` if those fields ever appear (change request).
- All 144 tests in `tests/entities/`; ≥ 30 cases with exact values as required.

## Tests
- command: `python -m pytest tests/entities -q`
- result: `144 passed in 0.55s`
- full suite: `246 passed in 3.80s` (baseline before this WP: 102 passed; no pre-existing failures)
- acceptance ids covered: AT-01.1 (entities + amount 5000 PKR + `wallet:easypaisa`, via both the
  fixture `xx-mini` pipeline and the `resolve` unit path) with explicit test names
  `test_AT_01_1_*`. `hbl`/`HBL`/`habib bank`/`حبیب بینک` → `bank:hbl` is
  `test_AT_01_1_hbl_aliases_resolve_to_bank_hbl`.
- performance: claimed < 1 ms; measured 0.354 ms/call over 1,000 runs on a 15-token message;
  the suite asserts < 1.0 ms in `test_typical_message_is_under_one_millisecond`.

## Contract
- changes requested:
  - `.agents/requests/20261128-1200-WP-E7-normtoken-offsets.md` — `NormToken` has no character
    offsets but `EntityMatch.span` must be original offsets. Blocking: no (reconstruction equals
    original offsets for single-spaced messages; stage auto-upgrades if `start`/`end` appear).
  - `.agents/requests/20261128-1205-WP-E7-date-units-to-pack.md` — the date-unit table is in code,
    which R-30 would prefer in `numbers.yaml`. Blocking: no.
- deviations: none on the contract types. The date-unit / past-future-marker tables are
  module-level vocabulary (R-30) — flagged in the second request rather than silently left.

## Rules check
- R-13 pure function: no globals mutated, no I/O, deterministic (tested).
- R-16 longest-first: multi-token alias matching and relative-date phrases (tested).
- R-18 return values, not only spans (tested).
- R-20/R-21: placeholders are treated as opaque; no raw PII is read or logged.
- R-26 thresholds from pack (tested by changing the pack threshold).
- R-30 no pack branch in `entities.py` (tested by scanning the source for pack ids).
- R-50 commits: owner identity only, no attribution trailers.
- R-51 only `farhang/entities.py`, `tests/entities/`, `.agents/claims/WP-E7.md`,
  `.agents/handoffs/WP-E7.md`, `.agents/requests/*` touched.
- R-57 every public behaviour has a test; `resolve` is the only public symbol.

## Open items / risks
- Span reconstruction assumes a single space between tokens and punctuation attached to words.
  Repeated spaces or spaces before punctuation would shift spans; the change request removes this
  by carrying real offsets on `NormToken`. Until then, fixtures and the golden message are
  single-spaced, so spans match exactly.
- `kal` resolution is data-driven; if a pack sets `+1`, "kal" means tomorrow. The default pack
  value (-1) is the documented choice for complaints.
- Fuzzy matching only handles single-token aliases. Multi-token near misses ("habib bnka") are not
  fuzzy-matched; exact multi-token aliases cover the common cases.

## For the integrator
- `resolve` signature is unchanged; `pipeline.py` needs no edit.
- Optional acceptance of the `NormToken.start/end` request makes spans exact for any spacing with
  a two-line change to `normalise()`; entities.py already handles it.
- No new dependencies: `zoneinfo` is used, with a `+05:00` fallback when `tzdata` is missing
  (this Windows venv has no `tzdata`; the fallback is correct for Pakistan, which has no DST).
