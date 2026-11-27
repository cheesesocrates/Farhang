# Farhang: Design Document

> **Farhang** (فرهنگ, "dictionary, lexicon, culture") is a language layer that sits in front of any AI-facing, customer-facing application and turns messy code-mixed text (Roman Urdu mixed with English, typed however the user likes) into clean, structured meaning: language tags, normalised text, entities, concepts, intent, urgency and a routing decision. It is built so that a new low-resource language is added as a **language pack**, not as a rewrite.

This document is the single source of truth for building Farhang. It is written for the engineers and agents who will build it. Read it top to bottom once; then use the section numbers as a checklist. Where this document and a teammate's memory disagree, this document wins until it is edited.

Working name: **Farhang**. Rename freely; nothing in the design depends on it.

---

## 0. Rules for whoever builds this

1. **Build the measurement before the product.** The frozen test set and the scoring script (§9) exist before any model is trained. Every number shown on stage comes out of that script.
2. **Never claim what we did not measure.** No market percentages, no cost multipliers, no "works for any language" unless a number in our own results table supports it. See §3.
3. **Test on human-written messages.** Synthetic data is allowed for training. The test set that produces headline numbers is written by people, not by a generator.
4. **Language tagging comes before normalisation.** "me", "to", "is", "hi", "main" are words in both English and Roman Urdu. Normalise only tokens tagged as Urdu, or the normaliser will corrupt English.
5. **Every stage is inspectable.** The UI shows what each stage did to each token. A judge must be able to see the reasoning path, not trust a black box.
6. **Deterministic where the problem is deterministic.** Numbers, URLs, hashtags, mentions, laughter and emoji are handled by rules, not models.
7. **Cut scope, never rigour.** If time runs short, drop features from the cut list (§14.3). Do not drop the benchmark, the baseline, or the honesty section.
8. **Write code from scratch inside the competition window.** List every external model, dataset, API and library in the README (§15).

---

## 1. Problem

People in Pakistan type to apps, banks, telcos and support bots in a mix of Roman Urdu and English. The same word appears in many spellings ("kya", "kia", "kiya", "kyaa"), vowels are dropped, English and Urdu words alternate mid-sentence, and many short words are valid in both languages. There is no standard spelling.

Consequences for a business deploying AI support:

- **Misunderstanding.** Intent and urgency are misread, especially for short, noisy, urgent messages ("paisay kat gaye mila nhi").
- **Cost.** Every message goes to a large general-purpose model with a long prompt, even the simple, repetitive ones that a small model could handle.
- **Inconsistency.** The same request phrased with different spellings gets different answers.
- **Escalation to humans.** Failures send customers back to call centres.
- **Privacy exposure.** Raw messages containing CNIC numbers, phone numbers and account numbers are sent to third-party model APIs.

The underlying gap: there is no reusable, measurable layer that understands Roman Urdu code-mixed text before it reaches the application's LLM, and no way to extend such a layer to other low-resource, romanised, code-mixed languages (Hinglish, Roman Punjabi, Roman Sindhi, Arabizi and others) without starting over.

## 2. What Farhang is, and is not

**It is:**
- A pre-processing and routing API: one call before your LLM.
- A pipeline of small, fast, inspectable stages backed by a multilingual concept graph.
- A framework where languages are data (packs) and the code is shared.
- A benchmark and scoring harness that proves its own claims.

**It is not:**
- A chatbot. It does not write answers to customers.
- A general translator.
- A replacement for an LLM on hard, open-ended requests. It decides which requests need one.

### 2.1 Target users
- **Primary (paying):** banks, mobile wallets, telcos, e-commerce and any business running Urdu-speaking customer support through AI.
- **Secondary:** developers building Urdu-facing AI apps who need clean input.
- **Beneficiaries:** customers whose messages are understood the first time, in their own way of writing.

### 2.2 Demo domain
Build and evaluate in **one domain: banking and mobile-wallet support**. It has clear intents, real urgency (fraud, lost money), heavy PII, and judges understand it instantly. The architecture is domain-agnostic; the evaluation is not, and we say so.

---

## 3. Claims policy

What goes on slides, in the video and in the README.

| Allowed | Condition |
|---|---|
| Accuracy, F1, urgent-message recall | From our referee on our frozen human-written test set, with confidence intervals |
| "X% of messages handled without an LLM call" | Measured on the test set at the chosen threshold |
| Cost and latency per 1,000 messages | Measured from our telemetry, for **both** our pipeline and the LLM baseline |
| "New language added with zero intent labels" | Only if the second-pack result (§9.6) exists, with its number |
| "Works on Hinglish" | Only with the Hinglish evaluation result, labelled as Hindi-English |

| Not allowed | Why |
|---|---|
| "70% of online communication is Urdish" | No source |
| "2× to 5× higher AI bills" | Not measured; replace with our own measured ratio |
| "Global AI cannot understand Roman Urdu" | False; large models read it reasonably well. Our argument is cost, consistency, privacy and control |
| "Works for any language" | We test two. Say "designed for", "tested on two" |
| Reporting Hindi-English numbers as Roman Urdu | Related, not the same language. Urdu has Persian and Arabic vocabulary Hindi does not |
| Calling synthetic data real | Every synthetic source is labelled as synthetic |

---

## 4. Hackathon constraints and how the design meets them

