# Lifecycles

State tables (the text equivalent of state machine diagrams). Any transition not listed is **illegal**, and code must reject it.

## L-1: Review item

| From | Event | Guard | To | Side effect |
|---|---|---|---|---|
| (none) | `understand` result offered | confidence < τ or any `unknown_variant` | `open` | enqueue (evict oldest `resolved`/`dismissed`, then oldest `open`, beyond 1,000) |
| `open` | feedback applied | edges persisted OK | `resolved` | overlay lines + optional label |
| `open` | reviewer dismisses | | `dismissed` | none |
| `open` | feedback fails | write error | `open` | none (atomic) |
| `resolved` / `dismissed` | any feedback | | (rejected) | 409 `already_closed` |

## L-2: Benchmark version

| From | Event | Guard | To |
|---|---|---|---|
| (none) | `build_benchmark.py` run | all records human, gold aligned | `built` |
| `built` | owner approves, tag `benchmark-vN` | owner says yes | `frozen` |
| `built` | rebuild | before freeze only | `built` |
| `frozen` | any edit to items/gold | | **illegal** (referee refuses) |
| `frozen` | new version needed | owner approves | new `vN+1` in `built`; `vN` stays `frozen` forever |

## L-3: Language pack

| From | Event | Guard | To |
|---|---|---|---|
| (none) | copied from `_template` | | `draft` |
| `draft` | validate passes | | `valid` |
| `valid` | `tune_pack.py` | ≥ 100 variant pairs | `tuned` (`pack.yaml: tuned: true`) |
| `valid` / `tuned` | `build_graph.py` | | `built` (graph.json present) |
| `built` | service start | loads < 2 s | `installed` |
| any | validate fails | | `draft` (service refuses to start while present) |

## L-4: Work package (agents)

| From | Event | Guard | To | Artifact |
|---|---|---|---|---|
| `available` | agent creates claim file | no existing active claim, dependencies `done` | `claimed` | `.agents/claims/WP.md` |
| `claimed` | first commit on `wp/*` branch | | `in_progress` | |
| `in_progress` | blocker found | | `blocked` | handoff `status: blocked` |
| `blocked` | blocker resolved | | `in_progress` | |
| `in_progress` | DoD met, handoff written | | `review` | handoff `status: review` |
| `review` | integrator merges | tests green on main | `done` | claim `status: released` |
| `review` | integrator rejects | | `in_progress` | review notes in handoff |
| `claimed` / `in_progress` | agent abandons | | `available` | claim `status: released`, reason |

## L-5: Request (per message)

`received → validated → masked → tokenized → tagged → normalised → resolved → conceptualised → classified → routed → responded`. Any failure → `failed` (typed error, vault discarded). No state is persisted except the masked `ResultRecord` and, conditionally, the review item.
