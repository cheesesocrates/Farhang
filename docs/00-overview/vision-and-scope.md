# Vision and Scope

Source: `DESIGN.md` §1–§4. This document restates the scope in a form that can be checked.

## 1. Vision statement

**For** banks, mobile wallets, telcos and e-commerce businesses running AI customer support in Pakistan,
**who** receive messages typed in code-mixed Roman Urdu and English with no standard spelling,
**Farhang** is a pre-LLM language layer
**that** masks private data, tags every word's language, normalises spelling, extracts entities and concepts, classifies intent and urgency, and decides whether a message needs an LLM, a human or neither,
**unlike** sending every raw message to a general-purpose LLM,
**our product** is measurable, inspectable, privacy-preserving, cheaper per message, and extended to a new language by adding a data pack, not by rewriting code.

## 2. Problem statement

| The problem of | Roman Urdu/English code-mixed customer messages with free spelling |
|---|---|
| affects | businesses deploying AI support, and their customers |
| the impact of which is | misread intent and urgency, high LLM cost per message, inconsistent answers to the same request, escalations to call centres, and PII sent to third-party APIs |
| a successful solution would | understand the routine share of messages locally and consistently, send only masked compact payloads to an LLM when needed, always escalate fraud to humans, and prove all of this with a frozen benchmark |

## 3. Scope

### 3.1 In scope (hackathon release)

| ID | Capability | DESIGN ref |
|---|---|---|
| S-01 | `POST /v1/understand` pipeline: privacy → LID → normalise → entities → concepts → intent + urgency → route | §5, §10 |
| S-02 | Language pack `ur-roman-en` (must ship) | §7.5 |
| S-03 | Language pack `hi-roman-en` with zero Hinglish intent labels (must ship if possible) | §7.5, §9.6 |
| S-04 | Multilingual concept graph with Surface → Canonical → Concept → Intent layers | §6 |
| S-05 | Learning loop: review queue → graph edges, live, no retraining | §5.2 [8] |
| S-06 | Frozen human-written benchmark, stdlib referee, fair LLM baseline | §9 |
| S-07 | Single-screen UI: Live, Packs, Benchmark, Insights/Review tabs | §11 |
| S-08 | One public deployment, README with disclosures, video, deck | §15 |
| S-09 | Domain: banking and mobile wallets, 15 intents | §2.2, §8.1 |

### 3.2 Out of scope (explicitly not built)

- Generating replies to customers (Farhang is not a chatbot).
- General translation.
- Domains other than banking/wallets in the evaluation.
- Voice, Urdu-script-only input as a primary path (Urdu-script surfaces are accepted only in the gazetteer and graph).
- Multi-tenant auth, billing, on-prem packaging (see `DESIGN.md` §19).
- Roman Punjabi pack beyond a seed lexicon (stretch, first item on the cut list).

### 3.3 Cut order when behind schedule

From `DESIGN.md` §14.3: (1) Roman Punjabi, (2) Insights tab, (3) encoder LID, (4) second baseline LLM, (5) Kuzu, (6) graph animation.

**Never cut:** frozen human-written test set, referee, one fair LLM baseline, CRITICAL recall, privacy masking, Hinglish zero-label result (unless its test set does not exist by 16:00, and then we say so), README disclosures.

## 4. Success measures

Every measure is produced by `benchmark/referee.py` or our telemetry. None is assumed.

| Measure | Target (aspiration, not claim) | Reported as |
|---|---|---|
| CRITICAL urgency recall | as close to 1.00 as possible | value + 95% CI |
| Intent accuracy (Urdish test) | ≥ prompted-LLM baseline (H1) | value + 95% CI + McNemar p |
| Share routed `HANDLE` | as high as possible at HANDLE precision ≥ 0.95 | % + precision |
| LLM calls per 1,000 messages | well below 1,000 | count |
| Pipeline latency (CPU, no LLM) | p50 < 50 ms | p50, p95 |
| Hinglish intent accuracy, zero labels | non-trivial (H4) | value + 95% CI |
| PII leaving the system | zero raw values | test assertion |

## 5. Constraints

- Submission: **Sat 2026-11-28, 23:59 PKT**. Feature freeze 19:00 PKT. Final pitch 2026-12-02.
- Code written inside the competition window. Every external model, dataset, API and library is disclosed.
- CPU inference only in deployment. GPU (Colab/Kaggle) only for optional training.
- Measurement code is standard-library Python only.

## 6. Assumptions

- A-01: The team can collect 300–500 human-written messages overnight.
- A-02: An OpenAI-compatible gateway with structured outputs and usage reporting is available for the baseline.
- A-03: Public Hinglish LID data (COMI-LINGUA, CC BY-SA 4.0) is available for the Hinglish pack.
- A-04: Deployment target (Hugging Face Spaces / Render / Railway) accepts a single Docker image under ~2 GB.

If an assumption fails, the owner decides the fallback, guided by `DESIGN.md` §18.
