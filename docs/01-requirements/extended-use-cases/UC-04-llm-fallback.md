# UC-04: Fall Back to LLM with Compact Payload

| Field | Value |
|---|---|
| Scope | `farhang/router.py` |
| Level | Subfunction (extends UC-01 at routing) |
| Primary actor | Pipeline; secondary: Client Application, which calls its own LLM |
| Priority | Must |
| Traces | FR-20, FR-21; NFR-03; BR-04, BR-06; R-25, R-26, R-27; DESIGN §5.2 [7], H3 |
| Owning WP | WP-M5 |

## Stakeholders and interests

- **Bank:** the LLM gets the minimum needed, masked, so tokens and PII exposure are minimised.
- **Client app:** a ready-to-send structured payload, with no prompt engineering on their side.

## Extension point and condition

UC-01 step 12. Condition: urgency ≠ CRITICAL **and** (calibrated confidence < τ **or** the top intent has an empty `action_template`).

## Success guarantee

`route = "LLM"` and `llm_payload` is present with exactly these fields:

| Field | Content |
|---|---|
| `text` | masked **normalised** text |
| `intents` | top-3 `[intent_id, calibrated_confidence]` |
| `entities` | `EntityMatch[]` (ids, types, values; placeholders, never raw values) |
| `concepts` | concept ids |
| `pack` | pack id + version |
| `instructions_ref` | id of the client-side system prompt template (`config/router.yaml: llm_system_prompt_id`) |

`route_reason` ∈ {`low_confidence`, `no_template`, `out_of_scope`}.

## Main success scenario

1. The router receives `IntentResult`, entities, concepts, masked normalised text and `RouterConfig`.
2. Urgency is not CRITICAL.
3. Top confidence (calibrated) < τ (from `config/router.yaml`).
4. The router builds `LLMPayload` from masked fields only.
5. The router returns `RouteDecision(route="LLM", reason="low_confidence", llm_payload=...)`.
6. UC-01 continues. The result also enters the review queue (FR-27).

## Extensions

- **3a. Confidence ≥ τ but the intent's template is empty (e.g. `out_of_scope`):** route LLM, reason `no_template` / `out_of_scope` (BR-06).
- **4a. Payload size would exceed `config/router.yaml: max_payload_chars` (default 1,500):** truncate `text` at a token boundary and set `truncated: true`. Never drop intents or concepts.

## Special requirements

- The router does no network I/O. Farhang never calls the LLM in production (ADR-0011). The **benchmark** baseline runner is the only LLM caller in the repo.
- Payload token count is logged (count only) to measure H3 ("calls avoided vs shorter messages").

## Do / Don't

- **Do** include only masked fields. **Do** keep τ and `max_payload_chars` in config.
- **Don't** include `original_text`, the vault, offsets or `tokens[]` in the payload. **Don't** compute τ in code.

## Acceptance tests

| # | Given | Then | Test |
|---|---|---|---|
| AT-04.1 | confidence 0.40, τ = 0.80 | `route=LLM`, reason `low_confidence`, payload has 5 fields + `instructions_ref` | `tests/router/test_llm_payload.py` |
| AT-04.2 | `out_of_scope` at 0.99 | `route=LLM`, reason `out_of_scope` | `tests/router/test_llm_payload.py` |
| AT-04.3 | message with phone canary | payload JSON has `<PHONE_1>`, no digits of the canary | `tests/privacy/test_no_leak.py` |
| AT-04.4 | τ changed in a temp config | routing changes with no code change | `tests/router/test_config_driven.py` |
