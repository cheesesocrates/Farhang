# Functional Requirements

Each requirement is testable. "The system" means Farhang. Priority uses MoSCoW: **M**ust, **S**hould, **C**ould. A Must is never cut. A Should is cut only from the cut list.

## FR-A. Ingest and tokenization

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-01 | The system shall accept UTF-8 text up to 2,000 characters per message and reject longer input with HTTP 413 | M | UC-01 | §10 |
| FR-02 | The system shall tokenize with one shared tokenizer that splits on whitespace and punctuation, keeps hashtags, mentions, URLs, numbers with units ("5k", "500rs"), emoji and placeholders as single tokens, and records character offsets into the **original** message | M | UC-01 | §5.2 [0] |

## FR-B. Privacy

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-03 | The system shall detect CNIC, Pakistani mobile numbers (`03xx…`, `+92…`), PK IBAN, card numbers (Luhn-valid) and email addresses, and replace each with a typed numbered placeholder (`<CNIC_1>`) | M | UC-02 | §5.2 [1] |
| FR-04 | The system shall keep the placeholder → raw value map inside the request only, and never log, persist or return it | M | UC-02 | §5.2 [1] |
| FR-05 | The system shall run every later stage, and any external call, on masked text only | M | UC-02, UC-04 | §5.2 [1] |

## FR-C. Language identification

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-06 | The system shall label every token `UR`, `EN` or `OTH` with a probability | M | UC-01 | §5.2 [2] |
| FR-07 | The system shall label numbers, URLs, hashtags, mentions, laughter, emoji and placeholders `OTH` by rule, with p = 1.0 and the rule name | M | UC-01 | §5.2 [2] |
| FR-08 | The system shall label remaining tokens with a trained tagger selected per pack (CRF floor; encoder optional) | M | UC-01, UC-17 | §5.2 [2] |

## FR-D. Normalisation

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-09 | The system shall normalise only `UR` tokens through the pack's variant graph, returning the canonical form, cluster id, score and method (`lookup` / `inference`) | M | UC-01 | §5.2 [3] |
| FR-10 | The system shall lower-case `EN` tokens and apply the pack's English slang map ("plz" → "please", "acc" → "account") | M | UC-01 | §5.2 [3] |
| FR-11 | For an unseen `UR` token, the system shall compute its phonetic key, score candidate clusters, and attach it if the score ≥ the pack threshold; otherwise leave it unchanged and flag `unknown_variant` | M | UC-01, UC-06 | §5.2 [3] |
| FR-12 | The system shall never merge surfaces listed in the pack's homograph list across meanings | M | UC-09 | §6.2.3 |

## FR-E. Entities

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-13 | The system shall resolve banks, wallets, telcos, card brands, products and places to canonical entity ids from the pack gazetteer, by normalised exact match and then character n-gram similarity | M | UC-01 | §5.2 [4] |
| FR-14 | The system shall extract amounts ("500", "5k", "5 hazar", "paanch sau") and relative dates ("kal", "parson", "pichlay hafte") and return their values | S | UC-01 | §5.2 [4] |

## FR-F. Concepts, intent, urgency

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-15 | The system shall map canonical words and phrases to shared concept ids through `EXPRESSES` edges, longest phrase first | M | UC-01 | §5.2 [5] |
| FR-16 | The system shall predict one of the 15 banking intents with calibrated confidence and the top-3 alternatives | M | UC-01 | §5.2 [6] |
| FR-17 | The system shall combine classifier scores with concept-signature rule scores, so that a pack with zero intent labels still produces intents | M | UC-01, UC-08 | §5.2 [6] |
| FR-18 | The system shall assign urgency `CRITICAL`, `HIGH` or `NORMAL`. Any fraud concept forces `CRITICAL` | M | UC-03 | §5.2 [6] |

## FR-G. Routing

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-19 | The system shall route `HUMAN_PRIORITY` whenever urgency is `CRITICAL` | M | UC-03 | §5.2 [7] |
| FR-20 | The system shall route `HANDLE` when calibrated confidence ≥ τ and the intent has an action template; otherwise `LLM` | M | UC-01, UC-04 | §5.2 [7] |
| FR-21 | For `LLM` routes, the system shall build a compact payload: masked normalised text, top-3 intents with scores, entities and concepts. It shall not include the raw message | M | UC-04 | §5.2 [7] |
| FR-22 | τ and action templates shall be loaded from configuration files | M | UC-01 | §5.2 [7] |

