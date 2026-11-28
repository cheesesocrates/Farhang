"""Farhang HTTP application and startup wiring."""
from __future__ import annotations

import json
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from api.schemas import UnderstandRequest
from farhang import config, insights, intent, learning, packs
from farhang.errors import HomographError
from farhang.graph import queries
from farhang.pipeline import Pipeline
from farhang.types import CONTRACT_VERSION, Feedback


class _ApiError(Exception):
    def __init__(self, code: str, status: int, detail: str, **extra):
        self.code, self.status, self.detail, self.extra = code, status, detail, extra


def _error(code, status, detail, **extra):
    raise _ApiError(code, status, detail, **extra)


def _response(result, explain):
    if len(result.tokens) != len(result.lid_tags) or len(result.tokens) != len(result.token_spans):
        raise ValueError("unaligned pipeline output")
    tokens = []
    for token, tag, span in zip(result.tokens, result.lid_tags, result.token_spans):
        item = {"i": token.idx, "t": token.text, "span": span, "lid": tag.lid,
                "p": tag.p, "src": tag.source, "norm": token.norm, "method": token.method}
        if tag.rule is not None:
            item["rule"] = tag.rule
        if token.cluster is not None:
            item.update(cluster=token.cluster, score=token.score)
        tokens.append(item)
    entities = []
    for entity in result.entities:
        item = entity.model_dump(exclude={"token_idxs"}, exclude_none=True)
        item["id"] = entity.id
        entities.append(item)
    return {"message_id": result.message_id, "pack_version": result.pack_version,
            "masked_text": result.masked_text, "normalised_text": result.normalised_text,
            "masked_spans": [{"placeholder": s.placeholder, "type": s.type, "span": [s.start, s.end]} for s in result.spans],
            "tokens": tokens, "entities": entities,
            "concepts": [{"id": c.concept, "phrase": c.phrase, "tokens": c.token_idxs, "weight": c.weight} for c in result.concepts],
            "intent": {"id": result.intent.top.intent, "confidence": result.intent.top.confidence,
                       "alternatives": [(a.intent, a.confidence) for a in result.intent.alternatives]},
            "urgency": result.intent.urgency, "urgency_reasons": result.intent.urgency_reasons,
            "route": result.route.route, "route_reason": result.route.reason,
            "action": result.route.action, "llm_payload": result.route.llm_payload.model_dump(mode="json") if result.route.llm_payload else None,
            "review_flags": result.review_flags,
            "explanation": [(s.frm, s.to, s.kind, s.weight) for s in result.explanation] if explain and result.explanation is not None else None,
            "timing_ms": result.timing_ms.model_dump(), "contract_version": CONTRACT_VERSION}


