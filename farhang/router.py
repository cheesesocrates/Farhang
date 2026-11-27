"""STUB (WP-00), owned by WP-M5 after claim. Router (BR-01, ADR-0011)."""

from __future__ import annotations

from collections.abc import Sequence

from farhang.types import AppConfig, ConceptHit, EntityMatch, IntentResult, LLMPayload, RouteDecision


def route(result: IntentResult, normalised_text: str, entities: Sequence[EntityMatch],
          concepts: Sequence[ConceptHit], pack_version: str, cfg: AppConfig) -> RouteDecision:
    """Stub honouring I-5/I-6: CRITICAL -> HUMAN_PRIORITY, otherwise LLM."""
    if result.urgency == "CRITICAL":
        return RouteDecision(route="HUMAN_PRIORITY", reason="critical")
    intents = ((result.top.intent, result.top.confidence),) + tuple((a.intent, a.confidence) for a in result.alternatives)
    payload = LLMPayload(text=normalised_text[: cfg.max_payload_chars],
                         truncated=len(normalised_text) > cfg.max_payload_chars, intents=intents,
                         entities=tuple(entities), concepts=tuple(sorted({c.concept for c in concepts})),
                         pack=pack_version, instructions_ref=cfg.llm_system_prompt_id)
    reason = "out_of_scope" if result.top.intent == "out_of_scope" else "low_confidence"
    return RouteDecision(route="LLM", reason=reason, llm_payload=payload)
