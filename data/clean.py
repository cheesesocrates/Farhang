"""Convert collection CSVs to provisional, privacy-cleaned JSONL records.

Free responses have no scenario and are counted for later review, not exported.
The timestamp is fixed when absent, so identical inputs produce identical output.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_INTENTS = (
    ("balance_inquiry", "NORMAL"), ("transfer_failed", "HIGH"),
    ("card_block", "HIGH"), ("card_activation_pin", "NORMAL"),
    ("refund_request", "HIGH"), ("fraud_report", "CRITICAL"),
    ("unauthorized_transaction", "CRITICAL"), ("account_blocked", "HIGH"),
    ("login_otp_issue", "NORMAL"), ("bill_payment_issue", "NORMAL"),
    ("charges_dispute", "NORMAL"), ("statement_request", "NORMAL"),
    ("complaint_status", "NORMAL"), ("talk_to_human", "NORMAL"),
    ("out_of_scope", "NORMAL"),
)
_CANARIES = {"iban": "PK36SCBL0000001123456702", "cnic": "35202-1234567-1",
             "phone": "03001234567", "card": "4111 1111 1111 1111",
             "email": "ali@example.com"}
_PATTERNS = (
    ("iban", re.compile(r"(?<![A-Za-z0-9])PK\d{2}(?:[ -]?[A-Za-z0-9]){20}(?![A-Za-z0-9])", re.I)),
    ("email", re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+", re.I)),
    ("cnic", re.compile(r"(?<!\d)\d{5}-\d{7}-\d(?!\d)")),
    ("phone", re.compile(r"(?<!\d)(?:\+92|0092|0)3\d{2}(?:[ -]?\d){7}(?!\d)")),
    ("card", re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?![ -]?\d)")),
)
_TZ = timezone(timedelta(hours=5))


def _clean_pii(text: str) -> tuple[str, int]:
    # Reserve existing canaries first so a later detector cannot split one.
    spans = []
    for kind, value in _CANARIES.items():
        for match in re.finditer(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", text, re.I):
            spans.append((match.start(), match.end(), kind, False))
    for kind, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span()
            if any(start < b and end > a for a, b, _, _ in spans):
                continue
            # Unformatted 13-digit CNICs are indistinguishable from card-like
            # runs; prefer CNIC, as in the collection schema's privacy policy.
            actual = "cnic" if kind == "card" and len(re.sub(r"\D", "", match.group())) == 13 else kind
            spans.append((start, end, actual, True))
    count = 0
    for start, end, kind, replace in sorted(spans, reverse=True):
        if replace:
            text = text[:start] + _CANARIES[kind] + text[end:]
            count += 1
    return text, count


def _timestamp(value: str) -> str:
    if not value.strip():
        return "1970-01-01T00:00:00+05:00"
    value = value.strip()
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        parsed = None
        for fmt in ("%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%Y-%m-%d %H:%M:%S"):
            try:
                parsed = datetime.strptime(value, fmt)
                break
            except ValueError:
                pass
        if parsed is None:
            raise ValueError("Unsupported timestamp format") from None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=_TZ)
    return parsed.astimezone(_TZ).isoformat(timespec="seconds")


def _convert(source: Path, destination: Path, lang: str) -> dict[str, int]:
    counts = {"records": 0, "duplicates": 0, "replacements": 0, "free_responses": 0}
    records = []
    seen = set()
    with source.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("Missing or duplicate CSV headers")
        headers = {name.strip().lower(): name for name in reader.fieldnames}
        if "writer_id" not in headers:
            raise ValueError("Missing writer_id header")
        long_form = {"scenario_no", "text"}.issubset(headers)
        scenario_columns = {}
        if not long_form:
            for normalized, original in headers.items():
                match = re.match(r"^(?:scenario[_ ]*)?(\d{1,2})(?:\b|_)", normalized)
                if match and 1 <= int(match.group(1)) <= 15:
                    number = int(match.group(1))
                    if number in scenario_columns:
                        raise ValueError("Duplicate scenario column")
                    scenario_columns[number] = original
            if not scenario_columns:
                raise ValueError("No scenario columns found")
        for row in reader:
            if None in row:
                raise ValueError("Malformed CSV row")
            writer = (row.get(headers["writer_id"]) or "").strip().upper()
            if not re.fullmatch(r"[A-Z0-9]{4}", writer):
                raise ValueError("writer_id must be a four-character code")
            if "lang" in headers and (row.get(headers["lang"]) or "").strip().lower() not in ("", lang):
                raise ValueError("CSV language does not match --lang")
            collected = _timestamp(row.get(headers.get("timestamp", ""), "") or "")
            if long_form:
                number = (row.get(headers["scenario_no"]) or "").strip()
                if not number.isdigit() or not 1 <= int(number) <= 15:
                    raise ValueError("scenario_no must be 1 through 15")
                cells = [(int(number), row.get(headers["text"]) or "")]
            else:
                cells = [(n, row.get(column) or "") for n, column in sorted(scenario_columns.items())]
                if (row.get(headers.get("free_response", "")) or "").strip():
                    counts["free_responses"] += 1
            for number, cell in cells:
                text = cell.strip()
                if not text:
                    continue
                text, replaced = _clean_pii(text)
                counts["replacements"] += replaced
                if text in seen:
                    counts["duplicates"] += 1
                    continue
                seen.add(text)
                intent, urgency = _INTENTS[number - 1]
                records.append({"msg_id": f"{lang}-{len(records)+1:06d}", "text": text,
                                "intent": intent, "urgency": urgency, "source": "human",
                                "writer_id": writer, "lang": lang, "collected_at": collected,
                                "notes": "intent_from_scenario"})
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    counts["records"] = len(records)
    return counts


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in", dest="source", required=True, type=Path)
    parser.add_argument("--out", dest="destination", required=True, type=Path)
    parser.add_argument("--lang", required=True, choices=("ur", "hi"))
    args = parser.parse_args()
    try:
        if args.source.resolve() == args.destination.resolve():
            raise ValueError("Input and output must differ")
        counts = _convert(args.source, args.destination, args.lang)
    except (ValueError, OSError, csv.Error, UnicodeError):
        sys.stderr.write("Conversion failed: check CSV format, metadata and paths.\n")
        return 1
    sys.stdout.write(" ".join(f"{key}={value}" for key, value in counts.items()) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