def create_app(root: Path | None = None, pipeline=None) -> FastAPI:
    root = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    started = time.monotonic()

    @asynccontextmanager
    async def lifespan(app):
        app.state.ready = False
        app.state.queue = learning.ReviewQueue()
        app.state.cfg = None
        app.state.packs = {}
        app.state.models = None
        app.state.pipeline = None
        try:
            if pipeline is not None:
                app.state.cfg = pipeline.cfg
                app.state.packs = pipeline.packs
                app.state.models = pipeline.models
                app.state.pipeline = pipeline
            else:
                cfg = config.load_config(root)
                loaded = packs.load_all(cfg.paths.packs, cfg)
                if not loaded:
                    raise ValueError("no packs")
                models = intent.load_bundle(cfg.paths.models)
                warm = Pipeline(cfg, loaded, models)
                for pack_id in loaded:
                    await run_in_threadpool(warm.understand, "hello", pack_id)
                app.state.cfg, app.state.packs, app.state.models = cfg, loaded, models
                app.state.pipeline = Pipeline(cfg, loaded, models, sink=insights.NullSink())
            app.state.ready = True
        except Exception:
            app.state.ready = False
        yield

    app = FastAPI(lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        request.state.request_id = str(uuid.uuid4())
        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse({"error": "internal", "detail": "Internal error", "request_id": request.state.request_id}, status_code=500)
        response.headers["X-Request-Id"] = request.state.request_id
        return response

    @app.exception_handler(_ApiError)
    async def api_error(request: Request, exc: _ApiError):
        return JSONResponse({"error": exc.code, "detail": exc.detail, "request_id": request.state.request_id, **exc.extra}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse({"error": "validation_error", "detail": "Invalid request", "request_id": request.state.request_id}, status_code=422)

    def ready():
        if not getattr(app.state, "ready", False):
            _error("starting", 503, "Service is not ready")

    def get_pack(pack_id):
        ready()
        if pack_id not in app.state.packs:
            _error("unknown_pack", 404, "Pack is not installed", installed=sorted(app.state.packs))
        return app.state.packs[pack_id]

    def open_item(message_id):
        item = app.state.queue.get(message_id)
        if item is None:
            _error("unknown_message", 404, "Message is not in the review queue")
        if item.status != "open":
            _error("already_closed", 409, "Review item is closed")
        return item

    @app.post("/v1/understand")
    async def understand(body: UnderstandRequest):
        if not body.text.strip():
            _error("empty_text", 422, "Text is empty")
        if len(body.text.strip()) > 2000:
            _error("text_too_long", 413, "Text exceeds the limit", limit=2000)
        if body.domain != "banking":
            _error("unsupported_domain", 422, "Domain is not supported", supported=["banking"])
        get_pack(body.pack)
        result = await run_in_threadpool(app.state.pipeline.understand, body.text, body.pack, region=body.region, explain=body.explain)
        app.state.queue.offer(result)
        return _response(result, body.explain)

    @app.post("/v1/feedback")
    async def feedback(body: Feedback):
        ready()
        item = open_item(body.message_id)
        if body.correct_intent is not None and body.correct_intent not in app.state.cfg.intents:
            _error("validation_error", 422, "Invalid intent")
        try:
            applied = await run_in_threadpool(learning.apply_feedback, body, app.state.queue, app.state.packs, app.state.cfg)
        except HomographError:
            _error("homograph_requires_confirmation", 409, "Homograph requires confirmation")
        except (OSError, NotImplementedError):
            _error("overlay_unavailable", 503, "Overlay is unavailable")
        return {"applied": applied, "item_status": "resolved"}

    @app.get("/v1/review")
    def review(pack: str, status: Literal["open", "resolved", "dismissed"] = "open"):
        get_pack(pack)
        return {"items": app.state.queue.list(pack, status)}

    @app.post("/v1/review/{message_id}/dismiss")
    def dismiss(message_id: str):
        ready()
        open_item(message_id)
        app.state.queue.dismiss(message_id)
        return {"item_status": "dismissed"}

    @app.get("/v1/packs")
    def list_packs():
        ready()
        out = []
        for pk in app.state.packs.values():
            stats = pk.graph.stats()
            out.append({"id": pk.id, "version": pk.version, "languages": pk.languages, "scripts": pk.scripts,
                        "tuned": pk.tuned, "intent_labels": pk.intent_labels,
                        "n_surfaces": stats.get("surfaces", 0), "n_canonicals": stats.get("canonicals", 0)})
        return {"packs": out}

    @app.get("/v1/graph/explain")
    def graph_explain(surface: str, pack: str):
        pk = get_pack(pack)
        return queries.explain_surface(pk.graph, surface, app.state.cfg, pk)

    @app.get("/v1/insights")
    def get_insights(frm: datetime | None = Query(None, alias="from"), to: datetime | None = None,
                     region: str | None = None, pack: str | None = None):
        ready()
        if pack is not None:
            get_pack(pack)
        end = to or datetime.now(timezone.utc)
        start = frm or end - timedelta(hours=24)
        if start.tzinfo is None or end.tzinfo is None or start > end:
            _error("validation_error", 422, "Invalid time range")
        records = insights.load_records(app.state.cfg.paths.state / "insights" / "records.jsonl")
        if pack is not None:
            records = [record for record in records if record.pack == pack]
        result = insights.aggregate(records, start, end, region)
        return {"hourly": [], "top_intents": [], "rising": [], "new_spellings": [],
                "handled_share": 0.0, "includes_replay": False, **result}

    @app.get("/v1/benchmark")
    def benchmark():
        ready()
        directory = app.state.cfg.paths.results
        path = directory / "scores.json"
        if not path.is_file():
            _error("not_found", 404, "Benchmark results are unavailable")
        data = json.loads(path.read_text(encoding="utf-8"))
        data["figures"] = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((directory / "figures").glob("*.json"))}
        return data

    @app.get("/health")
    def health():
        if not getattr(app.state, "ready", False):
            return JSONResponse({"status": "starting"}, status_code=503)
        return {"status": "ok", "packs": [f"{p.id}@{p.version}" for p in app.state.packs.values()],
                "models": app.state.models.meta, "contract_version": CONTRACT_VERSION,
                "git_sha": "unknown", "uptime_s": time.monotonic() - started}

    web = root / "web"
    if (web / "index.html").is_file():
        app.mount("/static", StaticFiles(directory=web), name="static")
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


app = create_app()

