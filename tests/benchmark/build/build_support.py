"""Tiny in-memory fixtures for the benchmark builder tests.

Nothing here is collected data. Every record is a test double written into
pytest's temporary directory at test time; no JSONL fixture is committed, so no
file can be mistaken for human-collected messages (R-03, AGENTS §9).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from data import loaders
from farhang.ingest import prepare
from farhang.privacy import mask
from farhang.tokenizer import tokenize

REPO_ROOT = Path(__file__).resolve().parents[3]
REFEREE_PATH = REPO_ROOT / "benchmark" / "referee.py"


def record(msg_id: str, text: str, intent: str, urgency: str, writer: str,
           *, source: str = "human", lang: str = "ur",
           collected_at: str = "2026-11-27T20:00:00+05:00") -> dict:
    return {
        "msg_id": msg_id,
        "text": text,
        "intent": intent,
        "urgency": urgency,
        "source": source,
        "writer_id": writer,
        "lang": lang,
        "collected_at": collected_at,
    }


UR_TEST_RECORDS = [
    record("ur-000001", "meri CNIC 35202-1234567-1 hai, balance check karo",
           "balance_inquiry", "NORMAL", "WT01", collected_at="2026-11-27T20:00:00+05:00"),
    record("ur-000002", "mere account se 5k kat gaye hain",
           "transfer_failed", "HIGH", "WT02", collected_at="2026-11-27T20:05:00+05:00"),
    record("ur-000003", "کال آئی تھی اور OTP maanga, fraud lagta hai",
           "fraud_report", "CRITICAL", "WT03", collected_at="2026-11-27T20:10:00+05:00"),
    # Exact duplicate of a train message: must be dropped across splits (R-05).
    record("ur-000004", "card block karo please",
           "card_block", "HIGH", "WT04", collected_at="2026-11-27T20:15:00+05:00"),
]

UR_TRAIN_RECORDS = [
    record("ur-000101", "statement chahiye pichhle mahine ka",
           "statement_request", "NORMAL", "WT10"),
    record("ur-000102", "card block karo please",
           "card_block", "HIGH", "WT11"),
]

UR_DEV_RECORDS = [
    record("ur-000201", "bill payment fail ho gaya",
           "bill_payment_issue", "NORMAL", "WT20"),
]

HI_TEST_RECORDS = [
    record("hi-000001", "mera paisa transfer nahi hua",
           "transfer_failed", "HIGH", "HT01", lang="hi",
           collected_at="2026-11-27T21:00:00+05:00"),
    record("hi-000002", "OTP nahi aaya",
           "login_otp_issue", "NORMAL", "HT02", lang="hi",
           collected_at="2026-11-27T21:05:00+05:00"),
]


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
        newline="\n",
    )


def install_data_root(
    monkeypatch,
    tmp_path: Path,
    *,
    lang: str = "ur",
    test_rows: list[dict] | None = None,
    train_rows: list[dict] | None = None,
    dev_rows: list[dict] | None = None,
) -> Path:
    """Point ``data.loaders`` at a temporary root and write the three splits."""
    root = tmp_path / "data"
    monkeypatch.setattr(loaders, "_ROOT", root)
    if lang == "ur":
        test_rows = UR_TEST_RECORDS if test_rows is None else test_rows
        train_rows = UR_TRAIN_RECORDS if train_rows is None else train_rows
        dev_rows = UR_DEV_RECORDS if dev_rows is None else dev_rows
        writers = ["WT01", "WT02", "WT03", "WT04"]
    else:
        test_rows = HI_TEST_RECORDS if test_rows is None else test_rows
        train_rows = [] if train_rows is None else train_rows
        dev_rows = [] if dev_rows is None else dev_rows
        writers = ["HT01", "HT02"]
    _write_jsonl(root / "splits" / lang / "test.jsonl", test_rows)
    _write_jsonl(root / "splits" / lang / "train.jsonl", train_rows)
    _write_jsonl(root / "splits" / lang / "dev.jsonl", dev_rows)
    (root / "splits" / lang / "manifest.json").write_text(
        json.dumps({"writers": {"test": writers}}), encoding="utf-8"
    )
    return root


def write_lid_gold(root: Path, lang: str, rows: list[dict]) -> None:
    _write_jsonl(root / "human" / lang / "lid_gold.jsonl", rows)


def tokens_for(text: str) -> list[str]:
    privacy = mask(prepare(text))
    return [token.text for token in tokenize(privacy.masked_text, privacy.offset_map)]


def lid_gold_for(records: list[dict], labels_for) -> list[dict]:
    """Build ``lid_gold.jsonl`` rows using the shipped masker and tokenizer."""
    rows = []
    for row in records:
        tokens = tokens_for(row["text"])
        rows.append(
            {
                "msg_id": row["msg_id"],
                "tokens": tokens,
                "lid": labels_for(tokens),
                "annotator_id": "A1",
            }
        )
    return rows


def load_referee():
    spec = importlib.util.spec_from_file_location("referee_for_build_tests", REFEREE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def perfect_predictions(items: list[dict], gold: list[dict], *,
                        system: str = "fixture@perfect") -> list[dict]:
    routes = {
        "fraud_report": "HUMAN_PRIORITY",
        "transfer_failed": "HANDLE",
        "card_block": "HANDLE",
        "unauthorized_transaction": "HUMAN_PRIORITY",
    }
    rows = []
    for item, gold_row in zip(items, gold):
        rows.append(
            {
                "item_id": item["item_id"],
                "tokens": list(item["tokens"]),
                "lid": [label if label != "IGN" else "UR" for label in gold_row["lid"]],
                "intent": gold_row["intent"],
                "intent_scores": {gold_row["intent"]: 0.99},
                "urgency": gold_row["urgency"],
                "route": routes.get(gold_row["intent"], "LLM"),
                "valid": True,
                "system": system,
                "prompt_sha256": None,
            }
        )
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> Path:
    _write_jsonl(path, rows)
    return path
