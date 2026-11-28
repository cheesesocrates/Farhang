"""WP-M6: concurrent appends never interleave (UC-06 AT-06.4)."""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor

from farhang.graph.store import overlay_path
from farhang.learning import ReviewQueue, apply_feedback
from farhang.types import Correction, Feedback

from _support import make_result, state_cfg  # noqa: F401 - pytest fixtures

WORKERS = 20


def test_AT_06_4_concurrent_feedback_writes_valid_lines(make_result, state_cfg, mini_pack):
    queue = ReviewQueue()
    for number in range(WORKERS):
        queue.offer(make_result(message_id=f"m{number}"))

    barrier = threading.Barrier(WORKERS)

    def work(number: int):
        barrier.wait(timeout=10)
        feedback = Feedback(
            message_id=f"m{number}", reviewer=f"r{number}",
            corrections=(Correction(surface=f"pesy{number}", canonical="paise"),),
        )
        return apply_feedback(feedback, queue, {"xx-mini": mini_pack}, state_cfg)

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(work, range(WORKERS)))

    assert all(len(edges) == 1 for edges in results)

    raw = overlay_path(state_cfg, "xx-mini").read_text(encoding="utf-8")
    lines = raw.splitlines()
    assert len(lines) == WORKERS
    assert raw.endswith("\n")

    rows = [json.loads(line) for line in lines]
    assert {row["frm"] for row in rows} == {f"pesy{number}" for number in range(WORKERS)}
    assert all(row["edge"] == "VARIANT_OF" for row in rows)
    assert all(row["to"] == "UR:paise" for row in rows)
    assert all(row["source"] == "human" for row in rows)
    assert all(queue.get(f"m{number}").status == "resolved" for number in range(WORKERS))
