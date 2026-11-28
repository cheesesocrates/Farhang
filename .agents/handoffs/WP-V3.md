wp: WP-V3
status: review
updated_at: 2026-11-28T14:20:00+05:00
branch: wp/WP-V3-baseline
head_commit: 6f49217

## Done

- **benchmark/prompt.py** — one `build_messages(item)` for every model (system policy
  summarising `data/guidelines.md` §2/§4/§5 + user message of masked text and a numbered
  token list). `prompt_sha256(item)` hashes the exact messages + prompt version.
  `max_tokens(n) = 64 + 12n`; `response_schema(n)` is a strict schema with a fixed-length
  `lid` array (`enum UR/EN/OTH`), a fixed-length `tokens` echo, `intent` enum (15 ids) and
  `urgency` enum. `parse_reply` validates shape, token echo, label count and enums and
  returns a short, text-free error for the correction turn. `correction_message(error, n)`
  is the single fixed wording.
- **benchmark/run_llm.py** — stdlib-only (urllib) OpenAI-compatible client. Request body:
  temperature 0, top_p 1, seed 20261128, `max_tokens` from the formula, `response_format`
  json_schema strict, `reasoning_effort:"none"`, optional pinned provider. The only
  per-model difference is the `model` field. One correction turn on an invalid reply, then
  `valid:false` (BR-15). **One telemetry row per request** with
  `{item_id, model, provider, prompt_tokens, completion_tokens, latency_ms, cost_usd,
  retries, valid, transport_failures[, error:"transport"]}`. One referee-format prediction
  line per finished item with `prompt_sha256`; item-level checkpointing makes runs resumable
  without re-billing completed ids (AT-13.3). Cost is the sum of telemetry rows on resume;
  the cap is checked before every request and stops with **exit 4** ("cap reached"),
  keeping the partial files. 429/5xx, network and malformed-body failures back off
  exponentially, max 5 attempts, then the item is `valid:false, error:"transport"` and
  recorded under `probe.json: run_transport_failures` (UC-13 4a). The key is read from
  `LLM_API_KEY` (or `LLM_API_KEY_ENV`) and sent only as a bearer header; it is never logged
  or written. `main()` refuses to run without `--i-have-owner-approval` **and** a positive
  `--cap-usd`.
- **benchmark/probe.py** — sends one fixed label-only item per model with the same schema,
  temperature 0 and reasoning off. Records `{structured_output, reasoning_off, price_in,
  price_out, served_provider, excluded, reason, output_tokens_per_word,
  transport_failures, prompt_tokens, completion_tokens, cost_usd}` per model and writes
  `usable_models`, `transport_failures`, cumulative `cost_usd`, `cap_usd` and `cap_reached`
  to `results/probe.json` (FR-39, R-44). Reasoning-off is judged by completion tokens per
  word against a documented ceiling. **The probe also spends money**, so `run_probe`
  requires `cap_usd` and stops between models once cumulative cost reaches it, and `main()`
  refuses without `--i-have-owner-approval` and a positive `--cap-usd` (exit 2); a run that
  hit the cap exits 4 (AGENTS §8, R-43, UC-13 extension "*a").
- **Tests (tests/benchmark/runner/)** — local `http.server` mock in a thread; scripted
  replies; request-body capture. Every UC-13 acceptance id has a test whose name contains it.

## Tests

- command: `python -m pytest tests/benchmark/runner -q`
- result: `62 passed in 17.46s`
- full suite: `python -m pytest -q` -> `458 passed in 22.77s` (no pre-existing failures).

Acceptance id coverage:
- AT-13.1 `test_runner_mock.py::test_AT_13_1_valid_replies_write_predictions_and_telemetry`
- AT-13.2 `test_runner_correction.py::test_AT_13_2_invalid_twice_marks_item_invalid_with_one_correction`
- AT-13.3 `test_runner_cap.py::test_AT_13_3_cap_stops_run_with_exit_4`, `..._resume_skips_completed_items`
- AT-13.4 `test_prompt_hash.py::test_AT_13_4_identical_prompt_hash_across_models`
- AT-13.5 `test_baseline_masked.py::test_AT_13_5_request_body_has_no_canary_digits`

Test-path note: UC-13 names `tests/benchmark/test_runner_*.py`; `tests/CONTRACT.md` assigns
`tests/benchmark/runner/` to this WP, so all runner/probe/prompt tests live there (the
named-elsewhere rule allows the handoff to explain the path). WP-V2 owns `tests/benchmark/`
top level for the referee.

## Contract

- changes requested: none.
- deviations: none.
- The baseline module imports only the stdlib and `benchmark.prompt`; it does not import
  `farhang` (benchmark/CONTRACT.md). Masked input parity is proved by masking with the real
  `farhang.privacy` inside the test, not at runtime.
- The prompt's intent snapshot is pinned to `config/intents/banking.yaml` by
  `test_prompt_policy.py` (both currently 15 intents), so drift fails a test (R-26/R-32).

## Rules check

- R-40 one builder + hash per prediction: enforced; AT-13.4 asserts identical hashes.
- R-41 decoding / reasoning off / pinned provider: fixed body; `test_decoding_parameters_match_adr_0014`.
- R-42 one correction turn, still invalid = wrong: `test_runner_correction.py` (BR-15).
- R-43 telemetry + cap + resumable + owner flag: `test_runner_cap.py`, `test_runner_mock.py`;
  the probe's own cap + owner flag: `test_probe_stops_between_models_once_the_cap_is_reached`,
  `test_probe_main_refuses_without_owner_approval`, `test_probe_main_refuses_without_cap`.
- R-44 probe first, exclusions recorded: `test_probe.py`.
- R-25/R-20 masked input only: `test_baseline_masked.py` (real privacy masker, canary absent).
- R-53 stdlib only: `test_stdlib_only.py` AST scan + `test_prediction_format.py` no-farhang scan.
- R-02 no hand-typed numbers: nothing wrote to `results/` in this pass; no scores claimed.
- R-54 key from env only, never written: `test_telemetry_never_contains_the_api_key`,
  `test_api_key_is_sent_as_a_bearer_header`.

## Open items / risks

- **Mock only.** No live call was made (no budget approval, no keys). `results/probe.json`,
  `results/predictions/llm-*`, `results/metrics/llm-*` are not produced yet; they are
  generated by the committed scripts on an owner-approved live run.
- The prompt policy and intent list are a **snapshot** for eval-time fidelity; the
  policy-sync test keeps it honest against `config/intents/banking.yaml`.
- Reasoning-off is inferred from completion tokens per word (ADR-0014 says "should
  cluster"); the ceiling `REASONING_TOKENS_PER_WORD_MAX = 3.0` is a documented heuristic and
  may need a live look before freezing.
- Route/intent_scores in prediction lines reflect only what the model returns (intent is a
  single choice, `intent_scores` carries that one label at 1.0); `route` is `null` because
  the baseline has no router (UC-12 allows LID-less/route-less lines; referee handles nulls).

## For the integrator

- Merge order: this WP depends only on WP-00. Live runs also need WP-V1's frozen
  `benchmark/v1/` and the owner's budget approval.
- Live run: `python benchmark/probe.py --models <ids> --cap-usd <cap> --i-have-owner-approval`
  then `python benchmark/run_llm.py --model <id> --benchmark benchmark/v1 --cap-usd <cap>
  --i-have-owner-approval`. Then hand `results/predictions/llm-*.jsonl` to the referee.
