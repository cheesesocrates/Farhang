# Architecture Decision Records

Format: Context → Decision → Alternatives considered → Consequences. Status ∈ `Accepted | Proposed | Superseded by ADR-xxxx`.

All ADRs below are **Accepted (2026-11-28)** pending the owner's review. Agents may not add or edit ADRs without the owner's approval (AGENTS §8). To propose one, write `.agents/requests/<timestamp>-<WP>-adr-<slug>.md`.

| ADR | Title | Refines DESIGN |
|---|---|---|
| [0001](ADR-0001-modular-monolith-pipeline.md) | Modular monolith with a pipes-and-filters pipeline | §5.1, §12 |
| [0002](ADR-0002-single-tokenizer-after-masking.md) | One tokenizer, run on masked text, offsets mapped to the original | §5.2 [0] |
| [0003](ADR-0003-lid-before-normalisation.md) | Language ID before normalisation; normalise UR only | §0.4 |
| [0004](ADR-0004-deterministic-rule-layer.md) | Deterministic rule layer for conventions | §0.6 |
| [0005](ADR-0005-crf-floor-lid.md) | CRF floor LID; encoder optional | §5.2 [2] |
| [0006](ADR-0006-graph-storage-networkx.md) | NetworkX + JSON graph behind a GraphStore protocol | §6.3 |
| [0007](ADR-0007-shared-concept-layer.md) | Concepts and intents shared; packs own Surface/Canonical | §6.1 |
| [0008](ADR-0008-language-packs-as-data.md) | Language packs as validated data + config | §7 |
| [0009](ADR-0009-hybrid-intent-scoring.md) | Hybrid intent scoring: calibrated classifier + concept signatures | §5.2 [6] |
| [0010](ADR-0010-calibration-and-tau.md) | Temperature scaling; τ chosen on dev for a precision target | §5.2 [6]–[7] |
| [0011](ADR-0011-no-llm-call-on-request-path.md) | Farhang never calls an LLM on the request path | §5.2 [7] |
| [0012](ADR-0012-privacy-fail-closed.md) | Privacy first, fail closed, request-scoped vault | §5.2 [1] |
| [0013](ADR-0013-frozen-benchmark-stdlib-referee.md) | Digest-frozen benchmark and stdlib-only referee | §9.1–§9.2 |
| [0014](ADR-0014-fair-baseline-protocol.md) | Fair LLM baseline protocol | §9.4 |
| [0015](ADR-0015-static-frontend.md) | Static HTML + vanilla JS frontend served by FastAPI | §11, §12 |
| [0016](ADR-0016-single-container-deploy.md) | Single Docker container on Hugging Face Spaces | §12 |
| [0017](ADR-0017-learning-loop-overlay.md) | Learning loop via append-only overlay, no request-time retraining | §5.2 [8] |
| [0018](ADR-0018-pydantic-contracts-api-shape.md) | pydantic v2 contracts; API response refinements | §10 |
| [0019](ADR-0019-parallel-agent-development.md) | Parallel agent development by exclusive write sets | §14 |
| [0020](ADR-0020-config-over-code.md) | Configuration over code; `config/`, `state/`, `models/` folders | §13 |
| [0021](ADR-0021-diagrams-policy.md) | No use case diagrams; Excalidraw only where needed | n/a |
| [0022](ADR-0022-astro-showcase-frontend.md) | Astro showcase frontend on Vercel, alongside the static `web/` UI | §11, §12 |
