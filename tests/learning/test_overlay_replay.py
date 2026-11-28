"""WP-M6: the overlay survives a restart and wins over seed edges (UC-06 AT-06.3,
ADR-0017, BR-11)."""

from __future__ import annotations

from farhang.graph.store import load_store, overlay_path, write_graph_json
from farhang.learning import ReviewQueue, apply_feedback
from farhang.types import Correction, Feedback

from _support import make_result, state_cfg  # noqa: F401 - pytest fixtures


def _write_graph(path) -> None:
    write_graph_json(
        path,
        {
            "surfaces": {"paise": {"freq": 10}, "pesy": {"freq": 1}},
            "canonicals": {"UR:paise": {"text": "paise", "lid": "UR"}},
            "keys": {"ps": ["UR:paise"]},
            "variant_of": [["paise", "UR:paise", 1.0, "seed"]],
            "expresses": [["paise", "MONEY", 0.8, "seed"]],
        },
    )


def test_AT_06_3_human_edge_is_replayed_after_restart(
    make_result, state_cfg, mini_pack, tmp_path
):
    graph_json = tmp_path / "graph.json"
    _write_graph(graph_json)
    store = load_store(graph_json)
    pack = mini_pack.model_copy(update={"graph": store})
    assert pack.graph.canonical_of("pesy") is None

    queue = ReviewQueue()
    queue.offer(make_result())
    apply_feedback(
        Feedback(
            message_id="m1", reviewer="rev",
            corrections=(Correction(surface="pesy", canonical="paise"),),
        ),
        queue, {"xx-mini": pack}, state_cfg,
    )

    overlay = overlay_path(state_cfg, "xx-mini")
    assert overlay.exists()

    reloaded = load_store(graph_json, overlay)
    assert reloaded.canonical_of("pesy") == ("UR:paise", 1.0, "human")
    assert reloaded.concepts_of("paise") == [("MONEY", 0.8, "seed")]
