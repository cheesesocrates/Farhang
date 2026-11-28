"""Stage 7: router (WP-M5, FR-19..22, BR-01, BR-04..06, ADR-0011).

Precedence: CRITICAL -> HUMAN_PRIORITY (regardless of confidence); out_of_scope -> LLM;
calibrated confidence >= tau and a non-empty action template -> HANDLE with the template
filled from entities; otherwise LLM with a compact masked payload (never raw text, never
unmasked PII: the router only ever receives masked normalised text).
"""

from __future__ import annotations

from collections.abc import Sequence

from farhang.types import AppConfig, ConceptHit, EntityMatch, IntentResult, LLMPayload, RouteDecision

__all__ = ["fill_template", "route"]


class _Slots(dict):  # type: ignore[type-arg]
    def __missing__(self, key: str) -> str:
        return {"amount": "the amount", "entity": "the recipient", "date": "the requested period"}.get(key, "")


def _pretty_entity(e: EntityMatch) -> str:
    if e.id:
        name = e.id.split(":", 1)[-1].replace("-", " ").replace("_", " ")
        return name.upper() if len(name) <= 4 else name.title()  # hbl -> HBL, meezan -> Meezan
    return e.surface


def fill_template(template: str, entities: Sequence[EntityMatch]) -> str:
    slots = _Slots()
    for e in entities:
        if e.type == "amount" and "amount" not in slots and isinstance(e.value, (int, float)):
            slots["amount"] = f"{e.currency or 'PKR'} {e.value:,.0f}"
        elif e.type == "date" and "date" not in slots and e.value is not None:
            slots["date"] = str(e.value)
        elif e.type in ("bank", "wallet", "telco", "card_brand", "product") and "entity" not in slots:
            slots["entity"] = _pretty_entity(e)
    return template.format_map(slots)


def _payload(result: IntentResult, text: str, entities: Sequence[EntityMatch],
             concepts: Sequence[ConceptHit], pack_version: str, cfg: AppConfig) -> LLMPayload:
    limit = cfg.max_payload_chars
    truncated = len(text) > limit
    intents = ((result.top.intent, result.top.confidence),) + tuple((a.intent, a.confidence) for a in result.alternatives)
    return LLMPayload(text=text[:limit], truncated=truncated, intents=intents[:3], entities=tuple(entities),
                      concepts=tuple(sorted({c.concept for c in concepts})), pack=pack_version,
                      instructions_ref=cfg.llm_system_prompt_id)


def route(result: IntentResult, normalised_text: str, entities: Sequence[EntityMatch],
          concepts: Sequence[ConceptHit], pack_version: str, cfg: AppConfig) -> RouteDecision:
    if result.urgency == "CRITICAL":
        return RouteDecision(route="HUMAN_PRIORITY", reason="critical")
    top = result.top.intent
    payload = _payload(result, normalised_text, entities, concepts, pack_version, cfg)
    if top == "out_of_scope":
        return RouteDecision(route="LLM", reason="out_of_scope", llm_payload=payload)
    template = cfg.intents[top].action_template if top in cfg.intents else ""
    if not template:
        return RouteDecision(route="LLM", reason="no_template", llm_payload=payload)
    if result.top.confidence >= cfg.tau:
        return RouteDecision(route="HANDLE", reason="confident_template", action=fill_template(template, entities))
    return RouteDecision(route="LLM", reason="low_confidence", llm_payload=payload)
