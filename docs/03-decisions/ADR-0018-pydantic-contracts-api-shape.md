# ADR-0018: pydantic v2 Contracts; API Response Refinements

**Status:** Accepted

**Context.** Stages, API and UI must agree on shapes, and agents work on them in parallel.

**Decision.**
- All stage contracts are frozen pydantic v2 models (`extra="forbid"`) in `farhang/types.py`. FastAPI uses them natively.
- The API response refines the DESIGN §10.1 sample. It adds `message_id`, `route_reason`, `action`, `llm_payload`, `urgency_reasons`, `review_flags`, `contract_version`, token `span`/`src`/`method`, and concept objects instead of bare ids. Every field in the DESIGN sample remains, with the same meaning.
- `CONTRACT_VERSION` is bumped on any change, and the change is announced in `.agents/handoffs/WP-00.md`.

**Consequences.**
- \+ One type system from stage to HTTP, validated at every boundary.
- − Small pydantic overhead per object (microseconds), measured against the latency budget.
