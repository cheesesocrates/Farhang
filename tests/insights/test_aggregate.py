from datetime import datetime, timedelta, timezone

import pytest

from farhang.insights import aggregate
from farhang.types import ResultRecord


def test_AT_15_1_hourly_counts_and_filters():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    records = [ResultRecord(message_id=str(i), ts=start + timedelta(minutes=15 * i),
                            pack="mini", region="north" if i < 8 else "south",
                            intent="a" if i % 2 == 0 else "b", confidence=0.8,
                            urgency="NORMAL", route="HANDLE" if i % 2 == 0 else "LLM",
                            concepts=("X",), unknown_surfaces=0,
                            source="replay" if i == 0 else "live") for i in range(10)]
    result = aggregate(records, start, start + timedelta(days=1), None)
    assert [sum(bucket["intents"].values()) for bucket in result["hourly"]] == [4, 4, 2]
    assert result["hourly"][0]["concepts"] == {"X": 4}
    assert result["hourly"][0]["urgency"] == {"NORMAL": 4}
    assert result["handled_share"] == 0.5
    assert result["includes_replay"] is True
    assert sum(sum(b["intents"].values()) for b in aggregate(records, start, start + timedelta(days=1), "south")["hourly"]) == 2
    assert aggregate([], start, start, None)["hourly"] == []
    with pytest.raises(ValueError):
        aggregate([], start.replace(tzinfo=None), start, None)


def test_rising_requires_complete_baseline():
    end = datetime(2026, 1, 9, 12, tzinfo=timezone.utc)
    def record(ts):
        return ResultRecord(message_id="id", ts=ts, pack="p", region=None, intent="a", confidence=1,
                            urgency="NORMAL", route="HANDLE", concepts=(), unknown_surfaces=0)
    records = [record(end - timedelta(days=2)), record(end)]
    assert aggregate(records, end - timedelta(days=8), end, None)["rising"][0]["ratio"] == 7
    assert aggregate(records, end - timedelta(days=1), end, None)["rising"] == []
