"""STUB (WP-00), owned by WP-M7 after claim. Insights sink and aggregation."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from datetime import datetime

from farhang.types import ResultRecord, ResultSink, UnderstandResult

__all__ = ["NullSink", "ResultRecord", "ResultSink", "aggregate", "load_records"]


class NullSink:
    def write(self, result: UnderstandResult, region: str | None) -> None:
        return None


def aggregate(records: Iterable[ResultRecord], frm: datetime, to: datetime, region: str | None) -> dict:  # type: ignore[type-arg]
    return {}


def load_records(path: Path) -> list[ResultRecord]:
    """Read ResultRecords from a JSONL file (v1.1); empty list if absent."""
    if not path.exists():
        return []
    return [ResultRecord.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
