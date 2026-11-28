"""Fixtures and helpers for the WP-M6 learning-loop tests.

Kept out of ``conftest.py`` on purpose: a per-directory ``conftest`` would shadow the
top-level ``tests/conftest.py`` that other areas import (``from conftest import CANARIES``).
"""

from __future__ import annotations

import pytest

from farhang.types import (AppConfig, IntentResult, IntentScore, LidTag, NormToken,
                           RouteDecision, StageTimings, UnderstandResult)


@pytest.fixture()
def state_cfg(app_config: AppConfig, tmp_path) -> AppConfig:
    """App config whose runtime state directory points at a temp folder."""
    state = tmp_path / "state"
    return app_config.model_copy(
        update={"paths": app_config.paths.model_copy(update={"state": state})}
    )


@pytest.fixture()
def make_result():
    """Build a minimal, contract-valid UnderstandResult for queue tests."""

    def _make(
        message_id: str = "m1",
        *,
        pack_version: str = "xx-mini@0.1",
        flags: tuple[str, ...] = ("unknown_variant",),
        surface: str = "pesy",
        method: str = "unknown_variant",
        normalised_text: str = "pesy nahi",
        confidence: float = 0.4,
    ) -> UnderstandResult:
        tokens = (
            NormToken(idx=0, text=surface, lid="UR", norm=surface, score=0.0, method=method),
            NormToken(idx=1, text="nahi", lid="UR", norm="nahi", cluster="UR:nahi", score=1.0,
                      method="lookup"),
        )
        tags = (
            LidTag(idx=0, lid="UR", p=1.0, source="override"),
            LidTag(idx=1, lid="UR", p=1.0, source="override"),
        )
        intent = IntentResult(
            top=IntentScore(intent="out_of_scope", confidence=confidence),
            alternatives=(IntentScore(intent="transfer_failed", confidence=confidence / 2),),
            clf_scores={}, rule_scores={}, urgency="NORMAL", urgency_reasons=(),
            signature_matches=(),
        )
        timings = StageTimings(**{
            name: 0.0 for name in (
                "ingest", "privacy", "tokenize", "lid", "normalise", "entities",
                "concepts", "intent", "route", "total",
            )
        })
        return UnderstandResult(
            message_id=message_id, pack_version=pack_version, masked_text="pesy nahi",
            normalised_text=normalised_text, spans=(), tokens=tokens, lid_tags=tags,
            token_spans=((0, 4), (5, 9)), entities=(), concepts=(), intent=intent,
            route=RouteDecision(route="LLM", reason="low_confidence"), timing_ms=timings,
            review_flags=flags,  # type: ignore[arg-type]
        )

    return _make
