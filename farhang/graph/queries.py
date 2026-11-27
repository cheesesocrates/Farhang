"""STUB (WP-00), owned by WP-G1 after claim. Graph queries."""

from __future__ import annotations

from farhang.types import AppConfig, ExplanationStep, GraphStore, Pack, UnderstandResult


def explain_surface(store: GraphStore, surface: str, cfg: AppConfig, pack: Pack) -> dict:  # type: ignore[type-arg]
    hit = store.canonical_of(surface)
    return {"surface": surface, "pack": pack.id, "canonical": hit[0] if hit else None}


def path_for(result: UnderstandResult, cfg: AppConfig) -> list[ExplanationStep]:
    steps = [ExplanationStep(frm=t.text, to=t.cluster, kind="VARIANT_OF", weight=t.score)
             for t in result.tokens if t.cluster]
    steps += [ExplanationStep(frm=c.phrase, to=c.concept, kind="EXPRESSES", weight=c.weight)
              for c in result.concepts]
    steps += [ExplanationStep(frm="+".join(sorted(cs.split("+"))) if cs else cs, to=i, kind="SIGNALS", weight=w)
              for cs, i, w in result.intent.signature_matches]
    return steps
