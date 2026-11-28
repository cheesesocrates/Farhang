"""Collection CSV conversion tests; no collected messages are included."""
import csv
import importlib.util
import json
from pathlib import Path

import pytest


_PATH = Path(__file__).resolve().parents[3] / "data" / "clean.py"
_SPEC = importlib.util.spec_from_file_location("collection_clean", _PATH)
clean = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(clean)


def _write_csv(path, headers, rows, encoding="utf-8"):
    with path.open("w", encoding=encoding, newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers, lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(rows)


def _read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_wide_bom_dedupe_schema_and_timestamp(tmp_path):
    source, output = tmp_path / "wide.csv", tmp_path / "out.jsonl"
    _write_csv(source, ["Timestamp", "writer_id", "scenario_1", "scenario_2", "free_response"], [
        {"Timestamp": "11/28/2026 12:30:00", "writer_id": "a123", "scenario_1": "  balance  ", "scenario_2": "balance", "free_response": "review later"},
    ], encoding="utf-8-sig")
    counts = clean._convert(source, output, "ur")
    records = _read(output)
    assert counts == {"records": 1, "duplicates": 1, "replacements": 0, "free_responses": 1}
    assert records == [{"msg_id": "ur-000001", "text": "balance", "intent": "balance_inquiry",
                        "urgency": "NORMAL", "source": "human", "writer_id": "A123",
                        "lang": "ur", "collected_at": "2026-11-28T12:30:00+05:00",
                        "notes": "intent_from_scenario"}]


def test_long_shape_and_determinism(tmp_path):
    source, output = tmp_path / "long.csv", tmp_path / "out.jsonl"
    _write_csv(source, ["writer_id", "scenario_no", "text", "region", "lang"], [
        {"writer_id": "B234", "scenario_no": "6", "text": "fraud", "lang": "hi"},
        {"writer_id": "B234", "scenario_no": "7", "text": " ", "lang": "hi"},
        {"writer_id": "B234", "scenario_no": "2", "text": "transfer", "lang": "hi"},
    ])
    clean._convert(source, output, "hi")
    first = output.read_bytes()
    clean._convert(source, output, "hi")
    assert output.read_bytes() == first
    records = _read(output)
    assert [(r["msg_id"], r["intent"], r["urgency"]) for r in records] == [
        ("hi-000001", "fraud_report", "CRITICAL"), ("hi-000002", "transfer_failed", "HIGH")]
    assert records[0]["collected_at"] == "1970-01-01T00:00:00+05:00"


def test_pii_replacement_and_canary_preservation():
    canaries = list(clean._CANARIES.values())
    assert clean._clean_pii(" | ".join(canaries)) == (" | ".join(canaries), 0)
    # Alternate presentations of the documented fake values exercise detectors.
    variants = ["PK36 SCBL 0000 0011 2345 6702", "3520212345671", "+923001234567", "4111111111111111", "ALI+test@example.com"]
    result, count = clean._clean_pii(" | ".join(variants))
    assert result == " | ".join(canaries)
    assert count == 5


def test_invalid_metadata_fails_without_writing(tmp_path):
    source, output = tmp_path / "bad.csv", tmp_path / "out.jsonl"
    _write_csv(source, ["writer_id", "scenario_no", "text", "lang"], [
        {"writer_id": "name with spaces", "scenario_no": "1", "text": "x", "lang": "ur"}])
    with pytest.raises(ValueError):
        clean._convert(source, output, "ur")
    assert not output.exists()
