# Use Case Model

> **No use case diagrams.** This project describes use cases as text only (catalogue and fully dressed extended use cases). If a diagram is truly needed somewhere in these docs, it is drawn in **Excalidraw** and stored in `docs/diagrams/` (see `docs/diagrams/CONTRACT.md`). Mermaid and other diagram-as-code formats are not used.

## 1. Actors to use cases

| Actor | Use cases they initiate |
|---|---|
| Client Application | UC-01, UC-08 |
| Demo User | UC-01, UC-05, UC-07, UC-08, UC-14, UC-15 |
| Reviewer | UC-06, UC-07, UC-15 |
| Pack Author | UC-09, UC-10 |
| Evaluator | UC-11, UC-12, UC-13 |
| Annotator | UC-16 |
| Model Trainer | UC-17 |
| Operator | UC-18 |
| External LLM (secondary) | participates in UC-04 (payload consumer, called by the client), UC-13 |
| Human Support Desk (secondary) | receives UC-03 outcomes |

## 2. Relationships between use cases

| Relationship | Meaning |
|---|---|
| UC-01 **includes** UC-02 | Masking is mandatory in every understanding request |
| UC-03 **extends** UC-01 | Extension point *after urgency assignment*, condition: urgency = CRITICAL |
| UC-04 **extends** UC-01 | Extension point *at routing*, condition: not CRITICAL and (confidence < τ or no template) |
| UC-05 **extends** UC-01 | Extension point *at response building*, condition: `explain = true` or the UI is the caller |
| UC-06 **includes** UC-07 | Reviewing a spelling shows its graph neighbourhood |
| UC-09 **includes** UC-10 | Installing a pack runs tuning (or validates already tuned values) |
| UC-13 **includes** UC-12 | Baseline predictions are always scored by the referee |

## 3. Use case catalogue

| ID | Name | Primary actor | Level | Priority | Stage(s) | Detail |
|---|---|---|---|---|---|---|
| UC-01 | Understand a message | Client Application | User goal | Must | 0–7 | [UC-01](extended-use-cases/UC-01-understand-message.md) |
| UC-02 | Mask private data | (included) | Subfunction | Must | 1 | [UC-02](extended-use-cases/UC-02-mask-private-data.md) |
| UC-03 | Escalate critical message | (extension) | Subfunction | Must | 6–7 | [UC-03](extended-use-cases/UC-03-escalate-critical.md) |
| UC-04 | Fall back to LLM with compact payload | (extension) | Subfunction | Must | 7 | [UC-04](extended-use-cases/UC-04-llm-fallback.md) |
| UC-05 | Inspect pipeline explanation | Demo User | User goal | Must | all | [UC-05](extended-use-cases/UC-05-inspect-explanation.md) |
| UC-06 | Review and correct (learning loop) | Reviewer | User goal | Must | 8 | [UC-06](extended-use-cases/UC-06-review-and-correct.md) |
| UC-07 | Explore graph neighbourhood | Demo User / Reviewer | User goal | Should | graph | [UC-07](extended-use-cases/UC-07-explore-graph.md) |
| UC-08 | Switch language pack | Demo User / Client App | User goal | Must | all | [UC-08](extended-use-cases/UC-08-switch-pack.md) |
| UC-09 | Author and install a language pack | Pack Author | User goal | Must | packs | [UC-09](extended-use-cases/UC-09-author-pack.md) |
| UC-10 | Tune a pack | Pack Author | Subfunction | Should | packs | [UC-10](extended-use-cases/UC-10-tune-pack.md) |
| UC-11 | Freeze the benchmark | Evaluator | User goal | Must | eval | [UC-11](extended-use-cases/UC-11-freeze-benchmark.md) |
| UC-12 | Score a system with the referee | Evaluator | User goal | Must | eval | [UC-12](extended-use-cases/UC-12-score-system.md) |
| UC-13 | Run the fair LLM baseline | Evaluator | User goal | Must | eval | [UC-13](extended-use-cases/UC-13-run-baseline.md) |
| UC-14 | View benchmark results | Demo User | User goal | Must | UI | [UC-14](extended-use-cases/UC-14-view-benchmark.md) |
| UC-15 | View insights | Reviewer / Demo User | User goal | Should | 9 | [UC-15](extended-use-cases/UC-15-view-insights.md) |
| UC-16 | Collect and annotate messages | Annotator | User goal | Must | data | [UC-16](extended-use-cases/UC-16-collect-annotate.md) |
| UC-17 | Train and calibrate models | Model Trainer | User goal | Must | 2, 6 | [UC-17](extended-use-cases/UC-17-train-calibrate.md) |
| UC-18 | Check health and installed packs | Operator | User goal | Must | API | [UC-18](extended-use-cases/UC-18-health-and-packs.md) |

## 4. Template used by every extended use case

Every file in `extended-use-cases/` follows this fully dressed (Cockburn-style) template:

1. **Header**: ID, name, scope, level, primary actor, priority, traces (FR/NFR/BR/DESIGN), owning WPs.
2. **Stakeholders and interests**
3. **Preconditions** and **trigger**
4. **Minimal guarantee** (what holds even on failure) and **success guarantee** (postconditions)
5. **Main success scenario**: numbered steps
6. **Extensions**: `<step><letter>` alternate and failure flows (`*` = can happen at any step)
7. **Special requirements**: NFRs and rules
8. **Do / Don't for implementers**: rule IDs from `04-rules/dos-and-donts.md`
9. **Acceptance tests**: Given/When/Then, each mapped to a test path
10. **Open issues**: each has a default the builder uses until the owner decides
