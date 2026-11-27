# UC-01: Understand a Message

| Field | Value |
|---|---|
| Scope | Farhang API (`POST /v1/understand`) |
| Level | User goal |
| Primary actor | Client Application (also Demo User through the UI) |
| Priority | Must |
| Traces | FR-01, FR-02, FR-05–FR-11, FR-13–FR-17, FR-20, FR-22–FR-24, FR-26, FR-33; NFR-01, NFR-03, NFR-21; BR-03, BR-04; DESIGN §5, §10.1 |
| Owning WPs | WP-00 (pipeline), WP-P1 (endpoint), each stage WP |

## Stakeholders and interests

- **Client Application:** a correct, fast, structured result it can act on without parsing free text.
- **Bank:** PII never leaves; routine requests do not cost an LLM call; fraud never gets buried.
- **End customer:** understood regardless of spelling.
- **Jury:** can see every stage's reasoning.

## Preconditions

1. The service is running, and all packs loaded and validated (UC-18).
2. The requested pack exists (default `ur-roman-en`).
3. LID and intent models are loaded, and the calibration temperature and τ are read from config.

## Trigger

The Client Application sends `POST /v1/understand` with `text` and optional `pack`, `domain`, `region`, `explain`.

## Minimal guarantee

Whatever happens: no raw PII value appears in any log, response, file or outbound call. The request returns either a valid `UnderstandResponse` or a typed error (4xx/5xx) with a `request_id`. It never returns a partial, untyped object.

## Success guarantee (postconditions)

1. The response conforms to `UnderstandResponse` (`docs/02-architecture/api-specification.md`).
2. It contains `message_id`, `masked_text`, `normalised_text`, `tokens`, `entities`, `concepts`, `intent`, `urgency`, `route`, `timing_ms`, `pack_version`, plus `explanation` if requested.
3. A masked-only `ResultRecord` is appended to the insights store and, if review conditions hold, to the review queue (FR-27).

## Main success scenario

1. Client sends the request.
2. API validates the schema: `text` is non-empty after trimming and ≤ 2,000 chars, and the pack id is known.
3. API assigns `message_id` (UUIDv4) and a request timestamp (Asia/Karachi).
4. **Ingest [0]:** pipeline applies Unicode NFC and keeps an offset map back to the original text.
5. **Privacy [1]:** pipeline masks PII (**includes UC-02**), producing `masked_text`, `MaskedSpan[]` and a request-scoped vault.
6. **Tokenize:** the shared tokenizer splits `masked_text` into `Token[]`; placeholders are atomic; offsets are mapped back to the original message.
7. **LID [2]:** the rule layer tags conventions `OTH`. The tagger labels remaining tokens `UR`/`EN` with probabilities.
8. **Normalise [3]:** `UR` tokens → variant-graph lookup or inference. `EN` tokens → lower-case + slang map. `OTH` passes through unchanged.
9. **Entities [4]:** gazetteer and amount/date rules produce `EntityMatch[]` with values.
10. **Concepts [5]:** longest-first phrase and word matching produces `ConceptHit[]`.
11. **Intent + urgency [6]:** calibrated classifier and concept-signature rules combine into `IntentResult` with top-3. Urgency comes from the intent default and is raised by concepts.
12. **Route [7]:** router returns `HANDLE` (confidence ≥ τ, intent has a template) with the filled action template.
13. Pipeline records `timing_ms` per stage.
14. API builds the response from masked data only. The vault is discarded.
15. API appends the masked `ResultRecord` to insights and returns 200.

## Extensions

- **2a. Text empty or whitespace only:** 422 `{"error":"empty_text"}`. End.
- **2b. Text > 2,000 characters:** 413 `{"error":"text_too_long","limit":2000}`. End.
- **2c. Unknown pack id:** 404 `{"error":"unknown_pack","installed":[...]}` (FR-33). End.
- **2d. `domain` ≠ `banking`:** 422 `{"error":"unsupported_domain","supported":["banking"]}`. End.
- **5a. No PII found:** `masked_text == NFC(text)`, `spans = []`. Continue.
- **6a. Token in Urdu script:** tokenized normally. Rule `script_arabic` tags it `UR` in step 7.
- **7a. Token is a placeholder:** rule layer tags `OTH`, `rule="placeholder"`.
- **8a. `UR` token unseen and below threshold:** left unchanged, `method="unknown_variant"`. The result is marked for review (FR-27). Continue.
- **8b. Token on the homograph list:** only explicit (seed/human) edges are used. Never inferred.
- **9a. Entity near-miss below similarity threshold:** no entity. The token remains available to concepts.
- **10a. No concept found:** `concepts = []`. Rule score is 0. Intent relies on the classifier.
- **11a. Urgency becomes CRITICAL:** go to **UC-03**. Route will be `HUMAN_PRIORITY`.
- **12a. Confidence < τ, or intent has no template:** go to **UC-04**. Route `LLM`, with payload.
- **12b. Confidence < τ:** also enqueue for review (FR-27).
- **14a. `explain = true`:** include **UC-05** data: per-token details and path with weights.
- **\*a. Any stage raises an unexpected exception:** the pipeline aborts and the API returns 500 `{"error":"internal","request_id":...}`. The log records stage name, exception type and `message_id`, **never** the text or the exception message (R-21). The vault is discarded.
- **\*b. Total time > 2 s:** the response is still returned. A warning is logged with `timing_ms` only.

## Special requirements

- p50 < 50 ms, p95 < 150 ms, excluding the LLM (NFR-01).
- Deterministic: same input + same graph state → same output (except `message_id`, `timing_ms`).
- No network I/O on the request path. The router *builds* the LLM payload but **does not call** the LLM; the client app does (ADR-0011).

## Do / Don't for implementers

- Do: R-10, R-11, R-12, R-13, R-14, R-20, R-26, R-27.
- Don't: tokenize before masking (placeholders must be atomic); call any LLM from Farhang; put `vault` in any serialised object; catch-and-ignore exceptions inside a stage.

## Acceptance tests

| # | Given | When | Then | Test |
|---|---|---|---|---|
| AT-01.1 | `"mere acc se 5k kat gaye easypaisa pe bheje the mila nhi"` | understand | intent `transfer_failed`, urgency `HIGH`, entities include `wallet:easypaisa` and amount 5000 PKR, `acc`→`account` (EN), `nhi`→`nahi` (UR) | `tests/pipeline/test_understand_golden.py` |
| AT-01.2 | text with CNIC `35202-1234567-1` | understand | `masked_text` has `<CNIC_1>`; the whole response JSON contains no `35202` | `tests/privacy/test_no_leak.py` |
| AT-01.3 | `""` | POST | 422 `empty_text` | `tests/api/test_validation.py` |
| AT-01.4 | 2,001 chars | POST | 413 | `tests/api/test_validation.py` |
| AT-01.5 | `pack="xx"` | POST | 404 with installed list | `tests/api/test_validation.py` |
| AT-01.6 | same input twice | understand | identical except `message_id`, `timing_ms` | `tests/pipeline/test_determinism.py` |
| AT-01.7 | `"me is main hi"` | understand | EN-tagged tokens never carry a `cluster` | `tests/normalise/test_en_untouched.py` |
| AT-01.8 | benchmark set | latency script | p50 < 50 ms | `scripts/bench_latency.py` |

## Open issues

- OI-01.1: Should `HANDLE` responses include the template with slots filled from entities (amount, wallet)? **Default: yes.** Owner to confirm.
