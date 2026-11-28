"""Stage orchestration and timing (Integrator, ADR-0001).

The only module that composes stages. Each stage is a pure function; the pipeline times
each one, asserts contract invariants I-1..I-4 at runtime, and assembles UnderstandResult.
"""

from __future__ import annotations

import time
import uuid
from collections import Counter
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone

from farhang import concepts as concepts_stage
from farhang import entities as entities_stage
from farhang import ingest, intent, lid, normalise, privacy, router, tokenizer
from farhang.errors import ContractError, PackError
from farhang.graph import queries
from farhang.log import get_logger
from farhang.types import (AppConfig, IntentFeatures, Lid, LidTag, ModelBundle, NormToken, Pack,
                           ResultSink, StageTimings, Token, UnderstandResult)

_LOG = get_logger("farhang.pipeline")
_PKT = timezone(timedelta(hours=5))
_LIDS: tuple[Lid, ...] = ("UR", "EN", "OTH")


def _check_invariants(tokens: list[Token], tags: list[LidTag], norm: list[NormToken]) -> None:
    if len(tags) != len(tokens) or any(g.idx != t.idx for g, t in zip(tags, tokens)):
        raise ContractError("I-1: lid tags do not align with tokens")
    if len(norm) != len(tokens) or any(n.idx != t.idx for n, t in zip(norm, tokens)):
        raise ContractError("I-1: normalised tokens do not align with tokens")
    for t, g, n in zip(tokens, tags, norm):
        if n.cluster is not None and n.lid != "UR":
            raise ContractError("I-2: cluster set on non-UR token")
        if n.lid != "UR" and n.method not in ("lower", "slang", "passthrough"):
            raise ContractError("I-3: non-UR token normalised by graph")
        if t.kind == "placeholder" and (g.lid != "OTH" or g.source != "rule"):
            raise ContractError("I-4: placeholder not rule-tagged OTH")


class Pipeline:
    """Runs one message through all stages for a given pack."""

    def __init__(self, cfg: AppConfig, packs: Mapping[str, Pack], models: ModelBundle,
                 sink: ResultSink | None = None) -> None:
        self.cfg = cfg
        self.packs = dict(packs)
        self.models = models
        self.sink = sink

    def understand(self, text: str, pack: str, *, region: str | None = None,
                   explain: bool = False, now: datetime | None = None) -> UnderstandResult:
        if pack not in self.packs:
            raise PackError(f"pack: id: unknown pack {pack!r}")
        pk = self.packs[pack]
        now = now or datetime.now(_PKT)
        message_id = str(uuid.uuid4())
        ms: dict[str, float] = {}
        t_all = time.perf_counter()

        def timed(name: str, fn, *a):  # type: ignore[no-untyped-def]
            t0 = time.perf_counter()
            try:
                return fn(*a)
            except Exception as exc:
                _LOG.error("stage failed", extra={"message_id": message_id, "stage": name,
                                                  "error_type": type(exc).__name__})
                raise
            finally:
                ms[name] = (time.perf_counter() - t0) * 1000.0

        prepared = timed("ingest", ingest.prepare, text)
        masked = timed("privacy", privacy.mask, prepared)
        tokens = timed("tokenize", tokenizer.tokenize, masked.masked_text, masked.offset_map)
        tags = timed("lid", lid.tag, tokens, pk)
        norm = timed("normalise", normalise.normalise, tokens, tags, pk)
        _check_invariants(tokens, tags, norm)
        norm = [n.model_copy(update={"start": t.start, "end": t.end}) for n, t in zip(norm, tokens)]
        ents = timed("entities", entities_stage.resolve, norm, pk, now)
        hits = timed("concepts", concepts_stage.extract, norm, pk, self.cfg)

        normalised_text = " ".join(n.norm for n in norm)
        counts = Counter(g.lid for g in tags)
        n_tok = max(len(tags), 1)
        features = IntentFeatures(normalised_text=normalised_text, concepts=tuple(hits),
                                  entities=tuple(ents),
                                  lid_mix={k: counts.get(k, 0) / n_tok for k in _LIDS}, pack=pk.id)
        ires = timed("intent", intent.predict, features, self.cfg, self.models)
        pack_version = f"{pk.id}@{pk.version}"
        decision = timed("route", router.route, ires, normalised_text, ents, hits, pack_version, self.cfg)
        if ires.urgency == "CRITICAL" and decision.route != "HUMAN_PRIORITY":
            raise ContractError("I-6: CRITICAL not routed to HUMAN_PRIORITY")

        flags: list[str] = []
        if ires.top.confidence < self.cfg.tau and decision.route != "HUMAN_PRIORITY":
            flags.append("low_confidence")
        if any(n.method == "unknown_variant" for n in norm):
            flags.append("unknown_variant")

        ms["total"] = (time.perf_counter() - t_all) * 1000.0
        result = UnderstandResult(
            message_id=message_id, pack_version=pack_version, masked_text=masked.masked_text,
            normalised_text=normalised_text, spans=masked.spans, tokens=tuple(norm),
            lid_tags=tuple(tags), entities=tuple(ents), concepts=tuple(hits), intent=ires,
            route=decision, timing_ms=StageTimings(**{k: round(v, 3) for k, v in ms.items()}),
            review_flags=tuple(flags),  # type: ignore[arg-type]
            token_spans=tuple((t.start, t.end) for t in tokens),
        )
        if explain:
            result = result.model_copy(update={"explanation": tuple(queries.path_for(result, self.cfg))})
        if self.sink is not None:
            try:
                self.sink.write(result, region)
            except Exception as exc:  # noqa: BLE001 - sink failure never fails the request
                _LOG.error("sink failed", extra={"message_id": message_id, "error_type": type(exc).__name__})
        return result
