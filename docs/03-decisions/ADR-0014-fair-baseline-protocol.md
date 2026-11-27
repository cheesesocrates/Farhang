# ADR-0014: Fair LLM Baseline Protocol

**Status:** Accepted

**Context.** "The comparison only means something if the baseline is run properly" (DESIGN §9.4).

**Decision.** Implement DESIGN §9.4 exactly:
- One `build_messages()` in `benchmark/prompt.py`. The prompt SHA-256 is stored on every prediction line.
- Temperature 0, top_p 1, seed 20261128, `max_tokens = 64 + 12 × n_tokens`.
- Strict per-message JSON Schema with fixed-length label arrays and token echo.
- One fixed correction turn. Still invalid means wrong.
- Reasoning off, verified by the probe (output tokens per word must cluster).
- Provider pinned where possible, served provider recorded per request.
- Masked input identical to what Farhang's router would send.
- JSONL telemetry, cost cap, resumable checkpoints.
- Transport failures after 5 backoff attempts are invalid and reported separately.
- Runs need the owner's budget approval (`--i-have-owner-approval` + `--cap-usd`).

**Consequences.**
- \+ A defensible comparison.
- − Some models are excluded, each recorded with its reason.
