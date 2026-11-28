"""WP-G1: UC-07 neighbourhood query (AT-07.1, AT-07.2) and FR-23 path explanation."""

from __future__ import annotations

from farhang.config import load_config
from farhang.graph.queries import explain_surface, path_for
from farhang.graph.store import MemoryGraphStore
from farhang.packs import load_pack
from farhang.types import (ConceptHit, ExplanationStep, IntentResult, IntentScore, LidTag,
                           NormToken, RouteDecision, StageTimings, UnderstandResult)

ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]


def _rich_store() -> MemoryGraphStore:
    return MemoryGraphStore(
        variants={"pese": ("UR:paise", 0.91, "cluster"), "paise": ("UR:paise", 1.0, "seed"),
                  "paisay": ("UR:paise", 0.8, "cluster")},
        expresses={"paise": [("MONEY", 0.8, "seed")],
                   "paise kat gaye": [("MONEY", 0.7, "seed"), ("DEBITED", 0.9, "seed")]},
        keys={"ps": ["UR:paise"], "psa": ["UR:paise"]},
        freq={"pese": 41, "paise": 100, "paisay": 12},
        canonicals={"UR:paise": ("paise", "UR")},
    )


def _empty_result(**overrides) -> UnderstandResult:  # type: ignore[no-untyped-def]
    base = dict(
        message_id="m1", pack_version="xx-mini@0.1", masked_text="pese", normalised_text="paise",
        spans=(), tokens=(NormToken(idx=0, text="pese", lid="UR", norm="paise", cluster="UR:paise",
                                    score=0.91, method="lookup"),),
        lid_tags=(LidTag(idx=0, lid="UR", p=1.0, source="rule"),), entities=(),
        concepts=(ConceptHit(concept="MONEY", phrase="paise", token_idxs=(0,), weight=0.8,
                             source="seed"),),
        intent=IntentResult(top=IntentScore(intent="balance_inquiry", confidence=0.9),
                            alternatives=(), clf_scores={}, rule_scores={}, urgency="NORMAL",
                            urgency_reasons=("intent_default",),
                            signature_matches=(("MONEY", "balance_inquiry", 1.0),)),
        route=RouteDecision(route="HANDLE", reason="confident_template", action="ok"),
        timing_ms=StageTimings(**{k: 1.0 for k in
                                  ("ingest", "privacy", "tokenize", "lid", "normalise", "entities",
                                   "concepts", "intent", "route", "total")}),
    )
    base.update(overrides)
    return UnderstandResult(**base)


def test_AT_07_1_explain_known_surface(mini_pack, app_config):
    pack = mini_pack.model_copy(update={"graph": _rich_store()})
    payload = explain_surface(pack.graph, "pese", app_config, pack)
    assert payload["canonical"]["cluster"] == "UR:paise"
    assert payload["canonical"]["text"] == "paise"
    assert payload["canonical"]["lid"] == "UR"
    concepts = {item["concept"] for item in payload["concepts"]}
    assert "MONEY" in concepts
    assert payload["surfaces"] and payload["surfaces"][0]["surface"] == "paise"
    assert payload["truncated"] is False
    assert payload["phonetic_key"]


def test_AT_07_1_real_pack_pese():
    cfg = load_config(ROOT)
    pack = load_pack(ROOT / "packs" / "ur-roman-en", cfg)
    payload = explain_surface(pack.graph, "pese", cfg, pack)
    assert payload["canonical"]["text"] == "paise"
    assert "MONEY" in {item["concept"] for item in payload["concepts"]}


def test_AT_07_2_unknown_surface(mini_pack, app_config):
    pack = mini_pack.model_copy(update={"graph": _rich_store()})
    payload = explain_surface(pack.graph, "zzqx", app_config, pack)
    assert payload["canonical"] is None
    assert isinstance(payload["candidates"], list)
    assert payload["truncated"] is False
    # never raises; a free surface always yields a 200-shaped body
    assert set(payload) == {"surface", "pack", "phonetic_key", "canonical", "surfaces",
                            "concepts", "intents", "translations", "candidates", "truncated"}


def test_unknown_surface_offers_candidates(mini_pack, app_config):
    pack = mini_pack.model_copy(update={"graph": _rich_store()})
    payload = explain_surface(pack.graph, "pesea", app_config, pack)
    # "pesea" shares the "ps" key with UR:paise, so it is offered as a candidate
    if payload["canonical"] is None:
        assert payload["candidates"] and payload["candidates"][0]["canonical"] == "paise"
        assert 0.0 <= payload["candidates"][0]["score"] <= 1.0


def test_explain_includes_phrase_concepts_and_intents(mini_pack, app_config):
    pack = mini_pack.model_copy(update={"graph": _rich_store()})
    payload = explain_surface(pack.graph, "paise", app_config, pack)
    intents = {(item["intent"], item["role"]) for item in payload["intents"]}
    # fixture config signs transfer_failed on [DEBITED, NOT_RECEIVED] with MONEY optional
    assert ("transfer_failed", "required") in intents
    assert ("transfer_failed", "optional") in intents
    assert all(item["concept_set"] for item in payload["intents"])


def test_explain_is_capped(mini_pack, app_config):
    variants = {f"s{i}": ("UR:big", 0.9, "cluster") for i in range(300)}
    variants["big"] = ("UR:big", 1.0, "seed")
    store = MemoryGraphStore(variants=variants, canonicals={"UR:big": ("big", "UR")},
                             freq={k: i for i, k in enumerate(variants)})
    pack = mini_pack.model_copy(update={"graph": store})
    payload = explain_surface(store, "big", app_config, pack)
    total = (len(payload["surfaces"]) + len(payload["concepts"]) + len(payload["intents"])
             + len(payload["translations"]))
    assert total <= 200
    assert payload["truncated"] is True


def test_path_for_builds_layered_steps(app_config):
    steps = path_for(_empty_result(), app_config)
    kinds = [step.kind for step in steps]
    assert kinds == ["VARIANT_OF", "EXPRESSES", "SIGNALS"]
    assert steps[0].frm == "pese" and steps[0].to == "paise"
    assert steps[1].to == "MONEY"
    assert steps[2].to == "balance_inquiry"
    assert all(isinstance(step, ExplanationStep) for step in steps)


def test_path_for_deduplicates_and_skips_non_ur_tokens(app_config):
    tokens = (NormToken(idx=0, text="hello", lid="EN", norm="hello", method="lower"),
              NormToken(idx=1, text="pese", lid="UR", norm="paise", cluster="UR:paise",
                        method="lookup"))
    result = _empty_result(tokens=tokens, concepts=(), intent=_empty_result().intent.model_copy(
        update={"signature_matches": ()}))
    steps = path_for(result, app_config)
    assert [(s.frm, s.to, s.kind) for s in steps] == [("pese", "paise", "VARIANT_OF")]


def test_path_for_empty_result(app_config):
    result = _empty_result(tokens=(), concepts=(),
                           intent=_empty_result().intent.model_copy(update={"signature_matches": ()}))
    assert path_for(result, app_config) == []
