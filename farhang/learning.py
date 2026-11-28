"""Learning loop: review queue, human corrections and the append-only overlay.

A correction is written as one ``OverlayEdge`` JSON line per new edge, under a process
lock and an OS file lock, then applied to the live in-memory graph immediately
(UC-06, ADR-0017, BR-11, BR-12). Seed files are never touched (R-35); only humans persist
edges. Classifier retraining is a batch job, never part of a request.
"""

from __future__ import annotations

import json
import os
import threading
from collections import OrderedDict
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from farhang.errors import HomographError, PackError
from farhang.graph.store import overlay_path
from farhang.log import get_logger
from farhang.types import (AppConfig, Correction, Feedback, OverlayEdge, Pack, ReviewItem,
                           UnderstandResult)

__all__ = ["Correction", "Feedback", "ReviewItem", "ReviewQueue", "apply_feedback"]

_LOG = get_logger("farhang.learning")
_PKT = timezone(timedelta(hours=5))
_CLUSTER_LIDS = frozenset({"UR", "EN", "OTH"})


# --------------------------------------------------------------------- file locking
if os.name == "nt":  # pragma: no cover - exercised on Windows CI
    import msvcrt

    def _lock_fd(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_LOCK, 1)

    def _unlock_fd(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _lock_fd(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_EX)

    def _unlock_fd(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)


_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _process_lock(path: Path) -> threading.Lock:
    """One process-wide lock per file so threads never interleave their appends."""
    key = str(Path(path).resolve())
    with _LOCKS_GUARD:
        lock = _LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _LOCKS[key] = lock
        return lock


def _append_lines(path: Path, rows: list[dict[str, Any]]) -> None:
    """Append JSON rows under a process + OS file lock and fsync.

    The payload is written with a single unbuffered write so concurrent appenders see
    whole lines only. Any OSError propagates and the caller must not touch the graph.
    """
    if not rows:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(
        json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows
    ).encode("utf-8")
    with _process_lock(target):
        with target.open("ab", buffering=0) as handle:
            fd = handle.fileno()
            _lock_fd(fd)
            try:
                handle.write(payload)
                os.fsync(fd)
            finally:
                _unlock_fd(fd)


def _norm(text: str) -> str:
    """Lower-case and collapse internal whitespace (matches the graph store keys)."""
    return " ".join(str(text).lower().split())


# ----------------------------------------------------------------------- review queue
class ReviewQueue:
    """In-memory, capped (1000), thread-safe queue of low-confidence and unknown items."""

    def __init__(self, cap: int = 1000) -> None:
        self._items: OrderedDict[str, ReviewItem] = OrderedDict()
        self._lock = threading.Lock()
        self._cap = cap

    def offer(self, result: UnderstandResult) -> bool:
        """Queue a result that carries a review flag; return whether it was queued."""
        if not result.review_flags:
            return False
        flagged = tuple(t for t in result.tokens if t.method == "unknown_variant")
        item = ReviewItem(
            message_id=result.message_id,
            pack=result.pack_version.split("@", 1)[0],
            masked_text=result.masked_text,
            normalised_text=result.normalised_text,
            flagged_tokens=flagged,
            top3=(result.intent.top, *result.intent.alternatives),
            status="open",
            created_at=datetime.now(_PKT),
        )
        with self._lock:
            self._items[item.message_id] = item
            self._items.move_to_end(item.message_id)
            while len(self._items) > self._cap:
                self._items.popitem(last=False)
        return True

    def list(self, pack: str, status: str = "open") -> list[ReviewItem]:
        """Items for a pack with the given status, oldest first."""
        with self._lock:
            return [i for i in self._items.values() if i.pack == pack and i.status == status]

    def get(self, message_id: str) -> ReviewItem | None:
        """One item by message id, or ``None`` when it was never queued or was evicted."""
        with self._lock:
            return self._items.get(message_id)

    def set_status(self, message_id: str, status: str) -> ReviewItem | None:
        """Update an item's status; returns the updated item or ``None`` if unknown."""
        with self._lock:
            item = self._items.get(message_id)
            if item is None:
                return None
            item = item.model_copy(update={"status": status})
            self._items[message_id] = item
            return item

    def dismiss(self, message_id: str) -> ReviewItem | None:
        """Mark an item dismissed (v1.1)."""
        return self.set_status(message_id, "dismissed")


# --------------------------------------------------------------------- overlay edges
def _is_cluster_id(value: str) -> bool:
    head, sep, tail = value.partition(":")
    return bool(sep and tail and head in _CLUSTER_LIDS)


def _target_cluster(correction: Correction, pack: Pack) -> tuple[str, bool]:
    """Resolve a correction's canonical to a cluster id.

    Returns ``(cluster_id, created)``. An unknown canonical is rejected unless
    ``create_canonical`` is set, in which case a new ``UR:<canonical>`` cluster is made.
    """
    canonical = correction.canonical.strip()
    if not canonical:
        raise ValueError("learning: correction: empty canonical")
    if _is_cluster_id(canonical):
        if not correction.create_canonical and not pack.graph.surfaces_of(canonical):
            raise PackError("learning: canonical: unknown cluster")
        return canonical, False
    found = pack.graph.canonical_of(canonical)
    if found is not None:
        return found[0], False
    if not correction.create_canonical:
        raise PackError("learning: canonical: not in pack")
    return f"UR:{_norm(canonical)}", True


def _edges_for(
    correction: Correction, pack: Pack, reviewer: str, message_id: str, now: datetime
) -> list[OverlayEdge]:
    surface = correction.surface.strip()
    if not surface:
        raise ValueError("learning: correction: empty surface")

    if correction.lid is not None:
        return [
            OverlayEdge(
                ts=now, pack=pack.id, edge="LID_OVERRIDE", frm=surface, to=correction.lid,
                reviewer=reviewer, message_id=message_id,
            )
        ]

    if _norm(surface) in pack.homographs and not correction.confirm_homograph:
        raise HomographError("learning: correction: homograph requires confirmation")

    target, created = _target_cluster(correction, pack)
    canonical = correction.canonical.strip()

    pairs: list[tuple[str, str]] = []
    if created:
        pairs.append((canonical, target))
    if not (created and _norm(surface) == _norm(canonical)):
        pairs.append((surface, target))

    return [
        OverlayEdge(
            ts=now, pack=pack.id, edge="VARIANT_OF", frm=frm, to=to,
            reviewer=reviewer, message_id=message_id,
        )
        for frm, to in pairs
    ]


def apply_feedback(
    fb: Feedback, queue: ReviewQueue, packs: Mapping[str, Pack], cfg: AppConfig
) -> list[OverlayEdge]:
    """Persist a reviewer's corrections, apply them in memory, and resolve the item.

    Raises ``HomographError`` when a variant edge targets a homograph without explicit
    confirmation, ``PackError`` for an unknown pack or canonical, and ``OSError`` when
    the overlay cannot be written (the in-memory graph is then left unchanged).
    """
    item = queue.get(fb.message_id)
    if item is None:
        raise ValueError("learning: message_id: unknown")
    pack = packs.get(item.pack)
    if pack is None:
        raise PackError(f"learning: pack: unknown pack {item.pack!r}")
    if fb.correct_intent is not None and fb.correct_intent not in cfg.intents:
        raise ValueError("learning: intent: unknown intent")

    now = datetime.now(_PKT)
    edges: list[OverlayEdge] = []
    for correction in fb.corrections:
        edges.extend(_edges_for(correction, pack, fb.reviewer, item.message_id, now))

    _append_lines(overlay_path(cfg, item.pack), [edge.model_dump(mode="json") for edge in edges])

    for edge in edges:
        pack.graph.add_edge(edge)

    if fb.correct_intent is not None:
        _append_lines(
            cfg.paths.state / "labels" / f"{item.pack}.jsonl",
            [{
                "message_id": item.message_id,
                "masked_normalised_text": item.normalised_text,
                "intent": fb.correct_intent,
                "source": "human",
            }],
        )

    queue.set_status(fb.message_id, "resolved")
    _LOG.info("feedback applied", extra={"message_id": item.message_id, "pack": item.pack})
    return edges
