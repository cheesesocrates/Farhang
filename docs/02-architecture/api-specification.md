# API Specification v1

Base path `/v1`. JSON UTF-8. FastAPI generates OpenAPI at `/docs`. This file is the contract. FastAPI models in `api/schemas.py` must match it exactly.

## Common

- Every response has the header `X-Request-Id`.
- Error body: `{"error": "<code>", "detail": "<safe text, never user input>", "request_id": "…"}`.
- CORS: allow all origins for the demo (documented). No auth in v1 (documented in Limitations).

| Code | HTTP | When |
|---|---|---|
| `empty_text` | 422 | text empty or whitespace |
| `text_too_long` | 413 | > 2,000 chars |
| `unknown_pack` | 404 | pack id not installed |
| `unsupported_domain` | 422 | domain ≠ banking |
| `validation_error` | 422 | schema violation |
| `unknown_message` | 404 | feedback for an unknown/evicted message id |
| `already_closed` | 409 | feedback on a resolved/dismissed item |
| `homograph_requires_confirmation` | 409 | correction touches a homograph without confirmation |
| `overlay_unavailable` | 503 | overlay write failed |
| `starting` | 503 | warm-up not finished |
| `internal` | 500 | unexpected |

## `POST /v1/understand`

Request:

| Field | Type | Req | Default | Rule |
|---|---|---|---|---|
| `text` | string | yes | | 1–2,000 chars after trim |
| `pack` | string | no | `ur-roman-en` | installed pack id |
| `domain` | string | no | `banking` | only `banking` |
| `region` | string | no | null | ≤ 64 chars, stored for insights |
| `explain` | bool | no | false | |

Response 200 (`UnderstandResponse`):

```json
{
  "message_id": "6f1c…",
  "pack_version": "ur-roman-en@1.0",
  "masked_text": "…",
  "normalised_text": "…",
  "masked_spans": [{"placeholder":"<CNIC_1>","type":"CNIC","span":[12,27]}],
  "tokens": [
    {"i":0,"t":"acc","span":[5,8],"lid":"EN","p":0.97,"src":"crf","norm":"account","method":"slang"},
    {"i":1,"t":"5k","span":[12,14],"lid":"OTH","p":1.0,"src":"rule","rule":"amount","norm":"5k","method":"passthrough"},
    {"i":2,"t":"nhi","span":[60,63],"lid":"UR","p":0.99,"src":"crf","norm":"nahi","cluster":"UR:nahi","score":1.0,"method":"lookup"}
  ],
  "entities": [
    {"id":"wallet:easypaisa","type":"wallet","surface":"easypaisa","span":[43,52],"method":"exact","score":1.0},
    {"id":null,"type":"amount","surface":"5k","span":[12,14],"value":5000,"currency":"PKR","method":"rule","score":1.0}
  ],
  "concepts": [{"id":"DEBITED","phrase":"kat gaye","tokens":[5,6],"weight":0.92}],
  "intent": {"id":"transfer_failed","confidence":0.94,
             "alternatives":[["refund_request",0.04],["charges_dispute",0.01]]},
  "urgency": "HIGH",
  "urgency_reasons": ["intent_default"],
  "route": "HANDLE",
  "route_reason": "confident_template",
  "action": "Open transfer dispute for PKR 5,000 to Easypaisa; ETA 2–3 working days.",
  "llm_payload": null,
  "review_flags": [],
  "explanation": [["kat gaye","DEBITED","EXPRESSES",0.92],["mila nahi","NOT_RECEIVED","EXPRESSES",0.95],
                  ["DEBITED+NOT_RECEIVED","transfer_failed","SIGNALS",0.9]],
  "timing_ms": {"ingest":0.05,"privacy":0.2,"tokenize":0.1,"lid":4.1,"normalise":0.8,
                "entities":0.5,"concepts":0.3,"intent":9.7,"route":0.1,"total":15.9},
  "contract_version": "1.0"
}
```

Field notes:
- `explanation` is present only if `explain=true`. Otherwise it is `null`.
- Differences from the DESIGN §10.1 sample, all deliberate: `concepts` objects instead of bare ids (bare ids are available as `[c.id]`); `message_id`, `route_reason`, `action`, `llm_payload`, `review_flags`, `contract_version` added; `span` on tokens. ADR-0018 records this.

## `POST /v1/feedback`

Request: `Feedback` (data-contracts §5). Response 200: `{"applied":[OverlayEdge…], "item_status":"resolved"}`.

## `GET /v1/review?pack=&status=open`

Response 200: `{"items":[ReviewItem…]}`. `status` ∈ `open|resolved|dismissed`.

## `POST /v1/review/{message_id}/dismiss`

Response 200: `{"item_status":"dismissed"}`.

## `GET /v1/packs`

Response 200: `{"packs":[{"id","version","languages","scripts","tuned","intent_labels","n_surfaces","n_canonicals"}]}`.

## `GET /v1/graph/explain?surface=&pack=`

Response 200: UC-07 shape `{surface, phonetic_key, canonical, surfaces, concepts, intents, translations, candidates, truncated}`.

## `GET /v1/insights?from=&to=&region=&pack=`

ISO-8601 datetimes, default last 24 h. Response 200: `{"hourly":[…], "top_intents":[…], "rising":[…], "new_spellings":[…], "handled_share": 0.0, "includes_replay": bool}`.

## `GET /v1/benchmark`

Response 200: contents of `results/scores.json` + `results/figures/*.json` series. 404 if not generated.

## `GET /health`

200 `{"status":"ok","packs":[…],"models":{…},"contract_version":"1.0","git_sha":"…","uptime_s":…}`. 503 `{"status":"starting"}` during warm-up.

## Static

`GET /` → `web/index.html`; `/static/*` → `web/`.
