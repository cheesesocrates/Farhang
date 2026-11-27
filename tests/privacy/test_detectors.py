from __future__ import annotations

import pytest

from farhang import privacy
from farhang.errors import PrivacyError
from farhang.ingest import prepare
from farhang.tokenizer import tokenize
from farhang.types import Prepared
from conftest import CANARIES


def test_AT_02_1_canary_detectors():
    for value, kind in zip(CANARIES, ("CNIC", "PHONE", "IBAN", "CARD", "EMAIL")):
        result = privacy.mask(prepare(value))
        assert result.masked_text == f"<{kind}_1>"
        assert result.vault[f"<{kind}_1>"] == value
        assert (result.spans[0].start, result.spans[0].end) == (0, len(value))


def test_AT_02_2_invalid_luhn():
    value = "4111111111111112"
    assert privacy.mask(prepare(value)).masked_text == value


def test_AT_02_3_repeat_and_per_type_numbering():
    phone = CANARIES[1]
    text = f"{phone}; {CANARIES[4]}; {phone}; {CANARIES[0]}"
    result = privacy.mask(prepare(text))
    assert result.masked_text == "<PHONE_1>; <EMAIL_1>; <PHONE_1>; <CNIC_1>"
    assert len(result.spans) == 4
    assert len(result.vault) == 3


def test_AT_02_4_adjacent_cnic_and_phone():
    text = f"{CANARIES[0]},{CANARIES[1]}"
    result = privacy.mask(prepare(text))
    assert result.masked_text == "<CNIC_1>,<PHONE_1>"
    assert [(s.start, s.end) for s in result.spans] == [(0, len(CANARIES[0])), (len(CANARIES[0]) + 1, len(text))]


def test_variants_escape_and_composed_offsets():
    phone = CANARIES[1]
    spaced = phone[:4] + " " + phone[4:6] + " " + phone[6:8] + " " + phone[8:]
    text = "e\u0301 <PHONE_1> " + spaced + " end"
    result = privacy.mask(prepare(text))
    assert result.masked_text == "é ‹PHONE_1› <PHONE_1> end"
    span = result.spans[0]
    assert text[span.start:span.end] == spaced
    assert len(result.offset_map) == len(result.masked_text) + 1
    token = next(t for t in tokenize(result.masked_text, result.offset_map) if t.text == "<PHONE_1>")
    assert (token.start, token.end) == (span.start, span.end)
    for variant in ("+92 " + phone[1:4] + " " + phone[4:], "0092-" + phone[1:4] + "-" + phone[4:]):
        assert privacy.mask(prepare(variant)).masked_text == "<PHONE_1>"


def test_fail_closed_on_invalid_map_and_detector_error(monkeypatch):
    with pytest.raises(PrivacyError, match="^privacy processing failed$"):
        privacy.mask(Prepared(original="secret", text="secret", offset_map=(0,)))
    class Broken:
        def finditer(self, text):
            raise ValueError(text)
    monkeypatch.setattr(privacy, "_DETECTORS", (("PHONE", Broken()),))
    with pytest.raises(PrivacyError) as error:
        privacy.mask(prepare(CANARIES[1]))
    assert CANARIES[1] not in str(error.value)
    assert error.value.__suppress_context__


def test_AT_02_7_ordinary_messages():
    messages = ["mera number 5k hai"] + [f"Please check transfer status reference {i}" for i in range(100)]
    for message in messages:
        assert privacy.mask(prepare(message)).masked_text == message
