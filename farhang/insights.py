"""Privacy-preserving result storage and insights aggregation."""
from __future__ import annotations

import os
from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from farhang.types import AppConfig, ResultRecord, ResultSink, UnderstandResult

__all__ = ["JsonlSink", "NullSink", "ResultRecord", "ResultSink", "aggregate", "load_records"]


class NullSink:
    """Discard results."""

    def write(self, result: UnderstandResult, region: str | None) -> None:
        """Discard one result."""


class JsonlSink:
    """Append records containing only the explicitly permitted metadata."""

    def __init__(self, cfg: AppConfig, source: Literal["live", "replay"] = "live") -> None:
        self.path = cfg.paths.state / "insights" / "records.jsonl"
        if source not in ("live", "replay"):
            raise ValueError("invalid record source")
        self.source = source

    def write(self, result: UnderstandResult, region: str | None) -> None:
        """Append a single UTF-8 JSON line without message or token text."""
        record = ResultRecord(
            message_id=result.message_id, ts=datetime.now(timezone.utc),
            pack=result.pack_version.rsplit("@", 1)[0], region=region,
            intent=result.intent.top.intent, confidence=result.intent.top.confidence,
            urgency=result.intent.urgency, route=result.route.route,
            concepts=tuple(sorted({hit.concept for hit in result.concepts})),
            unknown_surfaces=sum(token.method == "unknown_variant" for token in result.tokens),
            source=self.source,
        )
        payload = (record.model_dump_json() + "\n").encode("utf-8")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_BINARY", 0), 0o600)
        try:
            if os.write(fd, payload) != len(payload):
                raise OSError("incomplete insights record write")
        finally:
            os.close(fd)


def aggregate(records: Iterable[ResultRecord], frm: datetime, to: datetime, region: str | None) -> dict:
    """Aggregate an inclusive time range into UTC hour and region buckets."""
    if frm.tzinfo is None or to.tzinfo is None or frm > to:
        raise ValueError("invalid time range")
    buckets: dict[tuple[datetime, str | None], dict] = {}
    intents: Counter[str] = Counter()
    selected = []
    for record in records:
        if record.ts.tzinfo is None:
            raise ValueError("record timestamp must include a timezone")
        if not (frm <= record.ts <= to) or (region is not None and record.region != region):
            continue
        selected.append(record)
        hour = record.ts.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
        key = (hour, record.region)
        bucket = buckets.setdefault(key, {"hour": hour.isoformat(), "region": record.region,
                                          "intents": Counter(), "concepts": Counter(), "urgency": Counter()})
        bucket["intents"][record.intent] += 1
        bucket["concepts"].update(set(record.concepts))
        bucket["urgency"][record.urgency] += 1
        intents[record.intent] += 1
    hourly = [buckets[key] for key in sorted(buckets, key=lambda k: (k[0], k[1] or ""))]
    for bucket in hourly:
        for name in ("intents", "concepts", "urgency"):
            bucket[name] = dict(sorted(bucket[name].items()))
    # Compare the UTC day containing `to` with seven complete preceding days,
    # only when the requested interval includes all seven days.
    day = to.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    rising = []
    if frm <= day - timedelta(days=7):
        today = Counter(r.intent for r in selected if day <= r.ts <= to)
        prior = Counter(r.intent for r in selected if day - timedelta(days=7) <= r.ts < day)
        for intent, count in today.items():
            mean = prior[intent] / 7
            if mean and count > mean:
                rising.append({"intent": intent, "count": count, "trailing_mean": mean, "ratio": count / mean})
        rising.sort(key=lambda item: (-item["ratio"], item["intent"]))
    return {"hourly": hourly, "top_intents": [{"intent": name, "count": count} for name, count in sorted(intents.items(), key=lambda item: (-item[1], item[0]))],
            "rising": rising, "new_spellings": [],
            "handled_share": sum(r.route == "HANDLE" for r in selected) / len(selected) if selected else 0.0,
            "includes_replay": any(r.source == "replay" for r in selected)}


def load_records(path: Path) -> list[ResultRecord]:
    """Read validated records from JSONL, returning an empty list if absent."""
    try:
        with path.open(encoding="utf-8") as stream:
            return [ResultRecord.model_validate_json(line) for line in stream if line.strip()]
    except FileNotFoundError:
        return []