| Constraint | Value |
|---|---|
| Event | Capital Youth Expo, Competition 04-HK, Hackathon (Innovation Sprint) |
| Track | Track 5: Urdu and Regional Tech (fits best). Confirm the registered track |
| Submission | **Sat Nov 28, 2026, 11:59 PM PKT** |
| Required | Public GitHub/GitLab repo with full source and clear README; live deployment link; 2-minute video walkthrough; slide deck (PDF or PPTX) |
| Final | Dec 2, 2026: 5-minute live pitch, 2 minutes jury Q&A; arrive 15 minutes early |
| Freeze | Major features freeze at submission; only config/environment fixes after |
| Disclosure | All external APIs and libraries listed in README |

### 4.1 Judging rubric mapping (25 points each)

| Criterion | What earns it here |
|---|---|
| Innovation and creativity | Concept graph shared across languages; language packs; zero-label intent transfer to a second language; privacy redaction before the LLM |
| Technical execution | Working pipeline, live deployment, frozen benchmark, fair LLM baseline, measured latency and cost, learning loop that updates the graph live |
| Real-world impact and viability | Banking support is a paid market; urgent fraud messages escalated; PII never leaves; cost per 1,000 messages; path to more languages |
| Presentation and UI/UX | One screen that shows every stage; a benchmark slide with three numbers; a live second-language switch |

---

## 5. Architecture

### 5.1 Pipeline

```
 message (raw text, any spelling)
   │
   ▼
 [0] Ingest ── fixed tokenizer; keeps original offsets
   │
   ▼
 [1] Privacy ── detect and mask CNIC, phone, account/IBAN, card, email
   │
   ▼
 [2] Word-level language ID ── each token: UR | EN | OTH
   │        rules for conventions (numbers, URLs, #tags, @, laughter, emoji)
   │        + trained tagger for words
   ▼
 [3] Normalise ── UR tokens only, via the pack's spelling-variant graph
   │
   ▼
 [4] Entities ── banks, wallets, telcos, products, places, amounts, dates
   │             resolved across Urdu script / Roman Urdu / English
   ▼
 [5] Concepts ── canonical words and phrases → language-independent concept nodes
   │
   ▼
 [6] Intent + urgency ── trained classifier over text + concept features
   │                     calibrated confidence
   ▼
 [7] Route ── HANDLE (no LLM) | LLM (compact payload) | HUMAN_PRIORITY
   │
   ▼
 structured result (JSON) ──► application
   │
   └─► [8] Learning loop: human corrections attach new spellings/phrases to the graph
   └─► [9] Insights: concept and intent counts by time and region
```

Each stage is a pure function with a typed input and output, logged with its timing. Any stage can be swapped without touching the others.

### 5.2 Stage specifications

**[0] Ingest and tokenizer**
- One tokenizer for the whole system, used by training, inference, the benchmark and the LLM baseline. Tokenizer differences must never become an experimental variable.
- Split on whitespace and punctuation; keep hashtags, mentions, URLs, numbers with units ("5k", "500rs") and emoji as single tokens.
- Keep character offsets into the original message so the UI can highlight spans.

**[1] Privacy masking**
- Regex plus checksum validation where one exists: CNIC (`\d{5}-?\d{7}-?\d`), Pakistani mobile numbers (`03\d{2}-?\d{7}`, `+92` forms), IBAN (`PK\d{2}[A-Z]{4}\d{16}`), card numbers (Luhn check), email.
- Replace with typed placeholders: `<CNIC_1>`, `<PHONE_1>`. Keep the mapping inside the request only; never log raw values.
- Masked text is what any external LLM ever sees. This is a headline feature for banks.

**[2] Word-level language identification**
- Labels: `UR` (Urdu word in Latin letters, any spelling), `EN` (English word, including inside an Urdu sentence), `OTH` (names, brands, hashtags, mentions, URL pieces, numbers, laughter, emoji residue, placeholders).
- **OTH is a policy, not a language.** Write the policy down (§7.4) before annotating. Expect most disagreement, human and machine, to sit on OTH: names that are also ordinary words, brand names, single letters.
- Layer 1, rules: anything matching number, URL, hashtag, mention, laughter (`hahaha`, `lol`, `lmao`, `hehe`), emoji or placeholder is `OTH`. Deterministic, never sent to a model.
- Layer 2, tagger: a trained token classifier for remaining tokens.
  - Floor model (trains on CPU in minutes): CRF over character n-grams (1 to 4), word shape, length, neighbour tokens, seed-lexicon membership.
  - Upgrade model (needs a GPU for training, runs on CPU): `xlm-roberta-base` token classification, first-subword labelling, with the rule-layer tag as an input marker token. Use only if the floor model is working and a GPU is available.
- Output a label and a probability per token.

**[3] Normalisation (spelling-variant graph)**
- Applies only to tokens tagged `UR`. English tokens get lower-casing and a small English slang map ("plz", "pls" to "please"; "msg" to "message"; "acc", "a/c" to "account").
- Lookup in the pack's variant graph (§6.2). A known variant maps to its cluster's canonical form.
- Unseen token: generate its phonetic key (§6.2.1), find candidate clusters with the same or nearby key, score them, attach to the best cluster above the threshold; otherwise leave it unchanged and flag it as `unknown_variant` for the learning loop.
- Output: normalised token, cluster id, score, and whether it was a lookup or an inference.

