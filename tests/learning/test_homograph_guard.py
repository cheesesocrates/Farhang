"""WP-M6: homographs never get variant edges without explicit confirmation (UC-06
AT-06.5, BR-12)."""

from __future__ import annotations

import pytest

from farhang.errors import HomographError
from farhang.graph.store import overlay_path
from farhang.learning import ReviewQueue, apply_feedback
from farhang.types import Correction, Feedback

from _support import make_result, state_cfg  # noqa: F401 - pytest fixtures


def _apply(make_result, state_cfg, mini_pack, correction: Correction):
    queue = ReviewQueue()
    queue.offer(make_result())
    return queue, apply_feedback(
        Feedback(message_id="m1", reviewer="rev", corrections=(correction,)),
        queue, {"xx-mini": mini_pack}, state_cfg,
    )


def test_AT_06_5_homograph_rejected_without_confirmation(
    make_result, state_cfg, mini_pack
):
    with pytest.raises(HomographError):
        _apply(
            make_result, state_cfg, mini_pack,
            Correction(surface="main", canonical="paise"),
        )

    assert not overlay_path(state_cfg, "xx-mini").exists()
    assert mini_pack.graph.canonical_of("main") is None


def test_AT_06_5_homograph_case_insensitive(make_result, state_cfg, mini_pack):
    with pytest.raises(HomographError):
        _apply(
            make_result, state_cfg, mini_pack,
            Correction(surface="MAIN", canonical="paise"),
        )


def test_AT_06_5_homograph_applied_with_confirmation(make_result, state_cfg, mini_pack):
    queue, edges = _apply(
        make_result, state_cfg, mini_pack,
        Correction(surface="main", canonical="main", create_canonical=True,
                   confirm_homograph=True),
    )

    assert len(edges) == 1
    assert edges[0].to == "UR:main"
    assert mini_pack.graph.canonical_of("main")[0] == "UR:main"
    assert queue.get("m1").status == "resolved"


def test_homograph_lid_override_needs_no_confirmation(make_result, state_cfg, mini_pack):
    _queue, edges = _apply(
        make_result, state_cfg, mini_pack,
        Correction(surface="main", canonical="main", lid="EN"),
    )

    assert len(edges) == 1
    assert edges[0].edge == "LID_OVERRIDE" and edges[0].to == "EN"
    assert mini_pack.graph.lid_override("main") == "EN"
