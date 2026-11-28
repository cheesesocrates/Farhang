"""Read-only graph queries (WP-G1, UC-05, UC-07, FR-23, FR-25).

``explain_surface`` returns the UC-07 neighbourhood JSON (surface -> canonical ->
concepts -> intents, plus candidates for an unknown surface). ``path_for`` assembles the
Surface -> Canonical -> Concept -> Intent explanation steps for one pipeline result.

Nothing here mutates the store or runs clustering (UC-07 Do/Don't, R-34).
"""

from __future__ import annotations

from collections.abc import Sequence

from farhang.normalise.phonetic import phonetic_key
from farhang.types import AppConfig, ExplanationStep, GraphStore, Pack, UnderstandResult

__all__ = ["explain_surface", "path_for"]

_MAX_NODES = 200
_CANDIDATES = 5


def _norm(text: str) -> str:
    return " ".join(str(text).lower().split())


def _edit_sim(a: str, b: str) -> float:
    if a == b:
        return 1.0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return 1.0 - prev[-1] / max(len(a), len(b), 1)


def _score_pair(surface: str, canonical: str, pack: Pack) -> float:
    """DESIGN §6.2.2 with neutral context/LID terms (use the graph's key + edit distance)."""
    w1, w2, w3, w4 = pack.weights
    key_match = (1.0 if phonetic_key(surface, pack.phonetic) == phonetic_key(canonical, pack.phonetic)
                 else 0.0)
    total = (w1 + w2 + w3 + w4) or 1.0
    return (w1 * key_match + w2 * _edit_sim(surface.lower(), canonical.lower())
            + w3 * 0.5 + w4 * 0.5) / total


def _resolve_cluster(store: GraphStore, surface: str) -> tuple[str, float, str] | None:
    """Surface -> ``(cluster_id, weight, source)``; accepts a canonical text or cluster id."""
    hit = store.canonical_of(surface)
    if hit is not None:
        return str(hit[0]), float(hit[1]), str(hit[2])
    key = _norm(surface)
    if not key:
        return None
    canonicals = getattr(store, "canonicals", None)
    if isinstance(canonicals, dict):
        if key in canonicals:
            return key, 1.0, "seed"
        for cluster_id, body in canonicals.items():
            text = body[0] if isinstance(body, (list, tuple)) else body
            if _norm(text) == key:
                return str(cluster_id), 1.0, "seed"
    if ":" in key and key.split(":", 1)[0] in {"UR", "EN", "OTH"}:
        return key, 1.0, "seed"
    return None


def _cluster_text(store: GraphStore, cluster_id: str) -> str:
    canonicals = getattr(store, "canonicals", None)
    if isinstance(canonicals, dict) and cluster_id in canonicals:
        return str(canonicals[cluster_id][0])
    return cluster_id.split(":", 1)[1] if ":" in cluster_id else cluster_id


def _cluster_lid(store: GraphStore, cluster_id: str) -> str:
    canonicals = getattr(store, "canonicals", None)
    if isinstance(canonicals, dict) and cluster_id in canonicals:
        return str(canonicals[cluster_id][1])
    return cluster_id.split(":", 1)[0] if ":" in cluster_id else "UR"


def _candidates(store: GraphStore, surface: str, pack: Pack) -> list[dict]:
    """Top-5 clusters by phonetic key + score (empty when nothing shares the key)."""
    key = phonetic_key(surface, pack.phonetic)
    clusters: list[str] = []
    for cluster_id in store.clusters_by_key(key):
        if cluster_id not in clusters:
            clusters.append(cluster_id)
    scored = [(_cluster_text(store, cid), _score_pair(surface, _cluster_text(store, cid), pack), cid)
              for cid in clusters]
    scored.sort(key=lambda item: (-item[1], item[0]))
    return [{"cluster": cid, "canonical": text, "score": round(score, 4)}
            for text, score, cid in scored[:_CANDIDATES]]


def _concepts_for(store: GraphStore, canonical_text: str) -> list[dict]:
    """Concepts expressed by the canonical itself or by phrases containing its word."""
    text = _norm(canonical_text)
    found: dict[str, dict] = {}
    for concept, weight, source in store.concepts_of(text):
        found.setdefault(concept, {"concept": concept, "weight": weight, "source": source,
                                   "via": text})
    for tokens, phrase in store.phrases():
        if text in tokens and phrase != text:
            for concept, weight, source in store.concepts_of(phrase):
                existing = found.get(concept)
                if existing is None or weight > existing["weight"]:
                    found[concept] = {"concept": concept, "weight": weight, "source": source,
                                      "via": phrase}
    return sorted(found.values(), key=lambda item: (-item["weight"], item["concept"]))


