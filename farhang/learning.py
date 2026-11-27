"""STUB (WP-00), owned by WP-M6 after claim. Learning loop (ADR-0017)."""

from __future__ import annotations

import threading
from collections import OrderedDict
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone

from farhang.types import (AppConfig, Correction, Feedback, OverlayEdge, Pack, ReviewItem,
                           UnderstandResult)

__all__ = ["Correction", "Feedback", "ReviewItem", "ReviewQueue", "apply_feedback"]
_PKT = timezone(timedelta(hours=5))


class ReviewQueue:
    """In-memory, capped, thread-safe review queue."""

    def __init__(self, cap: int = 1000) -> None:
        self._items: OrderedDict[str, ReviewItem] = OrderedDict()
        self._lock = threading.Lock()
        self._cap = cap

    def offer(self, result: UnderstandResult) -> bool:
        if not result.review_flags:
            return False
        item = ReviewItem(message_id=result.message_id, pack=result.pack_version.split("@")[0],
                          masked_text=result.masked_text, normalised_text=result.normalised_text,
                          flagged_tokens=tuple(t for t in result.tokens if t.method == "unknown_variant"),
                          top3=(result.intent.top, *result.intent.alternatives), status="open",
                          created_at=datetime.now(_PKT))
        with self._lock:
            self._items[item.message_id] = item
            while len(self._items) > self._cap:
                self._items.popitem(last=False)
        return True

    def list(self, pack: str, status: str = "open") -> list[ReviewItem]:
        with self._lock:
            return [i for i in self._items.values() if i.pack == pack and i.status == status]

    def get(self, message_id: str) -> ReviewItem | None:
        with self._lock:
            return self._items.get(message_id)

    def set_status(self, message_id: str, status: str) -> ReviewItem | None:
        """Mark an item resolved/dismissed (v1.1). Returns the updated item, None if unknown."""
        with self._lock:
            item = self._items.get(message_id)
            if item is None:
                return None
            item = item.model_copy(update={"status": status})
            self._items[message_id] = item
            return item

    def dismiss(self, message_id: str) -> ReviewItem | None:
        return self.set_status(message_id, "dismissed")


def apply_feedback(fb: Feedback, queue: ReviewQueue, packs: Mapping[str, Pack],
                   cfg: AppConfig) -> list[OverlayEdge]:
    raise NotImplementedError("WP-M6")
