wp: WP-V1
status: review
updated_at: 2026-11-28T13:08:23+05:00
branch: wp/WP-V1-benchmark
head_commit: e49cef4

## Done
- `benchmark/build_benchmark.py` builds one version from `data/splits/<lang>/test.jsonl`
  read through `data/loaders.py` with `purpose="eval"`; `test` is the only split accepted.
- AT-11.1 (guard): every record must have `source == "human"`; synthetic, noise,
  generated, paraphrased, empty and missing sources abort with the item id and write
  nothing. Missing `msg_id`/`writer_id`/`text`/`intent`, an invalid urgency, a duplicate
  `msg_id` and an empty split also abort. Every `gold.json` row is `"source": "human"`.
- AT-11.2 (determinism): two builds produce byte-identical `items.json`, `gold.json`,
  `benchmark.json`, `near_duplicates.json`; `SOURCE_DATE_EPOCH` pins `created_at`;
  otherwise `created_at` is the max `collected_at` of the frozen items, never the wall
  clock. Canonical JSON: sorted keys, UTF-8, `\n`, no trailing spaces. Digests in
  `benchmark.json` equal the SHA-256 of the written files.
- AT-11.3 (masked): messages are masked with `farhang.privacy` and tokenized with
  `farhang.tokenizer` on the masked text. CNIC becomes `<CNIC_1>` with no digits; every
  canary (CNIC/PHONE/CARD/EMAIL/IBAN) is masked and absent from `items.json`; tokens
  equal the shipped tokenizer output exactly; a placeholder stays one token; Arabic
  script survives unchanged.
- LID gold: taken from a record-side `"lid"` list, else
  `data/human/<lang>/lid_gold.jsonl` (`{msg_id, tokens, lid, annotator_id}`, UC-16),
  aligned against the tokenizer tokens. Two annotations are adjudicated per token;
  disagreement becomes `IGN`; Cohen's κ is reported over the frozen items only. No LID
  gold at all → every token `IGN`, i.e. the LID task is absent for that item, and the
  referee excludes it (BR-14) while intent/urgency are still scored.
- Duplicates: exact duplicates against train/dev and within test are dropped and listed
  in `near_duplicates.json:exact_duplicates`; Jaccard ≥ 0.9 matches against train/dev are
  flagged in `near_duplicates.json:near_duplicates` and kept (R-05).
- Freeze: refuses an existing non-empty version directory with `FrozenVersionError`
  (CLI exit 2) unless `--force-new-version` is passed. `--version v1 --lang hi` goes to
  `v1-hi`; a `-hi` name is refused for Urdu so the two can never be pooled (BR-13).
- Referee seam: `tests/benchmark/build/test_build_referee_roundtrip.py` builds a fixture benchmark,
  writes a perfect prediction file and scores it through `benchmark/referee.py` to
  intent accuracy 1.0, macro-F1 1.0, LID accuracy/macro-F1 1.0, CRITICAL recall and
  precision 1.0, zero invalid items; also checks that a stale tokenizer version and a
  tampered `items.json` are refused with exit 2.
- `benchmark.json` carries exactly the documented keys: version, created_at,
  items_sha256, gold_sha256, tokenizer_version, privacy_version, n_items, n_writers,
  label_counts, kappa (benchmark/CONTRACT.md). CLI warns when the Urdish count is < 150.
- Nothing was written to `benchmark/v1/` or `benchmark/v1-hi/` in this pass. No
  `print()` in `benchmark/build_benchmark.py`; output goes through stdout/stderr in
  `main()` only, as the CLI entry point.

## Tests
- command: `python -m pytest tests/benchmark/build -q`
- result: `64 passed in 2.07s` (resumed verification; earlier pass `64 passed in 1.15s`)
- full suite: `python -m pytest -q` -> `432 passed in 29.13s`
- **Collection caveat (needs the integrator):** pytest's default `norecursedirs`
  contains `build`, so `tests/benchmark/build/` is not collected by the full run — the
  full count is 432 whether or not this folder exists. Confirmed again on resume:
  `pytest --collect-only -q` reports 432 while `pytest --collect-only -q tests/benchmark/build`
  reports 64. The area command does run all 64. Fix is requested in
  `.agents/requests/20261128-1330-WP-V1-pytest-build-dir.md` (WP-00 owns
  `pyproject.toml`). Verify the fix with:
  `python -m pytest --collect-only -q | grep test_build_guards`.