def _intents_for(concepts: list[dict], cfg: AppConfig) -> list[dict]:
    """Intents whose signatures mention a found concept, marked required/optional."""
    found = {item["concept"] for item in concepts}
    out: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for intent_id in sorted(cfg.intents):
        definition = cfg.intents[intent_id]
        for required in definition.signature_required:
            if required & found:
                label = "+".join(sorted(required))
                record = (intent_id, label, "required")
                if record in seen:
                    continue
                seen.add(record)
                out.append({"intent": intent_id, "concept_set": label, "role": "required",
                            "matched": required <= found})
        for concept in sorted(definition.signature_optional & found):
            record = (intent_id, concept, "optional")
            if record in seen:
                continue
            seen.add(record)
            out.append({"intent": intent_id, "concept_set": concept, "role": "optional",
                        "matched": True})
    return out


def _translations_for(store: GraphStore, canonical_text: str) -> list[dict]:
    scans = getattr(store, "translations_of", None)
    links: Sequence[tuple[str, str]] = scans(canonical_text) if callable(scans) else []
    return [{"pack": other_pack, "canonical": other} for other_pack, other in links]


def _cap(payload: dict) -> dict:
    """Trim the neighbourhood to ≤ 200 nodes; set ``truncated`` when anything is cut."""
    total = (1 if payload["canonical"] is not None else 0) + len(payload["surfaces"]) \
        + len(payload["concepts"]) + len(payload["intents"]) + len(payload["translations"])
    truncated = False
    for field in ("intents", "translations", "surfaces", "concepts"):
        if total <= _MAX_NODES:
            break
        excess = total - _MAX_NODES
        items = payload[field]
        keep = max(0, len(items) - excess)
        if keep < len(items):
            payload[field] = items[:keep]
            total -= len(items) - keep
            truncated = True
    if truncated:
        payload["truncated"] = True
    return payload


def explain_surface(store: GraphStore, surface: str, cfg: AppConfig, pack: Pack) -> dict:  # type: ignore[type-arg]
    """UC-07 neighbourhood JSON for a surface or canonical (read-only, capped)."""
    hit = _resolve_cluster(store, surface)
    payload: dict = {  # type: ignore[type-arg]
        "surface": surface,
        "pack": pack.id,
        "phonetic_key": phonetic_key(surface, pack.phonetic),
        "canonical": None,
        "surfaces": [],
        "concepts": [],
        "intents": [],
        "translations": [],
        "candidates": [],
        "truncated": False,
    }
    if hit is None:
        payload["candidates"] = _candidates(store, surface, pack)
        return payload

    cluster_id, _weight, _source = hit
    canonical_text = _cluster_text(store, cluster_id)
    payload["canonical"] = {"cluster": cluster_id, "text": canonical_text,
                            "lid": _cluster_lid(store, cluster_id)}
    surfaces = []
    for member, freq, source in store.surfaces_of(cluster_id):
        member_hit = store.canonical_of(member)
        weight = member_hit[1] if member_hit is not None else 1.0
        surfaces.append({"surface": member, "freq": freq, "source": source,
                         "weight": round(float(weight), 4)})
    payload["surfaces"] = surfaces
    concepts = _concepts_for(store, canonical_text)
    payload["concepts"] = concepts
    payload["intents"] = _intents_for(concepts, cfg)
    payload["translations"] = _translations_for(store, canonical_text)
    return _cap(payload)


def path_for(result: UnderstandResult, cfg: AppConfig) -> list[ExplanationStep]:
    """Surface -> Canonical -> Concept -> Intent steps with weights (FR-23, UC-05)."""
    steps: list[ExplanationStep] = []
    seen: set[tuple[str, str, str]] = set()

    def add(frm: str, to: str, kind: str, weight: float) -> None:
        signature = (frm, to, kind)
        if not frm or not to or signature in seen:
            return
        seen.add(signature)
        steps.append(ExplanationStep(frm=frm, to=to, kind=kind, weight=float(weight)))  # type: ignore[arg-type]

    for token in result.tokens:
        if token.cluster is not None:
            add(token.text, token.norm, "VARIANT_OF", token.score)
    for hit in result.concepts:
        add(hit.phrase, hit.concept, "EXPRESSES", hit.weight)
    for concept_set, intent, weight in result.intent.signature_matches:
        add(concept_set, intent, "SIGNALS", weight)
    return steps
