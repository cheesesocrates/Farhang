# Runtime Scenarios

Step-by-step interaction descriptions (the text equivalent of sequence diagrams). Each row is one message between participants, in order.

## RS-1: Understand, routed HANDLE (UC-01)

| # | From | To | Message | Data |
|---|---|---|---|---|
| 1 | Client | API | `POST /v1/understand` | `{text, pack, explain}` |
| 2 | API | API | validate request, assign `message_id`, `now` | |
| 3 | API | Pipeline | `understand(text, pack, explain, now)` (threadpool) | |
| 4 | Pipeline | ingest | `prepare(text)` | → `Prepared` |
| 5 | Pipeline | privacy | `mask(prepared)` | → `PrivacyResult` (vault stays here) |
| 6 | Pipeline | tokenizer | `tokenize(masked_text, offset_map)` | → `Token[]` |
| 7 | Pipeline | lid | `tag(tokens, pack)` | rule layer, then CRF → `LidTag[]` |
| 8 | Pipeline | normalise | `normalise(tokens, tags, pack)` | GraphStore lookups → `NormToken[]` |
| 9 | Pipeline | entities | `resolve(norm, pack, now)` | → `EntityMatch[]` |
| 10 | Pipeline | concepts | `extract(norm, pack, cfg)` | → `ConceptHit[]` |
| 11 | Pipeline | intent | `predict(features, cfg, models)` | clf + rules + calibration + urgency → `IntentResult` |
| 12 | Pipeline | router | `route(...)` | → `RouteDecision(HANDLE, action)` |
| 13 | Pipeline | queries | `path_for(result)` if explain | → `ExplanationStep[]` |
| 14 | Pipeline | ReviewQueue | `offer(result)` | ignored (confident, no unknowns) |
| 15 | Pipeline | ResultSink | `write(result, region)` | masked `ResultRecord` |
| 16 | Pipeline | API | return `UnderstandResult` | vault garbage-collected with `PrivacyResult` |
| 17 | API | Client | 200 `UnderstandResponse` | |

## RS-2: Fraud message escalated (UC-03)

Same as RS-1 up to step 10. Concepts include `CALLER_CLAIMS_BANK`, `OTP` and `ASKED_BY_CALLER`.

| # | From | To | Message |
|---|---|---|---|
| 11a | intent | intent.rules | `urgency(top, concepts, cfg)` → `("CRITICAL", ("concept_pair:OTP+ASKED_BY_CALLER",))` |
| 12a | router | router | urgency checked first → `RouteDecision(HUMAN_PRIORITY, reason="critical")` |
| 17a | API | Client | 200, `route=HUMAN_PRIORITY`, no payload, no action |

## RS-3: Low confidence, LLM fallback and review (UC-04, UC-06)

| # | From | To | Message |
|---|---|---|---|
| 12b | router | router | confidence 0.52 < τ 0.80 → `RouteDecision(LLM, low_confidence, llm_payload)` |
| 14b | Pipeline | ReviewQueue | `offer(result)` → added (flag `low_confidence`) |
| 17b | API | Client | 200, `route=LLM`, `llm_payload` |
| 18b | Client | its own LLM | sends `llm_payload` (outside Farhang) |

## RS-4: Correction and immediate effect (UC-06)

| # | From | To | Message | Data |
|---|---|---|---|---|
| 1 | UI | API | `GET /v1/review?pack=ur-roman-en` | |
| 2 | API | ReviewQueue | `list(pack)` | → items |
| 3 | UI | API | `GET /v1/graph/explain?surface=pesy` | → candidates |
| 4 | UI | API | `POST /v1/feedback` | `{message_id, corrections:[{pesy→paise}], reviewer}` |
| 5 | API | learning | `apply_feedback(fb, queue, packs, cfg)` | |
| 6 | learning | learning | homograph check, build `OverlayEdge`s | |
| 7 | learning | filesystem | lock + append `state/overlays/ur-roman-en.jsonl` + fsync | |
| 8 | learning | GraphStore | `add_edge(edge)` | in memory |
| 9 | learning | ReviewQueue | mark resolved | |
| 10 | API | UI | 200 `{applied, item_status}` | |
| 11 | UI | API | `POST /v1/understand` same text | `pesy` → `lookup` → `UR:paise` |

## RS-5: Startup (UC-18)

| # | Actor | Action |
|---|---|---|
| 1 | api.main | `load_config(root)` → `AppConfig` (fail fast on error) |
| 2 | api.main | `load_all(packs/, cfg)` → validate each, load graph.json, replay overlay |
| 3 | api.main | load `ModelBundle` (LID per pack, intent clf, temperature) |
| 4 | api.main | construct `Pipeline`, `ReviewQueue`, `ResultSink` |
| 5 | api.main | warm-up `understand()` once per pack (not recorded in insights) |
| 6 | api.main | log `ready in X s`, health → ok |

## RS-6: Benchmark run (UC-11 to UC-13)

| # | Actor | Action | Output |
|---|---|---|---|
| 1 | Evaluator | `build_benchmark.py --version v1` | `benchmark/v1/*` + digests |
| 2 | Owner | approves freeze, tags `benchmark-v1` | git tag |
| 3 | Evaluator | `predict_farhang.py --benchmark benchmark/v1` | `results/predictions/farhang.jsonl` |
| 4 | Evaluator | `probe.py` (owner-approved budget) | `results/probe.json` |
| 5 | Evaluator | `run_llm.py --model m --cap-usd X` | predictions + telemetry |
| 6 | Evaluator | `referee.py --pred … --pred …` | `results/scores.json`, `scores.md` |
| 7 | Evaluator | `analyse.py` | `results/figures/*.json|png` |
| 8 | Product | README/deck copy from `scores.md` | |
