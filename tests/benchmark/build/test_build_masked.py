"""AT-11.3: the frozen items carry masked text and tokens, never raw PII."""
from __future__ import annotations

import json
import re

import build_support as support
from benchmark import build_benchmark
from farhang.ingest import prepare
from farhang.privacy import mask
from farhang.tokenizer import tokenize

CANARIES = {
    "CNIC": "35202-1234567-1",
    "PHONE": "03001234567",
    "CARD": "4111 1111 1111 1111",
    "EMAIL": "ali@example.com",
    "IBAN": "PK36SCBL0000001123456702",
}


def _build(tmp_path, monkeypatch, records=None):
    support.install_data_root(monkeypatch, tmp_path, test_rows=records)
    return build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")


def _items(summary):
    return json.loads((summary["out_dir"] / "items.json").read_text(encoding="utf-8"))


def test_AT_11_3_cnic_becomes_placeholder_token(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    item = next(row for row in _items(summary) if row["item_id"] == "ur-000001")

    assert "<CNIC_1>" in item["masked_text"]
    assert "<CNIC_1>" in item["tokens"]
    assert CANARIES["CNIC"] not in item["masked_text"]
    assert not any(re.search(r"\d{5}-?\d{7}-?\d", token) for token in item["tokens"])
    assert not any(digit.isdigit() for token in item["tokens"] for digit in token if token == CANARIES["CNIC"])


def test_AT_11_3_no_canary_survives_in_items(tmp_path, monkeypatch):
    records = list(support.UR_TEST_RECORDS)
    records.append(
        support.record(
            "ur-000005",
            "call 03001234567 or email ali@example.com, card 4111 1111 1111 1111, "
            "IBAN PK36SCBL0000001123456702, CNIC 35202-1234567-1",
            "unauthorized_transaction",
            "CRITICAL",
            "WT05",
        )
    )
    summary = _build(tmp_path, monkeypatch, records)
    serialised = (summary["out_dir"] / "items.json").read_text(encoding="utf-8")

    for kind, value in CANARIES.items():
        assert value not in serialised, f"raw {kind} leaked into items.json"
        assert f"<{kind}_1>" in serialised, f"{kind} was not masked"

    item = next(row for row in _items(summary) if row["item_id"] == "ur-000005")
    placeholders = {token for token in item["tokens"] if token.startswith("<")}
    assert placeholders == {"<PHONE_1>", "<EMAIL_1>", "<CARD_1>", "<IBAN_1>", "<CNIC_1>"}


def test_AT_11_3_tokens_come_from_the_shared_tokenizer_on_masked_text(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    items = _items(summary)
    by_id = {row["msg_id"]: row for row in support.UR_TEST_RECORDS}

    for item in items:
        privacy = mask(prepare(by_id[item["item_id"]]["text"]))
        expected = [token.text for token in tokenize(privacy.masked_text, privacy.offset_map)]
        assert item["tokens"] == expected
        assert item["masked_text"] == privacy.masked_text


def test_AT_11_3_token_count_matches_lid_gold(tmp_path, monkeypatch):
    root = support.install_data_root(monkeypatch, tmp_path)
    support.write_lid_gold(
        root,
        "ur",
        support.lid_gold_for(support.UR_TEST_RECORDS, lambda tokens: ["UR"] * len(tokens)),
    )
    summary = build_benchmark.build(version="v1", lang="ur", benchmark_root=tmp_path / "bench")
    items = json.loads((summary["out_dir"] / "items.json").read_text(encoding="utf-8"))
    gold = json.loads((summary["out_dir"] / "gold.json").read_text(encoding="utf-8"))
    gold_by_id = {row["item_id"]: row for row in gold}

    for item in items:
        assert len(gold_by_id[item["item_id"]]["lid"]) == len(item["tokens"])


def test_AT_11_3_placeholder_token_is_one_token(tmp_path, monkeypatch):
    records = [support.record("ur-000010", "meri CNIC 35202-1234567-1 hai",
                              "balance_inquiry", "NORMAL", "WT10")]
    summary = _build(tmp_path, monkeypatch, records)
    item = _items(summary)[0]
    assert item["tokens"] == ["meri", "CNIC", "<CNIC_1>", "hai"]


def test_AT_11_3_arabic_script_survives_masking_unchanged(tmp_path, monkeypatch):
    summary = _build(tmp_path, monkeypatch)
    item = next(row for row in _items(summary) if row["item_id"] == "ur-000003")
    assert "کال" in item["tokens"]
