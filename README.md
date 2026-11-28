# Farhang

Farhang is an inspectable understanding layer for Pakistani banking and wallet support, where customers mix Roman Urdu and English and spell the same word in many ways. It masks recognised personal information, identifies language and spelling variants, extracts meaning and helps route a request. The aim is to make support decisions easier to inspect while limiting what is sent to a language model. Farhang is not a chatbot or a general translator.

This is a draft: the frozen benchmark and final scores are not yet available. The architecture is designed for many languages; evaluation on Roman Urdu–English and Hindi-English remains pending.

## Pipeline

![Farhang architecture](docs/diagrams/farhang-architecture.png)

Ingest preserves offsets; privacy masking precedes tokenization and language identification. The pack's variant graph normalises tokens identified as the pack language, then entity and concept extraction feed intent, urgency and routing. Critical cases are directed to human priority; other cases may receive a configured action or a compact masked payload for an LLM. Review feedback and aggregate insights support inspection. See [the design](DESIGN.md) for the intended behaviour and [API contract](docs/02-architecture/api-specification.md) for interfaces.

## Quickstart

From the repository root, create and activate a virtual environment and install the declared dependencies:

```sh
python -m venv .venv
# Windows Git Bash
source .venv/Scripts/activate
# macOS / Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/` for the interface and `/docs` for interactive API documentation. Startup depends on the configured packs and model artifacts; consult `/health` and the logs if they are unavailable.

Alternatively, with Docker:

```sh
docker build -t farhang:local .
docker run --rm -p 7860:7860 -e PORT=7860 farhang:local
```

Open `http://localhost:7860/` and `/health`. Container state is ephemeral unless persisted; see [deployment notes](deploy/README.md).

## API

| Endpoint | Purpose |
| --- | --- |
| `POST /v1/understand` | Analyse text with a selected pack and optionally explain the result. |
| `GET /v1/packs` | List loaded packs and graph metadata. |
| `GET /v1/graph/explain` | Inspect a surface form in a pack graph. |
| `GET /v1/review` | List review items by pack and status. |
| `POST /v1/feedback` | Apply reviewer corrections. |
| `POST /v1/review/{message_id}/dismiss` | Dismiss a review item. |
| `GET /v1/insights` | Retrieve aggregated insights. |
| `GET /v1/benchmark` | Retrieve scores when available; otherwise returns not found. |
| `GET /health` | Check readiness and loaded artifacts. |

The request and response schemas are documented in the [API specification](docs/02-architecture/api-specification.md).

## Language packs

The repository includes [Roman Urdu–English](packs/ur-roman-en/README.md) and [Hindi-English (Hinglish)](packs/hi-roman-en/README.md) packs. A pack supplies metadata and phonetic rules, a seed lexicon, homograph safeguards, phrases mapped to shared concepts, a gazetteer, number rules and resources for graph construction and tuning. Shared intent signatures map concepts to banking intents. For example, a Hindi-English pack can map a phrase about money being debited but not received to shared concepts, allowing the concept-rule scorer to propose an intent without Hindi-English intent training labels. This is the intended transfer mechanism, not a claim of measured accuracy; the Hindi-English evaluation is pending. Follow [the pack contract](packs/CONTRACT.md) and validate and tune a new pack before use.

## Evaluation

The planned evaluation freezes a human-written, writer-separated benchmark and verifies its integrity before scoring. The referee scores committed predictions and reports uncertainty; a prompted LLM baseline uses masked input, consistent prompts and decoding, recorded failures and telemetry. Hindi-English results must be reported separately. No benchmark results are available in this draft.

| Hypothesis | Question | Result |
| --- | --- | --- |
| H1 | Intent accuracy and calls avoided versus the LLM baseline | Pending referee and baseline |
| H2 | OTH precision and recall compared with the baseline | Pending referee and baseline |
| H3 | Cost effect of avoided calls versus shorter payloads | Pending telemetry |
| H4 | Hindi-English concept-rule intent accuracy without Hindi-English intent labels | Pending Hindi-English benchmark |
| H5 | Intent accuracy with and without masking | Pending ablation |

Report results whether they support the hypotheses or not. The final score schema and values must be checked against `results/scores.json` before publication; see [claims check](presentation/claims-check.md).

## Disclosures and limitations

Training resources include synthetic data, explicitly labelled as such; pack corpora describe their provenance in their own READMEs. The planned benchmark uses volunteer-written messages with fake PII only, never synthetic messages. AI coding assistants were used in development. [Data licences and sources](data/LICENSES.md), model cards under `models/`, and the dependency manifests document available provenance; a complete version-and-licence inventory for every external model, dataset, API and library still needs integrator review before submission. The optional encoder and any external baseline provider must be disclosed if used.

The intended evaluation covers banking and wallets, not other domains. A limited volunteer sample cannot represent every regional style. Hindi-English findings do not establish Roman Urdu performance. `OTH` reflects an annotation policy. Homographs and variant clustering can merge distinct words; privacy masking and fraud detection can miss cases. Baseline performance and prices can change with model and provider, and public corpora may have appeared in pretraining. No benchmark accuracy, privacy guarantee, cost saving or zero-label transfer performance has yet been established.
