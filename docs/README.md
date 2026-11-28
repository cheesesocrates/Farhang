# Farhang Documentation Index

`DESIGN.md` (repo root) says **what** Farhang is. This folder turns it into buildable, checkable artifacts in standard Software Design & Architecture (SDA) form, and defines **how** humans and AI agents build it in parallel without colliding.

Status: **v1.0, 2026-11-28. Phase 1 (design and contracts). No implementation yet.**

## Reading order

| Order | Document | Audience | Purpose |
|---|---|---|---|
| 1 | [`../AGENTS.md`](../AGENTS.md) | Every agent and human | Binding rules of engagement, git policy |
| 2 | [`00-overview/vision-and-scope.md`](00-overview/vision-and-scope.md) | Everyone | Problem, scope, in/out, success measures |
| 3 | [`00-overview/glossary.md`](00-overview/glossary.md) | Everyone | Every term used in these docs |
| 4 | [`04-rules/dos-and-donts.md`](04-rules/dos-and-donts.md) | Everyone | Hard rules with IDs (R-xx) |
| 5 | [`01-requirements/stakeholders-and-actors.md`](01-requirements/stakeholders-and-actors.md) | Analysts, builders | Who interacts with the system |
| 6 | [`01-requirements/functional-requirements.md`](01-requirements/functional-requirements.md) | Builders | FR-xx, testable statements |
| 7 | [`01-requirements/non-functional-requirements.md`](01-requirements/non-functional-requirements.md) | Builders | NFR-xx, with numbers |
| 8 | [`01-requirements/business-rules.md`](01-requirements/business-rules.md) | Builders | BR-xx, domain rules |
| 9 | [`01-requirements/use-case-model.md`](01-requirements/use-case-model.md) | Everyone | Use case catalogue and relationships (text, no diagrams) |
| 10 | [`01-requirements/extended-use-cases/`](01-requirements/extended-use-cases/) | Builders | Fully dressed UC-01 … UC-18 |
| 11 | [`02-architecture/architecture-overview.md`](02-architecture/architecture-overview.md) | Builders | Context, containers, components, layers, dependency rules |
| 12 | [`02-architecture/domain-model.md`](02-architecture/domain-model.md) | Builders | Domain entities, attributes, relationships (tables) |
| 13 | [`02-architecture/data-contracts.md`](02-architecture/data-contracts.md) | **Every coding agent** | Types and signatures for all stages |
| 14 | [`02-architecture/knowledge-graph.md`](02-architecture/knowledge-graph.md) | Engine, Models | Graph schema, precedence, queries |
| 15 | [`02-architecture/runtime-scenarios.md`](02-architecture/runtime-scenarios.md) | Builders | Step-by-step runtime interactions (text) |
| 16 | [`02-architecture/lifecycles.md`](02-architecture/lifecycles.md) | Builders | State tables for review items, benchmark, packs, WPs |
| 17 | [`02-architecture/deployment-view.md`](02-architecture/deployment-view.md) | Product | How it runs |
| 18 | [`02-architecture/api-specification.md`](02-architecture/api-specification.md) | Product, Models | HTTP contract |
| 19 | [`03-decisions/`](03-decisions/) | Everyone | ADR-0001 … ADR-0022 |
| 20 | [`05-agents/work-packages.md`](05-agents/work-packages.md) | **Every agent** | Parallel lanes, write sets, dependencies |
| 21 | [`05-agents/parallel-execution-protocol.md`](05-agents/parallel-execution-protocol.md) | Every agent | Claims, worktrees, merge order |
| 22 | [`05-agents/git-and-commit-policy.md`](05-agents/git-and-commit-policy.md) | Every agent | Full commit rules, hook |
| 23 | [`05-agents/prompt-templates.md`](05-agents/prompt-templates.md) | Owner | Copy-paste prompts to launch agents |
| 24 | [`06-quality/testing-strategy.md`](06-quality/testing-strategy.md) | Builders | Test levels, fixtures, commands |
| 25 | [`06-quality/traceability-matrix.md`](06-quality/traceability-matrix.md) | Reviewers | FR → UC → module → test |
| 26 | [`06-quality/definition-of-done.md`](06-quality/definition-of-done.md) | Everyone | Done means done |

## Diagrams policy

Documentation is text and tables first. **No use case diagrams. No Mermaid or other diagram-as-code.** Where a picture is genuinely necessary (currently only the pipeline/architecture overview), it is an **Excalidraw** file in [`diagrams/`](diagrams/) (`.excalidraw` source + exported `.png`), referenced from the text. See `diagrams/CONTRACT.md`.

## Folder contracts

Every folder that holds code or data has a `CONTRACT.md`. It states the folder's purpose, its owner, what may and may not go in it, its interfaces and its invariants. **Read it before writing in that folder.**

## Frontends

- `web/`: the no-build UI served by the API inside the container (ADR-0015, WP-P2).
- `frontend/`: the Astro + GSAP + Three.js showcase and console, hosted on Vercel at https://farhang-rust.vercel.app (ADR-0022, WP-P5). See `frontend/CONTRACT.md`.

## ID conventions

| Prefix | Meaning | Defined in |
|---|---|---|
| `FR-xx` | Functional requirement | `01-requirements/functional-requirements.md` |
| `NFR-xx` | Non-functional requirement | `01-requirements/non-functional-requirements.md` |
| `BR-xx` | Business rule | `01-requirements/business-rules.md` |
| `UC-xx` | Use case | `01-requirements/use-case-model.md` |
| `ADR-xxxx` | Architecture decision record | `03-decisions/` |
| `R-xx` | Do/don't rule | `04-rules/dos-and-donts.md` |
| `WP-xx` | Work package | `05-agents/work-packages.md` |
| `T-xx` | Test case family | `06-quality/testing-strategy.md` |

## Changing these documents

`docs/` is owned by the **Integrator** (WP-00) and the owner. Agents propose changes through `.agents/requests/`. A change to a contract (`data-contracts.md`, `api-specification.md`) bumps `CONTRACT_VERSION` in `farhang/types.py` and is announced in `.agents/handoffs/WP-00.md`.
