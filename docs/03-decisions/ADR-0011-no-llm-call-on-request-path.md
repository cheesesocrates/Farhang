# ADR-0011: Farhang Never Calls an LLM on the Request Path

**Status:** Accepted

**Context.** Farhang is "one call before your LLM" (DESIGN §2). The latency budget excludes LLM calls. Keys and costs belong to the client.

**Decision.** For `route = LLM`, Farhang returns `llm_payload`, and the client application sends it to its own LLM. The only LLM callers in the repository are `benchmark/probe.py` and `benchmark/run_llm.py`. The demo UI may show "payload that would be sent" but never sends it.

**Consequences.**
- \+ No API keys in the product image, deterministic responses, clean cost accounting.
- − The demo shows no LLM-written answer, which is consistent with "Farhang is not a chatbot".
