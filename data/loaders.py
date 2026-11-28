"""Guard access to training, tuning and evaluation data."""
from __future__ import annotations

import json
from pathlib import Path

from farhang.errors import LeakageError

_ROOT = Path(__file__).resolve().parent


def _safe(path: Path) -> Path:
    resolved = path.resolve()
    if "benchmark" in (part.lower() for part in resolved.parts):
        raise LeakageError("Benchmark data is not available through the loader")
    return resolved


def _read(path: Path) -> list[dict]:
    with _safe(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def load_split(lang: str, split: str, *, purpose: str) -> list[dict]:
    """Load a split, refusing test data and test writers during model development."""
    if purpose not in {"train", "tune", "eval"}:
        raise ValueError("Invalid purpose")
    if lang not in {"ur", "hi"} or split not in {"train", "dev", "test"}:
        raise LeakageError("Invalid language or split path")
    if purpose != "eval" and split == "test":
        raise LeakageError("Test split is reserved for evaluation")
    directory = _safe(_ROOT / "splits" / lang)
    records = _read(directory / (split + ".jsonl"))
    if purpose != "eval":
        with _safe(directory / "manifest.json").open(encoding="utf-8") as handle:
            manifest = json.load(handle)
        test_writers = set(manifest["writers"]["test"])
        if any(not row.get("writer_id") or row["writer_id"] in test_writers for row in records):
            raise LeakageError("Split contains a test writer or missing writer ID")
    return records


def load_synthetic() -> list[dict]:
    """Load synthetic and noise records for training only."""
    directory = _safe(_ROOT / "synthetic")
    records = []
    for path in sorted(directory.glob("*.jsonl")):
        rows = _read(path)
        if any(row.get("source") not in {"synthetic", "noise"} for row in rows):
            raise LeakageError("Non-synthetic record in synthetic data")
        records.extend(rows)
    return records
