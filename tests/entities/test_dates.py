"""Relative-date resolution against ``now`` in Asia/Karachi (FR-14, BR-09).

The date value is an ISO ``YYYY-MM-DD`` string. ``kal`` is ambiguous; the pack decides, and
both shipped packs set ``kal: -1`` (yesterday), the default for a complaint.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from farhang.entities import resolve
from tests.entities.entity_fixtures import (PKT_NOW, entity_pack,  # noqa: F401
                                            norm_tokens, ur_pack)


def _dates(text: str, pack, now: datetime = PKT_NOW):
    return [e for e in resolve(norm_tokens(text), pack, now) if e.type == "date"]


def _iso(base: datetime, days: int) -> str:
    return (base.date() + timedelta(days=days)).isoformat()


@pytest.mark.parametrize(
    ("text", "days"),
    [("aaj", 0), ("kal", -1), ("parson", -2),
     ("pichlay hafte", -7), ("pichle hafte", -7)],
)
def test_AT_01_1_relative_date_values(entity_pack, text, days):
    dates = _dates(text, entity_pack)
    assert len(dates) == 1
    assert dates[0].value == _iso(PKT_NOW, days)
    assert dates[0].surface == text
    assert dates[0].method == "rule"
    assert dates[0].id is None


def test_pack_specific_alias_aj_resolves_today(ur_pack):
    """The shipped ur pack also lists 'aj'; the vocabulary comes from pack data."""
    assert _dates("aj", ur_pack)[0].value == "2026-11-28"


def test_kal_defaults_to_yesterday_for_complaints(entity_pack):
    """Ambiguous word resolved by pack data; documented default is past."""
    assert _dates("kal", entity_pack)[0].value == "2026-11-27"


def test_multiple_relative_dates_in_order(entity_pack):
    dates = _dates("aaj kal parson", entity_pack)
    assert [d.value for d in dates] == ["2026-11-28", "2026-11-27", "2026-11-26"]


@pytest.mark.parametrize(
    ("text", "days"),
    [("3 din pehle", -3), ("10 din pehle", -10), ("2 din baad", 2),
     ("1 hafte pehle", -7), ("2 weeks ago", -14)],
)
def test_n_unit_before_and_after(entity_pack, text, days):
    dates = _dates(text, entity_pack)
    assert len(dates) == 1
    assert dates[0].value == _iso(PKT_NOW, days)
    assert dates[0].surface == text


def test_unit_date_span_slices_the_message(entity_pack):
    text = "mere paise 3 din pehle kate the"
    date = _dates(text, entity_pack)[0]
    assert text[date.span[0]:date.span[1]] == "3 din pehle"


def test_date_and_amount_do_not_steal_each_others_tokens(entity_pack):
    entities = resolve(norm_tokens("3 din pehle 5k bheja"), entity_pack, PKT_NOW)
    dates = [e for e in entities if e.type == "date"]
    amounts = [e for e in entities if e.type == "amount"]
    assert dates[0].value == "2026-11-25"
    assert amounts[0].value == 5000.0


def test_bare_unit_word_is_not_a_date(entity_pack):
    assert _dates("din", entity_pack) == []


def test_number_before_unrelated_word_is_not_a_date(entity_pack):
    assert _dates("5 log", entity_pack) == []


def test_naive_now_is_treated_as_pakistan_time(entity_pack):
    """A naive datetime resolves to the same calendar day as the Asia/Karachi request time."""
    naive = datetime(2026, 11, 28, 23, 30)
    assert _dates("aaj", entity_pack, naive)[0].value == "2026-11-28"


def test_utc_now_is_converted_to_pakistan_before_choosing_the_day(entity_pack):
    """23:30 UTC on the 27th is already the 28th in Karachi (+05:00)."""
    utc = datetime(2026, 11, 27, 23, 30, tzinfo=timezone.utc)
    assert _dates("aaj", entity_pack, utc)[0].value == "2026-11-28"


def test_pakistan_offset_is_applied_for_a_utc_instant():
    """Same instant expressed in UTC and in +05:00 must agree."""
    from farhang.types import NumberRules
    from tests.entities.entity_fixtures import _pack

    pack = _pack("xx-tz", {}, NumberRules(relative_days={"aaj": 0, "kal": -1}))
    utc = datetime(2026, 11, 28, 2, 0, tzinfo=timezone.utc)   # 07:00 PKT, still the 28th
    pkt = datetime(2026, 11, 28, 7, 0, tzinfo=timezone(timedelta(hours=5)))
    assert _dates("aaj", pack, utc)[0].value == _dates("aaj", pack, pkt)[0].value == "2026-11-28"


def test_future_marker_uses_the_pack_data_if_present():
    """A pack may configure a future 'kal'; the code follows the data, not a guess."""
    from farhang.types import NumberRules
    from tests.entities.entity_fixtures import _pack

    pack = _pack("xx-future", {},
                 NumberRules(relative_days={"kal": 1}))
    assert _dates("kal", pack)[0].value == "2026-11-29"


def test_no_relative_days_in_pack_means_no_dates():
    from farhang.types import NumberRules
    from tests.entities.entity_fixtures import _pack

    pack = _pack("xx-nodates", {}, NumberRules())
    assert _dates("aaj kal parson", pack) == []


def test_real_ur_pack_resolves_relative_dates(ur_pack):
    dates = _dates("aaj aur kal", ur_pack)
    assert [d.value for d in dates] == ["2026-11-28", "2026-11-27"]