- `mypy --strict benchmark/build_benchmark.py`: 0 errors in the builder; the same 5
  pre-existing errors remain in `data/loaders.py`, `farhang/tokenizer.py` and
  `farhang/privacy.py` (not owned by this WP, R-51).
- Manual CLI check in scratch space (not committed): build → summary with digests;
  second run → exit 2 with `--force-new-version` hint; referee CLI scored the built
  folder with zero invalid items.
- `mypy --strict benchmark/build_benchmark.py` reports 0 errors in my file. It reports
  5 pre-existing errors in files I do not own (`data/loaders.py:19,24,43` missing
  `dict` type args; `farhang/tokenizer.py:45` `str|None` into `TokenKind`;
  `farhang/privacy.py:68` `str` into `PiiType`). Not fixed here (R-51).

## Contract
- changes requested:
  - `.agents/requests/20261128-1330-WP-V1-pytest-build-dir.md` →
    `pyproject.toml` (WP-00): make the full suite collect `tests/benchmark/build/`.
  - `.agents/requests/20261128-1335-WP-V1-lid-gold-loader.md` →
    `data/loaders.py` (WP-D7): add `load_lid_gold(lang)` so the builder stops resolving
    that one path itself. Non-blocking; the builder works today.
- deviations: none from `data-contracts.md` (this WP adds no contract types).
  `farhang/types.py` was not touched.
- output format follows `benchmark/CONTRACT.md` exactly and is accepted by
  `benchmark/referee.py` (test above). `near_duplicates.json` holds
  `{exact_duplicates: [{item_id, matched_with}], near_duplicates: [{item_id,
  matched_split, matched_item_id, char_3gram_jaccard, word_jaccard}]}`; the contract
  names the file but not its internal shape, so this is stated here for WP-V2/WP-V4.

## Rules check
- R-03: test set is human-only; the builder aborts on any other source, and no synthetic
  or committed JSONL fixture exists under `tests/benchmark/build/`.
- R-05: splits are read, not re-made; exact duplicates dropped, near duplicates ≥ 0.9
  flagged.
- R-09: digests written and verified by the referee; the CLI refuses to overwrite a
  frozen version; nothing written to `benchmark/v1/`.
- R-10: tokens come only from `farhang.tokenizer.tokenize` on masked text.
- R-20/R-21: only masked text is serialised; no vault value or raw PII is written or
  logged, and error messages carry the item id but never the text.
- R-50/R-51: commits use the configured identity, only `Refs:` trailers, explicit paths.
- R-53: `build_benchmark.py` may import `farhang` (benchmark/CONTRACT.md); it imports no
  third-party package. Stdlib + `data`/`farhang` only.

## Open items / risks
- **The freeze itself is not done.** Per this pass's instructions there is no human test
  data yet, so `benchmark/v1/` and `benchmark/v1-hi/` are empty and untagged. The owner
  must approve the freeze on real human data (`--version v1 --lang ur --split test`,
  then `--lang hi` for `v1-hi`) and create the `benchmark-v1` git tag (UC-11 success
  guarantee 4; agents propose, the owner tags).
- The `tests/benchmark/build/` collection issue above is the one thing that keeps the
  Definition of Done's full-suite command from exercising these tests. Area command is
  green.
- `keep_first_letter`/phrasing of κ: κ uses `annotator_id`-sorted annotation rows and
  compares the first two annotations; with three or more annotators only the first two
  are used. If WP-D2 later needs multi-annotator Fleiss' κ, that is a change request,
  not a silent change.
- The 150-item warning threshold is from UC-11 extension 1b and is a warning, not a
  block; it is not a tunable and does not need owner config.

## For the integrator
- Merge order: this branch is self-contained (`build_benchmark.py` + tests + two
  requests). It depends on `farhang.ingest`, `farhang.privacy`, `farhang.tokenizer`,
  `data.loaders` — all already merged.
- Apply the `pyproject.toml` request so the full suite counts these 64 tests.
- Generated files: none committed. No `benchmark/v1/*`, no `results/*`.
- Follow-ups: WP-D7 adds `load_lid_gold()`; the owner approves the freeze and tags
  `benchmark-v1`; WP-V4 then reads the frozen folder and `referee.py` reproduces scores.
