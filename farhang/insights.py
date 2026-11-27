"""STUB (WP-00), owned by WP-M7 after claim. Insights sink and aggregation."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from farhang.types import ResultRecord, ResultSink, UnderstandResult

__all__ = ["NullSink", "ResultRecord", "ResultSink", "aggregate"]


class NullSink:
    def write(self, result: UnderstandResult, region: str | None) -> None:
        return None


def aggregate(records: Iterable[ResultRecord], frm: datetime, to: datetime, region: str | None) -> dict:  # type: ignore[type-arg]
    return {}