## FR-H. Explanation and API

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-23 | With `explain: true`, the response shall include per-token details and the path Surface → Canonical → Concept → Intent with weights | M | UC-05 | §10.1 |
| FR-24 | Every response shall include `timing_ms` per stage and `pack_version` | M | UC-01 | §10.1 |
| FR-25 | The system shall expose `GET /v1/packs`, `GET /v1/graph/explain`, `GET /v1/insights`, `POST /v1/feedback`, `GET /health` | M | UC-07, UC-15, UC-06, UC-18 | §10.2 |
| FR-26 | Every `understand` response shall carry a `message_id` that `POST /v1/feedback` can refer to | M | UC-06 | §10.2 |

## FR-I. Learning loop

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-27 | Low-confidence results (confidence < τ) and results containing `unknown_variant` tokens shall enter a review queue | M | UC-06 | §5.2 [8] |
| FR-28 | A reviewer correction shall write `VARIANT_OF` and/or `EXPRESSES` edges with `source: human` and append a labelled example | M | UC-06 | §5.2 [8] |
| FR-29 | The next identical or near-identical message shall use the corrected graph without retraining or restart | M | UC-06 | §5.2 [8] |

## FR-J. Language packs

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-30 | The system shall load every pack under `packs/` at startup, validate it against the pack schema, and refuse to start if a pack is invalid (the error names the file and field) | M | UC-09, UC-18 | §7.2 |
| FR-31 | Adding a pack shall require no change to `farhang/` code | M | UC-09 | §7.1 |
| FR-32 | `tune_pack.py` shall tune the §7.3 hyperparameters and write them back into `pack.yaml` | S | UC-10 | §7.3 |
| FR-33 | The request shall select a pack by id; an unknown pack id gives HTTP 404 with the list of installed packs | M | UC-08 | §10.1 |

## FR-K. Benchmark and evaluation

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-34 | `benchmark.json` shall record `items_sha256` and `gold_sha256`; the referee shall refuse to run if either digest mismatches | M | UC-11, UC-12 | §9.1 |
| FR-35 | The referee shall reject prediction files whose token lists do not match the benchmark exactly (count, order, strings) | M | UC-12 | §9.1 |
| FR-36 | The referee shall compute every §9.3 metric, with 95% message-level bootstrap CIs (1,000 resamples, fixed seed) and exact McNemar between systems | M | UC-12 | §9.3 |
| FR-37 | The referee shall output `results/scores.json` and `results/scores.md` | M | UC-12, UC-14 | §9.2 |
| FR-38 | The baseline runner shall enforce the §9.4 fairness protocol and write per-request telemetry JSONL | M | UC-13 | §9.4 |
| FR-39 | The probe shall test each model for structured outputs, reasoning-off and price, and record exclusions | M | UC-13 | §9.4 |

## FR-L. UI and insights

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-40 | The UI shall have four tabs: Live, Packs, Benchmark, Insights and Review | M (Insights: S) | UC-05, UC-08, UC-14, UC-15 | §11.1 |
| FR-41 | The Live tab shall show per token: language colour, normalised form, masked spans, entity chips, concept path, intent and confidence, urgency badge, route and per-stage timing | M | UC-05 | §11.1 |
| FR-42 | The Benchmark tab shall render the results table and charts **only** from `results/scores.json` | M | UC-14 | §11.1 |
| FR-43 | The system shall aggregate concepts, intents and urgency by hour and region | S | UC-15 | §5.2 [9] |

## FR-M. Data

| ID | Requirement | Pri | UC | DESIGN |
|---|---|---|---|---|
| FR-44 | Every data record shall carry `source` ∈ {`human`, `synthetic`, `noise`, `public:<name>`} and, for human records, `writer_id` | M | UC-16 | §8.2 |
| FR-45 | Splits shall be by writer and template, with exact duplicates removed across splits and near duplicates flagged | M | UC-16 | §8.4 |