**[4] Entity resolution**
- Gazetteer per pack: banks, wallets, telcos, card brands, products, cities and areas, with every known surface form (Urdu script, Roman Urdu spellings, English, abbreviations: "HBL", "habib bank", "حبیب بینک").
- Match with normalised exact match, then character n-gram similarity for near misses; resolve to a canonical entity id.
- Amounts and dates: rules for "500", "5k", "5 hazar", "paanch sau", "kal", "parson", "pichlay hafte". Return values, not just spans.

**[5] Concepts**
- Map canonical words and multiword phrases ("kat gaye", "nahi mila", "block kar do") to concept nodes through `EXPRESSES` edges (§6.1). Phrases are matched longest first.
- The concept set is shared across all languages. This is what makes intent transfer possible.

**[6] Intent and urgency**
- Input features: normalised text, concept set, entities, LID mix ratio.
- Model: fine-tuned multilingual sentence encoder (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` or `xlm-roberta-base`) with a classification head, or a linear model over sentence embeddings plus concept indicators as the fast floor.
- Plus a concept-rule scorer: each intent has a concept signature (e.g. `MONEY_DEBITED + NOT_RECEIVED` → `transfer_failed`). The final score combines classifier and rules; the rules are what let a new language work with zero labelled intents.
- Urgency: `CRITICAL` (fraud or money leaving the account now), `HIGH` (money lost, account blocked), `NORMAL`. Urgency rules are concept-driven and conservative: any fraud concept forces `CRITICAL`.
- Calibrate confidence with temperature scaling on the dev set. Routing depends on calibrated confidence.

**[7] Router**
- `HUMAN_PRIORITY` if urgency is `CRITICAL`, regardless of confidence.
- `HANDLE` if calibrated intent confidence ≥ τ (chosen on dev to hit a target precision, e.g. 95%) and the intent has a templated action.
- `LLM` otherwise, with a compact payload: masked normalised text, top-3 intents with scores, entities, concepts. Never the raw message, never unmasked PII.
- The threshold τ and the action templates are configuration, not code.

**[8] Learning loop**
- Low-confidence and `unknown_variant` cases go to a review queue in the UI.
- A reviewer picks the correct intent or canonical form. That writes graph edges (`VARIANT_OF`, `EXPRESSES`) and a labelled example.
- The next identical or near-identical message is handled by the updated graph without retraining. Retraining the classifier is a batch job, not on the request path.
- On stage: send a new spelling, watch it fail, correct it once, send it again, watch it succeed.

**[9] Insights**
- Aggregate concepts, intents and urgency by hour and by region (when the app supplies one).
- Panel examples: "transfer_failed up 3× today", "top new spellings this week", "share handled without LLM".

---

## 6. Knowledge graph

### 6.1 Schema

| Node type | Key properties | Meaning |
|---|---|---|
| `Surface` | `text`, `pack`, `freq`, `script` | A written form as typed ("kia", "pese", "پیسے") |
| `Canonical` | `text`, `pack`, `lid` | The chosen standard spelling for a cluster |
| `Concept` | `id`, `gloss_en`, `gloss_ur` | Language-independent meaning (`MONEY`, `DEBITED`, `NOT_RECEIVED`, `CARD`, `BLOCK`, `LOST`, `OTP`, `FRAUD_SIGNAL`, `REFUND`, `FEE`, `ACCOUNT`, `FROZEN`, `HUMAN`) |
| `Intent` | `id`, `domain`, `action_template` | A business intent (`transfer_failed`, `card_block`) |
| `Entity` | `id`, `type`, `canonical_name` | A bank, wallet, telco, product, place |
| `Pack` | `id`, `languages`, `scripts`, `version` | A language pack |

| Edge | From → To | Properties |
|---|---|---|
| `VARIANT_OF` | Surface → Canonical | `weight`, `source` (`seed`, `cluster`, `human`), `count` |
| `EXPRESSES` | Canonical or phrase → Concept | `weight`, `source` |
| `SIGNALS` | Concept set → Intent | `weight`; a signature is a set of required and optional concepts |
| `ALIAS_OF` | Surface → Entity | `source` |
| `TRANSLATES` | Canonical (pack A) → Canonical (pack B) | optional; when known |
| `IN_PACK` | Surface/Canonical → Pack | |

Layers, bottom to top: **Surface → Canonical → Concept → Intent**. A language pack only owns the bottom two layers. Concepts and intents are shared. This is the core idea; every design choice should protect it.

### 6.2 Building the variant graph

#### 6.2.1 Phonetic key (per pack, configured in `pack.yaml`)
1. Lower-case; strip repeated letters to at most two ("bhaiiii" → "bhaii").
2. Apply ordered substitutions for the pack, e.g. for Roman Urdu: `aa→a`, `ee→i`, `oo→u`, `ai→e`, `ay→e`, `ey→e`, `w→v`, `z→j` (key only), `q→k`, `kh→k`, `gh→g`, `ph→f`, `sh→s`, `ch→c`, `th→t`, `dh→d`, `bh→b`.
3. Remove interior vowels, keep the first letter: "kiya" → "ky", "pesay" → "ps".
4. The key groups candidates. It is deliberately lossy; the scorer decides.

#### 6.2.2 Edge scoring between two surface forms
`score = w1·key_match + w2·(1 − normalised_edit_distance) + w3·context_cosine + w4·lid_agreement`

- `context_cosine`: cosine of fastText-style embeddings trained on the pack's unlabelled corpus (character n-gram subwords handle unseen spellings).
- `lid_agreement`: both forms predominantly tagged with the same label.
- Weights and the edge threshold are per-pack hyperparameters tuned on a small labelled variant set (§8.3).

#### 6.2.3 Clustering
- Build edges among candidates sharing a key or within key edit distance 1.
- Cluster with connected components on edges above threshold, then split clusters whose internal minimum score falls below a second threshold (prevents chaining "kar" → "kare" → "kari" → "kara" into one cluster when they should stay distinct).
- Canonical form: most frequent surface in the cluster, overridable by the seed lexicon.
- **Homograph guard:** a list of surfaces that must never merge across meanings ("main" I/inside, "se" from, "ke"/"ki"/"ko" particles, "par"/"pr"). Maintained in the pack.

### 6.3 Storage and querying
- Store in **Kuzu** (embedded, Cypher queries, no server) if a teammate is comfortable with it; otherwise **NetworkX** in memory, serialised to JSON per pack. Either must load in under 2 seconds at startup.
- Example queries the API and UI use:
  - surfaces of a canonical: `MATCH (s:Surface)-[:VARIANT_OF]->(c:Canonical {text:'paise'}) RETURN s.text, s.freq`
  - path explanation for a message: Surface → Canonical → Concept → Intent, returned with weights for the UI.
  - intents reachable from a concept set: signature match with required and optional concepts.
  - new surfaces added by humans this week, for the insights panel.

---

## 7. Language packs

### 7.1 Principle
A language is **data plus configuration**. Adding one means writing a pack and running the tuning script. Zero changes to pipeline code. If a new language needs a code change, that change is generalised and every pack benefits.

### 7.2 Pack contents

```
packs/<pack_id>/
  pack.yaml            metadata, scripts, phonetic substitutions, hyperparameters
  seed_lexicon.tsv     surface → canonical → lid (a few hundred high-frequency words)
  homographs.txt       surfaces that must never be merged
  phrases.tsv          canonical phrase → concept id(s)
  gazetteer.tsv        surface → entity id
  numbers.yaml         number words and amount patterns
  corpus/              unlabelled text for embeddings and clustering
  lid_train/           optional token-labelled data
  variant_dev.tsv      small labelled set of variant pairs (same / different) for tuning
```

### 7.3 Hyperparameters tuned per pack (by `tune_pack.py`)

| Parameter | Tuned on | Objective |
|---|---|---|
| Phonetic substitution order (choice among preset rule sets) | `variant_dev.tsv` | F1 of same/different pairs |
| Edge weights `w1..w4`, edge threshold, split threshold | `variant_dev.tsv` | pair F1, then cluster purity |
| Embedding dimension, n-gram range | corpus | pair F1 |
| LID model choice (CRF / encoder) | `lid_train` dev split | macro-F1 |
| Router threshold τ | intent dev set | precision target |

Report the chosen values in `pack.yaml` after tuning, so the pack is reproducible.

### 7.4 Annotation policy (write this first, apply it everywhere)
- `UR`: any Urdu word in Latin letters, in any spelling, including Urdu loanwords from Persian or Arabic.
- `EN`: any English word, including when used inside an Urdu sentence, and common English slang and abbreviations ("plz", "acc").
- `OTH`: personal names, brand and bank names, product names, hashtags, mentions, URLs and URL pieces, numbers and amounts, laughter, emoji and emoticon residue, privacy placeholders.
- Hard cases, decided once and listed with examples: English loanwords fully absorbed into Urdu ("bank", "card", "mobile" → `EN`); single letters ("a", "p", "b" → by context; default `EN` if a word, `OTH` if residue); bank names that are words ("Meezan" → `OTH`).
- Disagreements: two annotators on 20% of the test set; report agreement (Cohen's κ). Tokens with no agreement are marked `IGN` and excluded from scoring, but systems must still label them.

### 7.5 Packs to build

| Pack | Purpose | Status for the hackathon |
|---|---|---|
| `ur-roman-en` (Urdish) | Primary product | Must ship |
| `hi-roman-en` (Hinglish) | Proves the pack mechanism and zero-label intent transfer | Must ship if at all possible; it is the generalisation proof |
| `pa-roman-en` (Roman Punjabi) | Second low-resource proof | Stretch; seed lexicon and a small test only |

The Hinglish pack uses public word-level LID data (COMI-LINGUA, CC BY-SA 4.0) for LID training and evaluation. **Never** report Hinglish results as Roman Urdu.

---

## 8. Data plan

### 8.1 Intents (banking and wallet domain)

| # | Intent id | Example (Urdish) | Default urgency |
|---|---|---|---|
| 1 | `balance_inquiry` | "mera balance kitna hai" | NORMAL |
| 2 | `transfer_failed` | "paisay kat gaye lekin mila nhi" | HIGH |
| 3 | `card_block` | "card gum ho gya hai block kr do" | HIGH |
| 4 | `card_activation_pin` | "naye card ka pin kaise banaon" | NORMAL |
| 5 | `refund_request` | "galat number pe bhej diye wapis chahiye" | HIGH |
| 6 | `fraud_report` | "kisi ne call ki bank se hon otp mang raha tha" | CRITICAL |
| 7 | `unauthorized_transaction` | "maine ye transaction nahi ki" | CRITICAL |
| 8 | `account_blocked` | "account freeze ho gaya kyu" | HIGH |
| 9 | `login_otp_issue` | "otp nai aa raha app me login nahi ho rha" | NORMAL |
| 10 | `bill_payment_issue` | "bijli ka bill pay kiya status pending hai" | NORMAL |
| 11 | `charges_dispute` | "ye 150 rs kis cheez ke kate" | NORMAL |
| 12 | `statement_request` | "pichlay 3 mahine ki statement chahiye" | NORMAL |
| 13 | `complaint_status` | "meri complaint ka kya bana" | NORMAL |
| 14 | `talk_to_human` | "kisi insaan se baat karwao" | NORMAL |
| 15 | `out_of_scope` | anything else | NORMAL |

Each intent gets a concept signature in the graph (§6.1) and a one-line action template for `HANDLE`.

### 8.2 Sources

| Source | Use | Rule |
|---|---|---|
| **Human-written messages by the team and volunteers** (target 300 to 500) | **Test set** and part of training | Each writer writes in their own style; no copying from generators. Record writer id |
| Synthetic messages from an LLM, from intent descriptions | Training only | Labelled `synthetic`; diverse prompts; deduplicated |
| Noise injection over clean messages | Training only | Applies sampled variants from the variant graph, vowel dropping, letter doubling, abbreviations, English swaps, emoji |
| Unlabelled Roman Urdu text (team-collected) | Embeddings, clustering | Record source |
| COMI-LINGUA Hindi-English (CC BY-SA 4.0) | Hinglish pack LID training and evaluation | Cite in README; never report as Roman Urdu |

### 8.3 Small labelled sets for tuning
- `variant_dev.tsv`: 300 pairs of Roman Urdu surfaces labelled same/different. Include hard negatives ("kar"/"kaar", "pe"/"pay").
- LID: 150 to 300 Roman Urdu sentences token-labelled per the policy. Start from rule-and-lexicon pre-labels; humans correct.

### 8.4 Splits and leakage
- Split by **writer** and by **template**, not by random message. A writer's messages are all in one split.
- Remove exact duplicates across splits; then flag near duplicates (word-set Jaccard ≥ 0.9) and either remove them or report results with and without them.
- Synthetic data never enters the test set.

### 8.5 Learning curve
Train the intent model on 250, 500, 1,000 and all available examples. Plot accuracy against data size. This answers "how much data does a new business need" with a number.

---

## 9. Benchmark and evaluation

### 9.1 The frozen benchmark
- `benchmark/v1/items.json`: test messages with the fixed token list per message and gold labels (tokens: `UR`/`EN`/`OTH`/`IGN`; message: intent, urgency, entities).
- `items_sha256` written into `benchmark.json`. The scorer refuses to run if the file changed. Freeze it before any model is tuned on anything resembling it.
- Every system must label exactly the given tokens, in order, copying each token string exactly. A reply that does not is invalid.

### 9.2 The referee (`benchmark/referee.py`)
- Pure Python standard library. Inputs: benchmark file, gold file, prediction file. Output: scores JSON and a markdown table.
- Verifies digests; validates prediction shape; scores; computes intervals.
- Unit-tested with scripted predictions, including invalid ones.

### 9.3 Metrics

| Level | Metric |
|---|---|
| Token LID | Accuracy; macro-F1 over UR/EN/OTH; per-label F1; **OTH precision and recall separately**; UR/EN-only accuracy (words whose gold is UR or EN) |
| Normalisation | Variant-pair F1; cluster purity on a labelled sample |
| Intent | Accuracy; macro-F1; confusion matrix |
| Urgency | **Recall on CRITICAL** (the number that matters most; target as close to 1.0 as possible) and precision |
| Routing | Share `HANDLE`, `LLM`, `HUMAN_PRIORITY`; precision of `HANDLE` decisions |
| Efficiency | Tokens sent to the LLM per 1,000 messages; LLM calls per 1,000; cost per 1,000; p50 and p95 latency for **our pipeline** and the baseline |
| Generalisation | Hinglish pack: LID metrics; intent accuracy with zero Hinglish intent labels |

- 95% confidence intervals by **message-level bootstrap** (1,000 resamples, fixed seed), so tokens from the same message are not treated as independent.
- Paired significance between systems: exact McNemar on the same items.

### 9.4 Baseline: prompted LLM (must be fair)
The comparison only means something if the baseline is run properly.

| Rule | Enforcement |
|---|---|
| Same prompt for every model | One `build_messages()` function imported by the runner; prompt hash stored in every prediction file |
| Same decoding | temperature 0, top_p 1, fixed seed, `max_tokens` from a formula over token count |
| Same reply format | Per-message JSON Schema, strict; one entry per token with fixed index and token string, so the model can only choose labels |
| Same failure rule | One fixed correction turn; still invalid means the item counts as wrong |
| Same reasoning setting | Reasoning off for all models; verify live before the run; confirm with output tokens per word (should cluster tightly across models) |
| Pinned provider | When using a gateway that routes to several providers, pin the provider; record the served provider per request |
| Same input privacy | The baseline receives the masked message, exactly as our router would send it |
| Telemetry | One JSONL row per request: model, provider, prompt tokens, completion tokens, latency, cost, retries |

- Run at least two open-weight models of different families if budget allows; one is enough for the hackathon.
- Run a **preflight probe** first: one item per model, check structured output support, reasoning flag, price. Models that cannot disable reasoning or cannot do structured output are excluded, and the exclusion is recorded with its reason.
- Cost cap in the runner; resumable.

### 9.5 Hypotheses to test (state results either way)
- **H1.** Our pipeline matches or beats the prompted LLM on intent accuracy for this domain while sending far fewer requests to an LLM.
- **H2.** Prompted LLMs over-apply `OTH` (high OTH recall, lower OTH precision); our tagger, trained on the written policy, does not. Report OTH precision and recall, not only accuracy.
- **H3.** Most cost saving comes from **calls avoided**, not from shorter messages, because the fixed prompt overhead dominates per-call tokens. Measure the two effects separately.
- **H4.** The concept-rule scorer gives non-trivial intent accuracy on Hinglish with zero Hinglish intent labels.
- **H5.** Masking PII does not reduce intent accuracy.

### 9.6 Generalisation experiment (the slide that proves "language packs")
1. Build `hi-roman-en` from its seed lexicon, corpus and COMI-LINGUA LID data. No code changes.
2. Write 100 to 200 Hinglish banking messages (human-written) with intent labels for testing only.
3. Evaluate intent with **zero Hinglish intent training examples**: concept rules plus the Urdish-trained classifier.
4. Report: LID macro-F1 on the test split, intent accuracy and CRITICAL recall on the Hinglish test, and the time taken to build the pack.

### 9.7 Results table for the deck (fill from the referee only)

| System | Intent acc [95% CI] | CRITICAL recall | LLM calls / 1k | Cost / 1k msgs | p50 latency |
|---|---|---|---|---|---|
| Prompted LLM (masked input) | | | 1,000 | | |
| Farhang → LLM fallback | | | | | |
| Farhang, Hinglish pack, zero intent labels | | | | | |

---

## 10. API

### 10.1 Endpoint
`POST /v1/understand`

Request:
```json
{
  "text": "assalam o alaikum mere acc se 5k kat gaye easypaisa pe bheje the mila nhi",
  "pack": "ur-roman-en",
  "domain": "banking",
  "region": "Lahore",
  "explain": true
}
```

Response:
```json
{
  "masked_text": "assalam o alaikum mere acc se 5k kat gaye easypaisa pe bheje the mila nhi",
  "normalised_text": "assalam o alaikum mere account se 5000 kat gaye easypaisa par bheje the mila nahi",
  "tokens": [
    {"t": "acc", "lid": "EN", "p": 0.97, "norm": "account"},
    {"t": "5k", "lid": "OTH", "p": 1.0, "rule": "amount", "value": 5000},
    {"t": "nhi", "lid": "UR", "p": 0.99, "norm": "nahi", "cluster": "UR:nahi"}
  ],
  "entities": [{"id": "wallet:easypaisa", "span": [43, 52]}, {"type": "amount", "value": 5000, "currency": "PKR"}],
  "concepts": ["MONEY", "DEBITED", "TRANSFER", "NOT_RECEIVED"],
  "intent": {"id": "transfer_failed", "confidence": 0.94, "alternatives": [["refund_request", 0.04]]},
  "urgency": "HIGH",
  "route": "HANDLE",
  "explanation": [["kat gaye", "DEBITED", 0.92], ["mila nahi", "NOT_RECEIVED", 0.95], ["DEBITED+NOT_RECEIVED", "transfer_failed", 0.9]],
  "timing_ms": {"privacy": 0.2, "lid": 4.1, "normalise": 0.8, "entities": 0.5, "concepts": 0.3, "intent": 9.7, "route": 0.1},
  "pack_version": "ur-roman-en@1.0"
}
```

### 10.2 Other endpoints
- `POST /v1/feedback`: `{message_id, correct_intent?, corrections: [{surface, canonical}]}` → writes graph edges.
- `GET /v1/packs`: installed packs and versions.
- `GET /v1/graph/explain?surface=pese&pack=ur-roman-en`: neighbourhood for the UI.
- `GET /v1/insights?from=&to=&region=`: aggregates.
- `GET /health`.

### 10.3 Latency budget
Whole pipeline under 50 ms p50 on a CPU deployment, excluding any LLM call. Measure and report it.

---

## 11. Interface and demo

### 11.1 One screen, four tabs
1. **Live.** Left: a chat box (sample messages one click away). Right: the pipeline panel showing, per token, its language colour, its normalised form, masked spans, entity chips, the concept path drawn as Surface → Canonical → Concept → Intent, the intent with confidence, the urgency badge, the route and the per-stage timing.
2. **Packs.** Switch `ur-roman-en` ↔ `hi-roman-en`. Same message type, different language, same concepts lighting up.
3. **Benchmark.** The results table (§9.7) and three charts: intent accuracy vs cost per 1,000; OTH precision vs recall; learning curve.
4. **Insights and review.** Concept trends, new spellings, and the review queue for the learning loop.

### 11.2 Visual direction
Restrained, editorial, warm neutrals (paper white, warm grey, one ink colour, one accent for urgency). Generous whitespace, a serif for headings and a clean sans for data, monospace for tokens. No gradients, glows, robot illustrations or chat-bubble clichés. The pipeline panel is the hero; everything else stays quiet.

### 11.3 Demo script (used for the 2-minute video and the live pitch)
1. Type a noisy message with a CNIC in it. Show masking, tagging, normalisation, concepts, intent, route `HANDLE`. (30 s)
2. Type a fraud message ("koi bank se bol raha tha otp batao"). Show `CRITICAL` and `HUMAN_PRIORITY`. (20 s)
3. Type a spelling the system has never seen. It falls to review. Correct it once. Send again. Handled. (30 s)
4. Switch to the Hinglish pack. Same kind of message, zero Hinglish intent labels, correct intent. (20 s)
5. Benchmark tab: three numbers. (20 s)

---

## 12. Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | ML ecosystem |
| API | FastAPI + Uvicorn | Typed, fast, auto docs |
| Tagger (floor) | `sklearn-crfsuite` | CPU training in minutes |
| Tagger (upgrade) | `transformers` + `xlm-roberta-base` | Stronger LID if a GPU is available for training |
| Intent | `sentence-transformers` multilingual MiniLM + scikit-learn head, or fine-tuned encoder | Small, CPU inference |
| Embeddings for variants | `gensim` FastText | Subword vectors for unseen spellings |
| Graph | Kuzu (embedded) or NetworkX | Cypher queries, or zero setup |
| Frontend | Single-page app (React + Vite, or plain HTML + a small JS file served by FastAPI) | Whichever the UI owner ships fastest |
| Graph drawing | Cytoscape.js | Explainable path view |
| Charts | Vega-Lite or a light chart library | Benchmark tab |
| Baseline LLM | Any OpenAI-compatible gateway with structured outputs and per-request usage | Fair, logged baseline |
| Deploy | One container on Hugging Face Spaces, Render or Railway | One link for judges |
| Training compute | Colab or Kaggle GPU for any encoder fine-tuning | Inference stays CPU |

Measurement code (referee, runner, analysis) stays standard-library only, so anyone can re-run the numbers.

---

## 13. Repository layout

```
farhang/
  README.md
  DESIGN.md                     this document
  LICENSE                       MIT for code; data licences listed in README
  pyproject.toml
  farhang/
    pipeline.py                 stage orchestration and timing
    tokenizer.py
    privacy.py
    lid/rules.py  lid/crf.py  lid/encoder.py
    normalise/phonetic.py  normalise/variants.py  normalise/cluster.py
    entities.py
    concepts.py
    intent/classifier.py  intent/rules.py  intent/calibrate.py
    router.py
    graph/store.py  graph/queries.py
    learning.py
    insights.py
    packs.py                    pack loader and validator
  packs/
    ur-roman-en/  hi-roman-en/  pa-roman-en/
  api/
    main.py                     FastAPI app
  web/                          frontend
  data/
    lid/                        LID token-level training data and seed resources
    generate_synthetic.py
    noise.py
    guidelines.md               annotation policy (§7.4)
  benchmark/
    v1/benchmark.json  v1/items.json  v1/gold.json
    referee.py
    run_llm.py                  fair baseline runner with telemetry and cost cap
    probe.py                    preflight checks
    analyse.py                  tables and charts
  scripts/
    build_graph.py  tune_pack.py  train_lid.py  train_intent.py
  tests/
  results/
    scores.json  scores.md  metrics/*.jsonl  figures/
  Dockerfile
```

---

## 14. Build plan (Fri Nov 27, 23:30 PKT → Sat Nov 28, 23:59 PKT)

### 14.1 Roles (adapt to team size; one person can hold two)

| Role | Owns |
|---|---|
| **Engine** | Tokenizer, privacy, LID rules and tagger, phonetic key, variant graph, pack loader |
| **Models** | Intent classifier, concept signatures, calibration, router, learning loop |
| **Data** | Guidelines, intent list, human-written test messages, synthetic and noise data, licences, Hinglish test |
| **Eval** | Frozen benchmark, referee, baseline runner, telemetry, results tables and charts |
| **Product** | API, frontend, deployment, video, deck, README |

### 14.2 Timeline (work in two sleep shifts; nobody stays up the whole night)

| Window (PKT) | Engine | Models | Data | Eval | Product |
|---|---|---|---|---|---|
| Fri 23:30 to 01:30 | Repo, tokenizer, privacy, LID rules | Concept list and intent signatures | Guidelines; intent list; start human-written messages | Benchmark format, referee skeleton | API skeleton returning stub JSON; UI layout |
| 01:30 to 05:00 | Seed lexicon; phonetic key; variant graph v0 | Synthetic + noise generator; intent floor model | Collect human messages from volunteers (WhatsApp form); token-label LID set | Freeze test set and hash; referee tests | Live tab wired to stub |
| 05:00 to 09:00 | Sleep shift A | Sleep shift A | Labelling continues (shift B) | Baseline runner + probe (shift B) | Sleep |
| 09:00 to 13:00 | CRF tagger; clustering + tuning; entities | Intent model trained; calibration; router; feedback endpoint | Hinglish messages; variant dev pairs | **Run baseline LLM**; first scores | Real pipeline wired; graph view |
| 13:00 to 16:00 | Hinglish pack (no code changes) | Learning loop live | Fill gaps; second annotator on 20% | Full results; learning curve; charts | Benchmark and Packs tabs; deploy v1 |
| 16:00 to **19:00 feature freeze** | Bug fixes only | Bug fixes only | README data and licence section | Final scores into README and deck | Insights tab if time; polish |
| 19:00 to 22:30 | Rehearse demo | Rehearse demo | Proofread claims (§3) | Verify every deck number against `scores.json` | Record 2-minute video; finish deck; final deploy |
| 22:30 to 23:59 | Submit: repo, deployment link, video, deck. **Aim to submit by 23:00.** | | | | |

### 14.3 Cut list (cut from the top when behind)
1. Roman Punjabi pack.
2. Insights tab (keep one chart on the Live tab instead).
3. Encoder LID upgrade (ship CRF).
4. Second baseline LLM.
5. Kuzu (use NetworkX).
6. Fancy graph animation (static path is fine).

**Never cut:** frozen human-written test set, referee, one fair LLM baseline, CRITICAL recall, privacy masking, the Hinglish zero-label result (cut only if the Hinglish test set does not exist by 16:00, and then say so), the README disclosures.

---

## 15. Submission checklist

- [ ] Public repository with all source and a clear README.
- [ ] README: one-paragraph summary; architecture diagram; how to run; how to add a language pack; results table copied from `scores.md`; **limitations**; **disclosures** listing every external model, dataset, API and library with licence and version; statement of which data is synthetic.
- [ ] Live deployment link working from a phone on mobile data.
- [ ] Video: at most 2 minutes, follows §11.3, shows the deployed app.
- [ ] Deck: PDF or PPTX, built for 5 minutes (§16).
- [ ] Every number in the deck and video appears in `results/scores.json`.
- [ ] Tests pass; `referee.py` reproduces the table from committed predictions.
- [ ] No secrets in the repo; API keys only via environment variables.

---

## 16. Pitch (5 minutes) and Q&A

### 16.1 Structure
1. **The problem, felt** (40 s): three real-looking customer messages on screen, one with a CNIC, one fraud attempt, one with odd spellings. "This is how Pakistan types to its banks."
2. **Why it breaks** (40 s): misread intent, every message sent to a big model, PII leaving the bank, urgent cases buried.
3. **Farhang** (30 s): one API call before your LLM. The pipeline in one diagram.
4. **Live demo** (2 min): §11.3 steps 1 to 4.
5. **Numbers** (40 s): three figures from §9.7: intent accuracy, CRITICAL recall, LLM calls avoided or cost per 1,000.
6. **Beyond Urdu** (20 s): language packs, the Hinglish zero-label result, next packs.
7. **Close** (10 s): "Every customer's words, understood."

### 16.2 Likely questions, honest answers
- **"Why not just use GPT?"** Large models read Roman Urdu, but sending every message costs money and latency, exposes PII and gives inconsistent results. We handle the routine share locally with measured accuracy and send only the rest, masked.
- **"Is your data real?"** Test set: human-written by N people. Training: partly synthetic, labelled as such. Hinglish LID: COMI-LINGUA public dataset, cited.
- **"How do you add a language?"** A pack: seed lexicon, phonetic rules, unlabelled text, a small tuning set. Show the Hinglish pack and how long it took.
- **"Isn't Hindi the same as Urdu?"** Close in everyday speech, different in vocabulary and script. We report them separately and never mix the numbers.
- **"What happens with a word you've never seen?"** Phonetic key and embeddings attach most unseen spellings; the rest go to review, and one correction fixes it for everyone.
- **"Business model?"** Per-message API pricing for banks, wallets and telcos; on-premise option for banks that cannot send data out.
- **"What if it misses a fraud message?"** Fraud concepts force `CRITICAL` and human routing regardless of confidence; we report CRITICAL recall and every miss we found.

---

## 17. Limitations (state them in the README and when asked)

- Evaluated in one domain (banking and wallets). Other domains need their own intents and test sets.
- Test set is small and written by a limited group of people; it may not cover every regional style of Roman Urdu.
- Part of the training data is synthetic.
- Hinglish results are Hindi-English and are not evidence about Roman Urdu, and the reverse.
- The `OTH` category is a policy choice; agreement with it is partly agreement with our guidelines.
- The LLM baseline uses the models and provider available on the day; prices and accuracy drift with providers and quantisation.
- Public corpora may have been seen by the baseline LLMs during pretraining; that would favour the baseline, not us.
- Normalisation can merge words that should stay distinct; the homograph list reduces but does not remove this.

## 18. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Not enough human-written test messages by morning | Start collection at midnight through a simple form shared with friends and society groups; 300 is enough |
| Encoder training needs a GPU we do not have | CRF and embedding-plus-linear floor models train on CPU; ship those |
| Variant clustering over-merges | Homograph list; split threshold; show merged clusters in the UI and fix by hand |
| Baseline API fails or rate-limits | Probe early; cost cap; resumable runner; run it in the morning, not the evening |
| Deployment breaks near the deadline | Deploy v1 by 16:00; freeze at 19:00; keep a recorded video as the fallback demo |
| Overclaiming on stage | §3 claims policy; one person checks every number against `scores.json` before submission |
| Data quality problems | Validate splits and labels; check for leakage; cite COMI-LINGUA in README |

## 19. After the hackathon (one slide, not built now)
- More packs: Roman Punjabi (Shahmukhi transliteration), Roman Sindhi, Roman Pashto, Arabizi.
- Voice notes: speech recognition into the same pipeline.
- Replies in the customer's own register.
- On-premise deployment for banks.
- A public Roman Urdu code-mixed benchmark released under an open licence.
