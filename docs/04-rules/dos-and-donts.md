# Do's and Don'ts

Binding on every human and agent. Every rule has an ID. Cite it in handoffs, reviews and commit bodies. Rules come from `DESIGN.md` (section given) or from an ADR. If a rule blocks you, escalate (`AGENTS.md` §10). Never quietly break one.

Severity: **MUST** = violation blocks merge. **SHOULD** = needs written justification in the handoff to deviate.

---

## A. Measurement and honesty

| ID | Do | Don't | Sev | Source |
|---|---|---|---|---|
| R-01 | Build the frozen test set and the referee **before** training any model | Train or tune anything on data resembling the test set before it is frozen | MUST | §0.1 |
| R-02 | Report only numbers produced by `benchmark/referee.py` or telemetry, with 95% CIs | Type a number into the README, deck or UI by hand | MUST | §0.2, §3 |
| R-03 | Use human-written messages for the test set; record a writer id | Put synthetic, generated, paraphrased or noise-injected messages in `benchmark/` | MUST | §0.3, §8.4 |
| R-04 | Label every synthetic source `synthetic` in its metadata | Describe synthetic data as real | MUST | §3 |
| R-05 | Split by writer and by template, dedupe exact matches, flag near duplicates (Jaccard ≥ 0.9) | Split randomly by message | MUST | §8.4 |
| R-06 | State results for H1–H5 whichever way they come out | Hide or reword a negative result | MUST | §9.5 |
| R-07 | Report Hinglish results labelled "Hindi-English" | Report Hinglish numbers as Roman Urdu, or mix the two | MUST | §3, §7.5 |
| R-08 | Say "designed for many languages, tested on two" | Say "works for any language", "70% of communication is Urdish", "2×–5× higher bills", "global AI can't read Roman Urdu" | MUST | §3 |
| R-09 | Verify `items_sha256` before scoring | Edit `benchmark/v1/*` after freezing. Any change is a new version `v2` and needs the owner's approval | MUST | §9.1 |

## B. Pipeline correctness

| ID | Do | Don't | Sev | Source |
|---|---|---|---|---|
| R-10 | Use the single tokenizer in `farhang/tokenizer.py` everywhere: training, inference, benchmark and baseline | Write a second tokenizer, call `.split()`, or use a model tokenizer to define tokens | MUST | §5.2 [0] |
| R-11 | Tag language **before** normalising. Normalise only `UR` tokens via the variant graph | Normalise `EN` or `OTH` tokens through the Urdu graph ("me", "to", "is", "hi", "main" are words in both languages) | MUST | §0.4 |
| R-12 | Handle numbers, URLs, hashtags, mentions, laughter, emoji and placeholders with rules → `OTH` | Send rule-matchable tokens to a model | MUST | §0.6 |
| R-13 | Keep each stage a pure function with typed I/O from `farhang/types.py` | Share mutable globals between stages, or do I/O inside a stage (exceptions: ADR-0017 overlay write, the injected logger) | MUST | §5.1 |
| R-14 | Record per-stage timing in `timing_ms` | Report latency that includes model loading or excludes a stage | MUST | §10.3 |
| R-15 | Respect the homograph list in every merge decision | Let clustering chain distinct words ("kar"→"kare"→"kari") into one cluster | MUST | §6.2.3 |
| R-16 | Match phrases longest-first | Match single words before the phrases that contain them | MUST | §5.2 [5] |
| R-17 | Leave unknown low-score tokens unchanged and flag them `unknown_variant` | Force-attach an unseen token to the nearest cluster below threshold | MUST | §5.2 [3] |
| R-18 | Return values for amounts and dates (5k → 5000) | Return only spans for amounts | SHOULD | §5.2 [4] |

## C. Safety, privacy, routing

| ID | Do | Don't | Sev | Source |
|---|---|---|---|---|
| R-20 | Mask PII as stage 1, before any other processing | Let any later stage, log, file, cache or external call see raw PII | MUST | §5.2 [1] |
| R-21 | Keep the placeholder → value vault request-scoped, in memory | Log, serialise, return in an API response or persist raw PII values, including in exception messages and test snapshots | MUST | §5.2 [1], ADR-0012 |
| R-22 | Validate with checksums where one exists (Luhn for cards) | Mask every 16-digit number as a card without the Luhn check | SHOULD | §5.2 [1] |
| R-23 | Route `CRITICAL` → `HUMAN_PRIORITY` regardless of confidence | Let a high-confidence intent override a fraud concept | MUST | §5.2 [7], BR-01 |
| R-24 | Any fraud concept forces `CRITICAL` urgency | Downgrade urgency on the classifier's opinion | MUST | §5.2 [6], BR-02 |
| R-25 | Send the LLM only the compact masked payload (masked normalised text, top-3 intents, entities, concepts) | Send the raw message to any LLM, including the baseline | MUST | §5.2 [7], §9.4 |
| R-26 | Read τ, action templates and weights from configuration | Hard-code thresholds or templates in Python | MUST | §5.2 [7] |
| R-27 | Route on **calibrated** confidence | Route on raw softmax scores | MUST | §5.2 [6] |

