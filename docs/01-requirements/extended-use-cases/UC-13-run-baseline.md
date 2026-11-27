# UC-13: Run the Fair LLM Baseline

| Field | Value |
|---|---|
| Scope | `benchmark/probe.py`, `benchmark/run_llm.py`, `benchmark/prompt.py` |
| Level | User goal |
| Primary actor | Evaluator; secondary: External LLM |
| Priority | Must (one fair baseline is never cut) |
| Traces | FR-38, FR-39; NFR-04, NFR-19; BR-15; R-25, R-40–R-44, R-53; DESIGN §9.4; ADR-0014 |
| Owning WP | WP-V3 |

## Stakeholders and interests

- **Jury:** the comparison is fair, not a straw man.
- **Owner:** spending stays within the approved budget.

## Preconditions

1. The benchmark is frozen (UC-11).
2. The **owner has approved** the model list and a cost cap in this session (AGENTS §8).
3. `LLM_BASE_URL`, `LLM_API_KEY` and optional `LLM_PROVIDER_PIN` are set as env vars.

## Trigger

`python benchmark/probe.py --models m1,m2` then `python benchmark/run_llm.py --model m1 --benchmark benchmark/v1 --cap-usd 3.00`

## Success guarantee

1. `results/probe.json`: per model `{structured_output: bool, reasoning_off: bool, price_in, price_out, served_provider, excluded: bool, reason}`.
2. `results/predictions/llm-<model>.jsonl` in the referee format, `prompt_sha256` on every line.
3. `results/metrics/llm-<model>.jsonl`: one telemetry row per request `{item_id, model, provider, prompt_tokens, completion_tokens, latency_ms, cost_usd, retries, valid}`.
4. The referee then scores it (**includes UC-12**).

## Main success scenario

1. **Probe:** for each model, send one fixed probe item with strict JSON Schema, temperature 0, reasoning disabled. Check that the schema is honoured, check output tokens per word against the reasoning-off expectation, read the price, and record the served provider.
2. Exclude models failing structured output or reasoning-off, and record why (R-44).
3. **Run:** for each item in order, build messages with the single `build_messages(item)` (system prompt with the annotation policy summary + intent list + urgency rules; user message = **masked** text + numbered token list). Compute its SHA-256 once.
4. Request with temperature 0, top_p 1, seed 20261128, `max_tokens = 64 + 12 × n_tokens`, strict schema `{lid:[enum]×n, intent:enum, urgency:enum}` with fixed length and token echo.
5. Validate the reply: the length matches and the echoed tokens match. If invalid, send **one** fixed correction turn ("Your reply did not match the schema: <error>. Reply again with exactly N labels.").
6. Still invalid → write `valid:false` (counts as wrong, BR-15).
7. Append a telemetry row. Update the running cost. Checkpoint after every item (resumable: completed item ids are skipped on restart).
8. Stop when done or when cumulative cost ≥ cap (then exit code 4, "cap reached", partial file kept).

## Extensions

- **1a. Gateway cannot pin a provider:** record `served_provider` per request. Note it in Limitations.
- **4a. HTTP 429 / 5xx:** exponential backoff, max 5 attempts, not counted as correction turns. After 5 attempts, the item is marked `valid:false, error:"transport"` and **reported separately** in `results/probe.json: transport_failures`.
- **8a. Cap reached before all items:** never score partial runs as if complete. The referee counts missing items as invalid, and the README states the coverage.
- **\*a. Owner has not approved budget:** the script refuses to start without `--i-have-owner-approval` plus a cap. Agents must not pass the flag without that approval.

## Special requirements

- Stdlib only: `urllib.request`, `json`, `hashlib` (R-53).
- The API key is never printed or written to telemetry.
- The baseline gets masked text exactly as Farhang's router would (NFR-04).

## Do / Don't

- **Do** use one prompt builder for all models. **Do** run in the morning, not near the deadline (DESIGN §18).
- **Don't** tune the prompt after seeing test results. **Don't** retry beyond one correction turn.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-13.1 | mock server returning valid JSON | predictions + telemetry written | `tests/benchmark/test_runner_mock.py` |
| AT-13.2 | mock returns invalid twice | `valid:false`, exactly 1 correction turn | `tests/benchmark/test_runner_correction.py` |
| AT-13.3 | cap 0.01 with mock prices | stops, exit 4, resumable | `tests/benchmark/test_runner_cap.py` |
| AT-13.4 | two models | identical `prompt_sha256` per item | `tests/benchmark/test_prompt_hash.py` |
| AT-13.5 | item with phone canary | request body has no canary digits | `tests/benchmark/test_baseline_masked.py` |
