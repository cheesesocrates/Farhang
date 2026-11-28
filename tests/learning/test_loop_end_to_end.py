"""WP-M6: feedback writes the overlay, applies it in memory and fixes the next lookup
(UC-06 AT-06.2, ADR-0017)."""

from __future__ import annotations

import json

import pytest

from farhang.errors import PackError
from farhang.graph.store import overlay_path
from farhang.learning import ReviewQueue, apply_feedback
from farhang.normalise import normalise
from farhang.types import Correction, Feedback, LidTag, Token

from _support import make_result, state_cfg  # noqa: F401 - pytest fixtures


def _pesy_token():
    return (
        [Token(idx=0, text="pesy", start=0, end=4, kind="word")],
        [LidTag(idx=0, lid="UR", p=1.0, source="override")],
    )


def _read_lines(path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_AT_06_2_feedback_attaches_surface_and_next_lookup_succeeds(
    make_result, state_cfg, mini_pack
):
    queue = ReviewQueue()
    queue.offer(make_result())
    tokens, tags = _pesy_token()
    assert normalise(tokens, tags, mini_pack)[0].method == "unknown_variant"

    feedback = Feedback(
        message_id="m1", reviewer="rev",
        corrections=(Correction(surface="pesy", canonical="paise"),),
    )
    edges = apply_feedback(feedback, queue, {"xx-mini": mini_pack}, state_cfg)

    assert len(edges) == 1
    assert edges[0].edge == "VARIANT_OF" and edges[0].source == "human"

    rows = _read_lines(overlay_path(state_cfg, "xx-mini"))
    assert len(rows) == 1
    row = rows[0]
    assert row["edge"] == "VARIANT_OF"
    assert row["frm"] == "pesy"
    assert row["to"] == "UR:paise"
    assert row["source"] == "human"
    assert row["reviewer"] == "rev"
    assert row["pack"] == "xx-mini"
    assert row["message_id"] == "m1"
    assert "ts" in row

    assert mini_pack.graph.canonical_of("pesy") == ("UR:paise", 1.0, "human")

    after = normalise(tokens, tags, mini_pack)[0]
    assert after.method == "lookup"
    assert after.cluster == "UR:paise"
    assert after.norm == "paise"

    item = queue.get("m1")
    assert item is not None and item.status == "resolved"


def test_feedback_records_corrected_intent_as_masked_label(make_result, state_cfg, mini_pack):
    queue = ReviewQueue()
    queue.offer(make_result(normalised_text="pesy nahi"))

    apply_feedback(
        Feedback(message_id="m1", reviewer="rev", correct_intent="transfer_failed"),
        queue, {"xx-mini": mini_pack}, state_cfg,
    )

    labels = state_cfg.paths.state / "labels" / "xx-mini.jsonl"
    rows = _read_lines(labels)
    assert len(rows) == 1
    assert rows[0] == {
        "message_id": "m1",
        "masked_normalised_text": "pesy nahi",
        "intent": "transfer_failed",
        "source": "human",
    }
    assert queue.get("m1").status == "resolved"


def test_feedback_without_changes_resolves_without_touching_the_overlay(
    make_result, state_cfg, mini_pack
):
    queue = ReviewQueue()
    queue.offer(make_result())

    edges = apply_feedback(
        Feedback(message_id="m1", reviewer="rev"), queue, {"xx-mini": mini_pack}, state_cfg
    )

    assert edges == []
    assert not overlay_path(state_cfg, "xx-mini").exists()
    assert queue.get("m1").status == "resolved"


def test_feedback_create_canonical_adds_canonical_and_surface_edges(
    make_result, state_cfg, mini_pack
):
    queue = ReviewQueue()
    queue.offer(make_result())

    edges = apply_feedback(
        Feedback(
            message_id="m1", reviewer="rev",
            corrections=(Correction(surface="pesy", canonical="paisey", create_canonical=True),),
        ),
        queue, {"xx-mini": mini_pack}, state_cfg,
    )

    assert [edge.frm for edge in edges] == ["paisey", "pesy"]
    assert {edge.to for edge in edges} == {"UR:paisey"}
    assert mini_pack.graph.canonical_of("paisey")[0] == "UR:paisey"
    assert mini_pack.graph.canonical_of("pesy")[0] == "UR:paisey"


def test_feedback_rejects_unknown_canonical_without_creating_it(
    make_result, state_cfg, mini_pack
):
    queue = ReviewQueue()
    queue.offer(make_result())

    with pytest.raises(PackError):
        apply_feedback(
            Feedback(
                message_id="m1", reviewer="rev",
                corrections=(Correction(surface="pesy", canonical="nowhere"),),
            ),
            queue, {"xx-mini": mini_pack}, state_cfg,
        )

    assert not overlay_path(state_cfg, "xx-mini").exists()
    assert mini_pack.graph.canonical_of("pesy") is None
    assert queue.get("m1").status == "open"


def test_feedback_rejects_unknown_message_and_intent(make_result, state_cfg, mini_pack):
    queue = ReviewQueue()
    with pytest.raises(ValueError):
        apply_feedback(Feedback(message_id="missing", reviewer="rev"), queue,
                       {"xx-mini": mini_pack}, state_cfg)

    queue.offer(make_result())
    with pytest.raises(ValueError):
        apply_feedback(Feedback(message_id="m1", reviewer="rev", correct_intent="nope"),
                       queue, {"xx-mini": mini_pack}, state_cfg)
    assert queue.get("m1").status == "open"