## D. Language packs and graph

| ID | Do | Don't | Sev | Source |
|---|---|---|---|---|
| R-30 | Add a language as data + config in `packs/<id>/` | Add `if pack == "hi-roman-en"` or any pack-specific branch in `farhang/` | MUST | §7.1 |
| R-31 | Generalise any code change a new pack needs so every pack benefits | Fork a stage for one language | MUST | §7.1 |
| R-32 | Keep concepts and intents shared in `config/`. Packs own Surface and Canonical only | Define a concept or intent inside a pack | MUST | §6.1, ADR-0007 |
| R-33 | Write the tuned hyperparameters back into `pack.yaml` | Leave tuned values only in a notebook or log | MUST | §7.3 |
| R-34 | Load each pack's graph in < 2 s | Rebuild clusters at request time | SHOULD | §6.3 |
| R-35 | Write learning-loop edges with `source: human` to the pack overlay | Mutate seed files (`seed_lexicon.tsv`, `phrases.tsv`) from the API | MUST | ADR-0017 |

## E. Baseline fairness

| ID | Do | Don't | Sev | Source |
|---|---|---|---|---|
| R-40 | Build every prompt with the one `build_messages()`, store the prompt hash per prediction | Tweak the prompt per model | MUST | §9.4 |
| R-41 | Use temperature 0, top_p 1, a fixed seed, strict JSON schema, reasoning off, a pinned provider | Compare models under different decoding or reasoning settings | MUST | §9.4 |
| R-42 | Allow one fixed correction turn; still invalid = wrong | Retry until valid, or drop failures | MUST | §9.4 |
| R-43 | Log one JSONL telemetry row per request, enforce a cost cap, make runs resumable | Run the baseline without a cost cap or without the owner's budget approval | MUST | §9.4, AGENTS §8 |
| R-44 | Probe first; record each excluded model and why | Silently drop a model | MUST | §9.4 |

## F. Code, repo and agents

| ID | Do | Don't | Sev | Source |
|---|---|---|---|---|
| R-50 | Commit only under the owner's configured git identity | Add `Co-Authored-By`, AI attribution, `--author`, or identity env overrides | MUST | AGENTS §6 |
| R-51 | Write only inside your WP's write set | Edit another WP's files, even "trivially" | MUST | AGENTS §2 |
| R-52 | Ask the owner before adding a dependency | `pip install` something and import it | MUST | AGENTS §8 |
| R-53 | Keep `benchmark/referee.py`, `run_llm.py`, `probe.py` and `analyse.py` standard-library only | Import numpy, pandas, sklearn or requests in measurement code | MUST | §12 |
| R-54 | Read secrets from environment variables | Commit keys, `.env`, tokens | MUST | §15 |
| R-55 | Keep training data organised and documented in `data/` | Commit unprocessed raw data dumps | MUST | §8.2, §18 |
| R-56 | Write code from scratch in the window; disclose every external model, dataset, API and library | Paste in code from a previous project without disclosure | MUST | §0.8 |
| R-57 | Add a test for every public function you add | Merge untested public behaviour | SHOULD | `06-quality` |
| R-58 | Keep the UI restrained: warm neutrals, serif headings, sans data, mono tokens, one accent for urgency | Use gradients, glows, robot illustrations or chat-bubble clichés | SHOULD | §11.2 |
| R-59 | Show every stage's effect per token in the UI | Hide the reasoning path behind a single answer | MUST | §0.5 |

---

## Quick self-check before every commit

1. Did I touch only my write set? (R-51)
2. Could any raw PII reach a log, file, response or external call through my change? (R-20, R-21, R-25)
3. Did I normalise anything not tagged `UR`? (R-11)
4. Did I hard-code a threshold, template or pack name? (R-26, R-30)
5. Does any number I wrote come from the referee? (R-02)
6. Is my commit message free of every attribution trailer except `Refs:`? (R-50)
