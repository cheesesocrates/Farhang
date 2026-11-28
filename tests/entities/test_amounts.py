"""Amount extraction with exact integer values (FR-14, BR-07, BR-08, R-18, T-08).

Every case asserts the exact ``value`` and the ``surface`` the value came from.
"""

from __future__ import annotations

import pytest

from farhang.entities import resolve
from tests.entities.entity_fixtures import (PKT_NOW, entity_pack, hi_pack,  # noqa: F401
                                            norm_tokens, ur_pack)


def _amounts(text: str, pack):
    return [e for e in resolve(norm_tokens(text), pack, PKT_NOW) if e.type == "amount"]


@pytest.mark.parametrize(
    ("text", "value", "surface"),
    [
        ("500", 500, "500"),
        ("5k", 5000, "5k"),
        ("5K", 5000, "5K"),
        ("5 hazar", 5000, "5 hazar"),
        ("5 hazaar", 5000, "5 hazaar"),
        ("paanch sau", 500, "paanch sau"),
        ("paanch hazaar", 5000, "paanch hazaar"),
        ("1.5 lakh", 150000, "1.5 lakh"),
        ("2 lakh", 200000, "2 lakh"),
        ("3 crore", 30000000, "3 crore"),
        ("500rs", 500, "500rs"),
        ("rs 500", 500, "rs 500"),
        ("rs. 500", 500, "rs. 500"),
        ("PKR 2,000", 2000, "PKR 2,000"),
        ("2000 rupay", 2000, "2000 rupay"),
        ("do hazar rupay", 2000, "do hazar rupay"),
    ],
)
def test_AT_01_1_amount_values_are_exact(entity_pack, text, value, surface):
    amounts = _amounts(text, entity_pack)
    assert len(amounts) == 1
    amount = amounts[0]
    assert amount.value == float(value)
    assert amount.currency == "PKR"
    assert amount.method == "rule"
    assert amount.id is None
    assert amount.surface == surface


def test_amount_span_slices_the_message(entity_pack):
    text = "mere acc se 5k kat gaye"
    amount = _amounts(text, entity_pack)[0]
    assert amount.span == (12, 14)
    assert text[amount.span[0]:amount.span[1]] == "5k"
    assert amount.value == 5000.0


def test_multiplier_and_currency_in_one_phrase(entity_pack):
    amount = _amounts("1.5 lakh rupees transfer", entity_pack)[0]
    assert amount.value == 150000.0
    assert amount.currency == "PKR"
    assert amount.surface == "1.5 lakh rupees"


def test_k_suffix_with_currency(entity_pack):
    amount = _amounts("5k rs bheje", entity_pack)[0]
    assert amount.value == 5000.0
    assert amount.surface == "5k rs"


def test_comma_grouped_number(entity_pack):
    amount = _amounts("PKR 2,000 ka transfer", entity_pack)[0]
    assert amount.value == 2000.0


@pytest.mark.parametrize(
    ("text", "value"),
    [("PKR 2,000,000", 2000000.0), ("1,50,000", 150000.0), ("10,00,000 rupay", 1000000.0)],
)
def test_multiple_comma_groups_are_one_amount(entity_pack, text, value):
    amounts = _amounts(text, entity_pack)
    assert len(amounts) == 1
    assert amounts[0].value == value
    assert amounts[0].surface == text


def test_several_amounts_are_all_reported(entity_pack):
    amounts = _amounts("500rs aur rs 700 aur 8k", entity_pack)
    assert [a.value for a in amounts] == [500.0, 700.0, 8000.0]


def test_default_currency_is_pkr_for_a_bare_number(entity_pack):
    """BR-07: an amount without a currency marker defaults to PKR."""
    amount = _amounts("mujhe 5000 chahiye", entity_pack)[0]
    assert amount.currency == "PKR"
    assert amount.value == 5000.0


def test_bare_digit_word_without_scale_is_not_an_amount(entity_pack):
    """'do' or 'paanch' alone is too ambiguous to call an amount."""
    assert _amounts("do din baad", entity_pack) == []
    assert _amounts("paanch", entity_pack) == []


def test_digit_word_plus_currency_is_an_amount(entity_pack):
    amount = _amounts("paanch rupay", entity_pack)[0]
    assert amount.value == 5.0


def test_masked_placeholders_are_never_parsed_as_amounts(entity_pack):
    """UC-02/BR-10: <CARD_1> and the masked variant are not numbers."""
    for text in ("account <CARD_1> se 5k", "‹PHONE_1› se 5k bheja", "<CNIC_1> 500"):
        amounts = _amounts(text, entity_pack)
        assert all("<" not in a.surface and "‹" not in a.surface for a in amounts)
        assert all(a.surface.replace(" ", "") != "<CARD_1>" for a in amounts)


def test_only_the_real_amount_survives_next_to_a_placeholder(entity_pack):
    amounts = _amounts("account <CARD_1> se 5k", entity_pack)
    assert [a.value for a in amounts] == [5000.0]
    assert amounts[0].surface == "5k"


def test_urdu_script_run_is_not_an_amount(entity_pack):
    """Arabic-script digits are not Latin numerals here; nothing should parse."""
    assert _amounts("حبیب بینک", entity_pack) == []


def test_amount_value_is_a_float_not_a_string(entity_pack):
    assert isinstance(_amounts("5k", entity_pack)[0].value, float)


def test_leading_currency_marker_without_number_is_ignored(entity_pack):
    assert _amounts("rs", entity_pack) == []


def test_real_pack_amounts(ur_pack):
    amounts = [e for e in resolve(norm_tokens("5 hazaar aur paanch sau"),
                                  ur_pack, PKT_NOW) if e.type == "amount"]
    assert [a.value for a in amounts] == [5000.0, 500.0]


def test_hi_pack_uses_inr_label_but_keeps_pkr_default(hi_pack):
    """The hi pack lists INR; a bare number still defaults to PKR (BR-07)."""
    amounts = [e for e in resolve(norm_tokens("5000 bheja"), hi_pack, PKT_NOW)
               if e.type == "amount"]
    assert amounts[0].currency == "PKR"
