import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
REFEREE_PATH = REPO_ROOT / "benchmark" / "referee.py"


def _load_referee():
    spec = importlib.util.spec_from_file_location("referee_under_test", REFEREE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


REFEREE_MODULE = _load_referee()


@pytest.fixture(scope="session")
def referee():
    return REFEREE_MODULE


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + "\n"


def _write_bytes(path, data):
    path.write_bytes(data)


def _default_metadata(items_bytes, gold_bytes, **overrides):
    metadata = {
        "version": "v1",
        "created_at": "2026-11-28T00:00:00+05:00",
        "items_sha256": hashlib.sha256(items_bytes).hexdigest(),
        "gold_sha256": hashlib.sha256(gold_bytes).hexdigest(),
        "tokenizer_version": "tok-1",
        "privacy_version": "priv-1",
        "n_writers": 1,
        "label_counts": {},
        "kappa": None,
    }
    metadata.update(overrides)
    return metadata


@pytest.fixture
def make_benchmark(tmp_path):
    def _make(items, gold, *, name="bench", **overrides):
        root = tmp_path / name
        root.mkdir(parents=True, exist_ok=True)
        items_bytes = _canonical(items).encode("utf-8")
        gold_bytes = _canonical(gold).encode("utf-8")
        _write_bytes(root / "items.json", items_bytes)
        _write_bytes(root / "gold.json", gold_bytes)
        metadata = _default_metadata(items_bytes, gold_bytes, **overrides)
        metadata.setdefault("n_items", len(items))
        _write_bytes(root / "benchmark.json", _canonical(metadata).encode("utf-8"))
        return root

    return _make


@pytest.fixture
def write_jsonl(tmp_path):
    def _write(rows, name="pred.jsonl"):
        path = tmp_path / name
        text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    return _write


@pytest.fixture
def sample():
    items = [
        {"item_id": "i1", "pack": "ur-roman-en", "masked_text": "mere acc", "tokens": ["mere", "acc"]},
        {"item_id": "i2", "pack": "ur-roman-en", "masked_text": "paisay kat gaye", "tokens": ["paisay", "kat", "gaye"]},
        {"item_id": "i3", "pack": "ur-roman-en", "masked_text": "otp nahi aya", "tokens": ["otp", "nahi", "aya"]},
        {"item_id": "i4", "pack": "ur-roman-en", "masked_text": "5000 rs", "tokens": ["5000", "rs"]},
        {"item_id": "i5", "pack": "ur-roman-en", "masked_text": "fraud call", "tokens": ["fraud", "call"]},
        {"item_id": "i6", "pack": "ur-roman-en", "masked_text": "card block karo", "tokens": ["card", "block", "karo"]},
    ]
    gold = [
        {"item_id": "i1", "lid": ["UR", "EN"], "intent": "balance_inquiry", "urgency": "NORMAL", "entities": [], "writer_id": "w1", "source": "human"},
        {"item_id": "i2", "lid": ["UR", "IGN", "UR"], "intent": "transfer_failed", "urgency": "HIGH", "entities": [], "writer_id": "w1", "source": "human"},
        {"item_id": "i3", "lid": ["OTH", "UR", "UR"], "intent": "login_otp_issue", "urgency": "NORMAL", "entities": [], "writer_id": "w1", "source": "human"},
        {"item_id": "i4", "lid": ["OTH", "EN"], "intent": "charges_dispute", "urgency": "NORMAL", "entities": [], "writer_id": "w1", "source": "human"},
        {"item_id": "i5", "lid": ["EN", "EN"], "intent": "fraud_report", "urgency": "CRITICAL", "entities": [], "writer_id": "w1", "source": "human"},
        {"item_id": "i6", "lid": ["EN", "EN", "UR"], "intent": "card_block", "urgency": "HIGH", "entities": [], "writer_id": "w1", "source": "human"},
    ]
    return items, gold


@pytest.fixture
def perfect_rows(sample):
    items, gold = sample
    rows = []
    for item, gold_row in zip(items, gold):
        lid = [label if label != "IGN" else "UR" for label in gold_row["lid"]]
        routes = {
            "fraud_report": "HUMAN_PRIORITY",
            "transfer_failed": "HANDLE",
            "card_block": "HANDLE",
        }
        rows.append(
            {
                "item_id": item["item_id"],
                "tokens": list(item["tokens"]),
                "lid": lid,
                "intent": gold_row["intent"],
                "intent_scores": {gold_row["intent"]: 0.95},
                "urgency": gold_row["urgency"],
                "route": routes.get(gold_row["intent"], "LLM"),
                "valid": True,
                "system": "farhang@test",
                "prompt_sha256": None,
            }
        )
    return rows


@pytest.fixture
def run_referee(tmp_path):
    def _run(benchmark, predictions, out=None, extra_args=(), metrics=None):
        out = out or (tmp_path / "out")
        argv = ["--benchmark", str(benchmark)]
        for path in predictions:
            argv.extend(["--pred", str(path)])
        if metrics is not None:
            for path in metrics:
                argv.extend(["--metrics", str(path)])
        argv.extend(["--out", str(out)])
        argv.extend(extra_args)
        code = REFEREE_MODULE.main(argv)
        return code, out

    return _run
