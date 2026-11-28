from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from farhang.types import (IntentResult, IntentScore, LidTag, ModelBundle, NormToken,
                           RouteDecision, StageTimings, UnderstandResult)


@pytest.fixture
def client(app_config, mini_pack, tmp_path):
    class StubPipeline:
        cfg = app_config.model_copy(update={"paths": app_config.paths.model_copy(update={"results": tmp_path / "results", "state": tmp_path / "state"})})
        packs = {mini_pack.id: mini_pack}
        models = ModelBundle()

        def understand(self, text, pack, *, region=None, explain=False):
            return UnderstandResult(
                message_id="m1", pack_version="xx-mini@0.1", masked_text="hello",
                normalised_text="hello", spans=(),
                tokens=(NormToken(idx=0, text="hello", lid="EN", norm="hello", method="lower"),),
                lid_tags=(LidTag(idx=0, lid="EN", p=1, source="rule"),),
                token_spans=((0, 5),), entities=(), concepts=(),
                intent=IntentResult(top=IntentScore(intent="out_of_scope", confidence=1),
                    alternatives=(), clf_scores={}, rule_scores={}, urgency="NORMAL",
                    urgency_reasons=(), signature_matches=()),
                route=RouteDecision(route="LLM", reason="out_of_scope"),
                timing_ms=StageTimings(**{k: 0 for k in ("ingest", "privacy", "tokenize", "lid", "normalise", "entities", "concepts", "intent", "route", "total")}),
                review_flags=("low_confidence",))
    with TestClient(create_app(tmp_path, StubPipeline())) as c:
        yield c


def test_AT_01_3_empty(client):
    for text in ("", "   "):
        response = client.post("/v1/understand", json={"text": text})
        assert response.status_code == 422
        assert response.json()["error"] == "empty_text"
        assert response.headers["x-request-id"] == response.json()["request_id"]


def test_AT_01_4_length(client):
    response = client.post("/v1/understand", json={"text": "x" * 2001})
    assert response.status_code == 413
    assert response.json()["limit"] == 2000


def test_AT_01_5_pack(client):
    response = client.post("/v1/understand", json={"text": "hello", "pack": "xx"})
    assert response.status_code == 404
    assert response.json()["installed"] == ["xx-mini"]


def test_understand_and_robust_inputs(client):
    for text in ("🙂", "x" * 2000, "سلام hello"):
        response = client.post("/v1/understand", json={"text": text, "pack": "xx-mini"})
        assert response.status_code == 200
        data = response.json()
        assert data["tokens"][0]["span"] == [0, 5]
        assert data["intent"]["id"] == "out_of_scope"
        assert data["explanation"] is None
        assert data["contract_version"] == "1.2"
    assert client.post("/v1/understand", json={"text": "x", "domain": "other"}).json()["error"] == "unsupported_domain"
    assert client.post("/v1/understand", json={"text": 42}).json()["error"] == "validation_error"


def test_AT_18_1_health_and_packs(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["packs"] == ["xx-mini@0.1"]
    assert client.get("/v1/packs").json()["packs"][0]["id"] == "xx-mini"


def test_degraded_startup(tmp_path):
    with TestClient(create_app(tmp_path)) as c:
        assert c.get("/health").status_code == 503
        assert c.get("/v1/packs").json()["error"] == "starting"


def test_review_feedback_and_dismiss(client):
    client.post("/v1/understand", json={"text": "hello", "pack": "xx-mini"})
    assert len(client.get("/v1/review", params={"pack": "xx-mini"}).json()["items"]) == 1

    # empty feedback resolves the item (no corrections, no intent)
    response = client.post("/v1/feedback", json={"message_id": "m1", "reviewer": "r"})
    assert response.status_code == 200
    assert response.json() == {"applied": [], "item_status": "resolved"}
    assert client.get("/v1/review", params={"pack": "xx-mini"}).json()["items"] == []
    assert client.post("/v1/review/m1/dismiss").status_code == 409  # already_closed

    # re-queue and dismiss
    client.post("/v1/understand", json={"text": "hello", "pack": "xx-mini"})
    assert client.post("/v1/review/m1/dismiss").json()["item_status"] == "dismissed"
    assert client.post("/v1/review/missing/dismiss").status_code == 404


def test_graph_insights_and_benchmark(client, monkeypatch):
    from farhang import insights
    monkeypatch.setattr(insights, "load_records", lambda path: [])
    monkeypatch.setattr(insights, "aggregate", lambda records, frm, to, region: {"hourly": [], "top_intents": [], "rising": [], "new_spellings": [], "handled_share": 0.0, "includes_replay": False})
    assert client.get("/v1/graph/explain", params={"surface": "pese", "pack": "xx-mini"}).status_code == 200
    assert client.get("/v1/insights", params={"pack": "xx-mini"}).json()["hourly"] == []
    assert client.get("/v1/benchmark").status_code == 404


def test_errors_never_echo_input(client):
    response = client.post("/v1/understand", json={"text": "secret", "region": "x" * 65})
    assert response.status_code == 422
    assert "secret" not in response.text

