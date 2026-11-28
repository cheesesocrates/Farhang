"""Build and freeze a Farhang benchmark version from human test-split data.

The builder reads ``data/splits/<lang>/test.jsonl`` through ``data/loaders.py``
with ``purpose="eval"`` (the only sanctioned way to read data), refuses anything
that is not ``source == "human"`` (R-03), masks every message with
``farhang.privacy`` and tokenizes the masked text with ``farhang.tokenizer``
(R-10, R-20).  Gold intent and urgency come from the record; token LID gold is
taken from a ``lid`` list on the record or from
``data/human/<lang>/lid_gold.jsonl`` (UC-16).  An item with no LID gold is kept
with every token marked ``IGN`` so the referee excludes it from LID scoring
(BR-14) while intent and urgency are still measured.

Output files follow ``benchmark/CONTRACT.md`` and are accepted by
``benchmark/referee.py``: ``items.json``, ``gold.json``, ``benchmark.json`` and
``near_duplicates.json`` in canonical JSON (sorted keys, UTF-8, ``\\n``).  The
metadata carries SHA-256 digests of items and gold plus the tokenizer and
privacy versions, so any later edit is detectable (R-09, ADR-0013).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import unicodedata
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

from data import loaders
from farhang.errors import FarhangError, LeakageError
from farhang.ingest import prepare
from farhang.privacy import PRIVACY_VERSION, mask
from farhang.tokenizer import TOKENIZER_VERSION, tokenize

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK_ROOT = REPO_ROOT / "benchmark"

PACK_BY_LANG = {"ur": "ur-roman-en", "hi": "hi-roman-en"}
LID_LABELS = frozenset({"UR", "EN", "OTH", "IGN"})
URGENCY_LABELS = frozenset({"CRITICAL", "HIGH", "NORMAL"})
_TIMEZONE = timezone(timedelta(hours=5))
_SPECIAL_VERSION_CHARS = {"/", "\\", ":"}
_OUTPUT_FILES = ("items.json", "gold.json", "benchmark.json")


class BenchmarkBuildError(Exception):
    """A benchmark cannot be built from the supplied data."""


class FrozenVersionError(BenchmarkBuildError):
    """A frozen version exists and ``--force-new-version`` was not given (R-09)."""


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + "\n"


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def _normalise(text: str) -> str:
    return " ".join(
        "".join(c for c in text.lower() if not unicodedata.category(c).startswith("P")).split()
    )


def _grams(text: str) -> set[str]:
    return {text[i : i + 3] for i in range(len(text) - 2)}


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a or b else 1.0


def _version_dir(version: str, lang: str) -> str:
    version = version.strip()
    if not version:
        raise BenchmarkBuildError("version must not be empty")
    if version in {".", ".."} or any(char in version for char in _SPECIAL_VERSION_CHARS):
        raise BenchmarkBuildError(f"invalid version: {version!r}")
    if lang == "hi":
        return version if version.endswith("-hi") else version + "-hi"
    if version.endswith("-hi"):
        raise BenchmarkBuildError(
            "a Hinglish version name is reserved for the separate Hinglish benchmark (BR-13)"
        )
    return version


def _created_at(records: Sequence[dict[str, Any]]) -> str:
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch:
        try:
            return datetime.fromtimestamp(int(epoch), tz=_TIMEZONE).isoformat(timespec="seconds")
        except (ValueError, OverflowError, OSError):
            pass
    stamps: list[datetime] = []
    for record in records:
        value = record.get("collected_at")
        if isinstance(value, str) and value.strip():
            try:
                stamps.append(
                    datetime.fromisoformat(value.strip().replace("Z", "+00:00")).astimezone(_TIMEZONE)
                )
            except ValueError:
                continue
    if stamps:
        return max(stamps).isoformat(timespec="seconds")
    return "1970-01-01T00:00:00+05:00"


def _load_split(lang: str, split: str) -> list[dict[str, Any]]:
    try:
        return loaders.load_split(lang, split, purpose="eval")
    except FileNotFoundError:
        return []


def _load_lid_gold(lang: str) -> dict[str, list[dict[str, Any]]]:
    """Read ``data/human/<lang>/lid_gold.jsonl`` (UC-16 schema).

    ``data/loaders.py`` exposes no reader for token LID gold, so this resolves
    the file against the loader's data root to keep a single source of truth for
    "where data lives". A change request asks WP-D7 for ``load_lid_gold()``.
    """
    root = getattr(loaders, "_ROOT", REPO_ROOT / "data")
    path = Path(root) / "human" / lang / "lid_gold.jsonl"
    if not path.is_file():
        return {}
    grouped: dict[str, list[dict[str, Any]]] = {}
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise BenchmarkBuildError(
                    f"unparseable lid gold in {path} at line {line_number}: {exc}"
                ) from None
            if not isinstance(row, dict) or not isinstance(row.get("msg_id"), str):
                raise BenchmarkBuildError(f"invalid lid gold in {path} at line {line_number}")
            grouped.setdefault(row["msg_id"], []).append(row)
    for rows in grouped.values():
        rows.sort(key=lambda row: str(row.get("annotator_id", "")))
    return grouped


def _validate_record(record: dict[str, Any]) -> str:
    msg_id = record.get("msg_id")
    if not isinstance(msg_id, str) or not msg_id.strip():
        raise BenchmarkBuildError("record without a msg_id")
    source = record.get("source")
    if source != "human":
        raise BenchmarkBuildError(f"non-human record in test split: {msg_id} source={source!r}")
    if not isinstance(record.get("writer_id"), str) or not record["writer_id"].strip():
        raise BenchmarkBuildError(f"record without writer_id: {msg_id}")
    if not isinstance(record.get("text"), str) or not record["text"].strip():
        raise BenchmarkBuildError(f"record without text: {msg_id}")
    if not isinstance(record.get("intent"), str) or not record["intent"].strip():
        raise BenchmarkBuildError(f"record without intent: {msg_id}")
    if record.get("urgency") not in URGENCY_LABELS:
        raise BenchmarkBuildError(f"invalid urgency for {msg_id}: {record.get('urgency')!r}")
    return msg_id


def _token_labels(msg_id: str, tokens: list[str], record: dict[str, Any],
                  gold_rows: Sequence[dict[str, Any]]) -> list[str]:
    inline = record.get("lid")
    if inline is not None:
        if not isinstance(inline, list) or len(inline) != len(tokens):
            raise BenchmarkBuildError(f"LID gold misaligned for {msg_id} (record field)")
        labels = inline
    elif gold_rows:
        annotations: list[list[str]] = []
        for row in gold_rows:
            if row.get("tokens") != tokens:
                raise BenchmarkBuildError(f"LID gold tokens misaligned for {msg_id}")
            lid = row.get("lid")
            if not isinstance(lid, list) or len(lid) != len(tokens):
                raise BenchmarkBuildError(f"LID gold misaligned for {msg_id}")
            for label in lid:
                if label not in LID_LABELS:
                    raise BenchmarkBuildError(f"invalid LID label for {msg_id}: {label!r}")
            annotations.append(lid)
        labels = _adjudicate(annotations)
    else:
        return ["IGN"] * len(tokens)
    for label in labels:
        if label not in LID_LABELS:
            raise BenchmarkBuildError(f"invalid LID label for {msg_id}: {label!r}")
    return list(labels)


def _adjudicate(annotations: Sequence[Sequence[str]]) -> list[str]:
    if len(annotations) == 1:
        return list(annotations[0])
    final: list[str] = []
    for index in range(len(annotations[0])):
        labels = {row[index] for row in annotations}
        if len(labels) == 1:
            final.append(next(iter(labels)))
        else:
            final.append("IGN")
    return final


def _cohen_kappa(
    gold_rows: dict[str, list[dict[str, Any]]], item_ids: Iterable[str]
) -> float | None:
    """Cohen's κ over the double-annotated tokens of the frozen items (UC-11 step 5)."""
    pairs: list[tuple[str, str]] = []
    for msg_id in item_ids:
        rows = gold_rows.get(msg_id, [])
        if len(rows) < 2:
            continue
        left, right = rows[0].get("lid"), rows[1].get("lid")
        if not isinstance(left, list) or not isinstance(right, list) or len(left) != len(right):
            continue
        pairs.extend(zip(left, right))
    if not pairs:
        return None
    total = len(pairs)
    observed = sum(left == right for left, right in pairs) / total
    left_counts = Counter(left for left, _ in pairs)
    right_counts = Counter(right for _, right in pairs)
    expected = sum(
        left_counts[label] * right_counts[label] for label in set(left_counts) | set(right_counts)
    ) / (total * total)
    if expected >= 1.0:
        # Every token carries the same label: chance agreement is total, so the
        # only defensible report is perfect agreement (1.0) or disagreement (0.0).
        return 1.0 if observed >= 1.0 else 0.0
    return round((observed - expected) / (1.0 - expected), 4)


def _near_duplicate_flags(
    kept: list[dict[str, Any]], references: Iterable[tuple[str, str, str]]
) -> list[dict[str, Any]]:
    reference_rows = list(references)
    flags: list[dict[str, Any]] = []
    for item in kept:
        text = item["text"]
        grams = _grams(text) if len(text) >= 3 else set()
        words = set(text.split())
        for split, item_id, other in reference_rows:
            other_grams = _grams(other) if len(other) >= 3 else set()
            char_score = _jaccard(grams, other_grams) if grams and other_grams else 0.0
            word_score = _jaccard(words, set(other.split()))
            if char_score >= 0.9 or word_score >= 0.9:
                flags.append(
                    {
                        "item_id": item["item_id"],
                        "matched_split": split,
                        "matched_item_id": item_id,
                        "char_3gram_jaccard": round(char_score, 4),
                        "word_jaccard": round(word_score, 4),
                    }
                )
    flags.sort(key=lambda row: (row["item_id"], row["matched_split"], row["matched_item_id"]))
    return flags


def _ensure_writable(out_dir: Path, force_new_version: bool) -> None:
    if force_new_version or not out_dir.exists():
        return
    if any((out_dir / name).exists() for name in _OUTPUT_FILES) or any(out_dir.iterdir()):
        raise FrozenVersionError(
            f"benchmark version already exists at {out_dir}; pass --force-new-version to overwrite"
        )


def build(
    *,
    version: str,
    lang: str,
    split: str = "test",
    pack: str | None = None,
    benchmark_root: Path | None = None,
    force_new_version: bool = False,
) -> dict[str, Any]:
    """Build one benchmark version and return a summary dictionary."""
    if lang not in PACK_BY_LANG:
        raise BenchmarkBuildError(f"unsupported language: {lang!r}")
    if split != "test":
        raise BenchmarkBuildError("a benchmark may only be built from the test split (R-03)")
    pack_name = pack or PACK_BY_LANG[lang]
    out_dir = Path(benchmark_root or DEFAULT_BENCHMARK_ROOT) / _version_dir(version, lang)
    _ensure_writable(out_dir, force_new_version)

    records = _load_split(lang, "test")
    if not records:
        raise BenchmarkBuildError(f"no test records for language {lang!r}")

    lid_gold = _load_lid_gold(lang)
    reference_rows: list[tuple[str, str, str]] = []
    reference_splits: list[str] = []
    for reference in ("train", "dev"):
        reference_records = _load_split(lang, reference)
        if reference_records:
            reference_splits.append(reference)
        for row in reference_records:
            if isinstance(row.get("text"), str) and row["text"].strip():
                reference_rows.append((reference, str(row.get("msg_id", "")), _normalise(row["text"])))

    seen: dict[str, str] = {text: item_id for _, item_id, text in reference_rows}
    item_ids: set[str] = set()
    exact_duplicates: list[dict[str, str]] = []
    kept: list[dict[str, Any]] = []
    for record in records:
        msg_id = _validate_record(record)
        if msg_id in item_ids:
            raise BenchmarkBuildError(f"duplicate msg_id in test split: {msg_id}")
        item_ids.add(msg_id)
        key = _normalise(record["text"])
        if key in seen:
            exact_duplicates.append({"item_id": msg_id, "matched_with": seen[key]})
            continue
        seen[key] = msg_id
        kept.append({"item_id": msg_id, "text": key, "record": record})
    if not kept:
        raise BenchmarkBuildError("no test records remain after duplicate removal")

    kept.sort(key=lambda item: item["item_id"])

    items: list[dict[str, Any]] = []
    gold: list[dict[str, Any]] = []
    lid_items = 0
    for item in kept:
        record = item["record"]
        try:
            privacy = mask(prepare(record["text"]))
        except FarhangError as exc:
            raise BenchmarkBuildError(
                f"privacy masking failed for {item['item_id']}: {type(exc).__name__}"
            ) from None
        tokens = [token.text for token in tokenize(privacy.masked_text, privacy.offset_map)]
        gold_rows = lid_gold.get(item["item_id"], [])
        labels = _token_labels(item["item_id"], tokens, record, gold_rows)
        if any(label != "IGN" for label in labels):
            lid_items += 1
        items.append(
            {
                "item_id": item["item_id"],
                "pack": pack_name,
                "masked_text": privacy.masked_text,
                "tokens": tokens,
            }
        )
        entities = record.get("entities")
        gold.append(
            {
                "item_id": item["item_id"],
                "lid": labels,
                "intent": record["intent"],
                "urgency": record["urgency"],
                "entities": entities if isinstance(entities, list) else [],
                "writer_id": record["writer_id"],
                "source": "human",
            }
        )

    near_duplicates = _near_duplicate_flags(
        [{"item_id": item["item_id"], "text": item["text"]} for item in kept], reference_rows
    )
    label_counts = dict(sorted(Counter(row["intent"] for row in gold).items()))
    items_bytes = _canonical(items).encode("utf-8")
    gold_bytes = _canonical(gold).encode("utf-8")
    metadata = {
        "version": version,
        "created_at": _created_at([item["record"] for item in kept]),
        "items_sha256": hashlib.sha256(items_bytes).hexdigest(),
        "gold_sha256": hashlib.sha256(gold_bytes).hexdigest(),
        "tokenizer_version": TOKENIZER_VERSION,
        "privacy_version": PRIVACY_VERSION,
        "n_items": len(items),
        "n_writers": len({row["writer_id"] for row in gold}),
        "label_counts": label_counts,
        "kappa": _cohen_kappa(lid_gold, [item["item_id"] for item in kept]),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "items.json").write_bytes(items_bytes)
    (out_dir / "gold.json").write_bytes(gold_bytes)
    _write(out_dir / "benchmark.json", _canonical(metadata))
    _write(
        out_dir / "near_duplicates.json",
        _canonical({"exact_duplicates": exact_duplicates, "near_duplicates": near_duplicates}),
    )

    return {
        "out_dir": out_dir,
        "metadata": metadata,
        "lang": lang,
        "pack": pack_name,
        "items_sha256": metadata["items_sha256"],
        "gold_sha256": metadata["gold_sha256"],
        "n_items": len(items),
        "n_writers": metadata["n_writers"],
        "label_counts": label_counts,
        "kappa": metadata["kappa"],
        "lid_items": lid_items,
        "exact_duplicates": exact_duplicates,
        "near_duplicates": near_duplicates,
        "reference_splits": reference_splits,
        "critical_count": sum(row["urgency"] == "CRITICAL" for row in gold),
        "warnings": _warnings(lang, len(items)),
    }


def _warnings(lang: str, n_items: int) -> list[str]:
    if lang == "ur" and n_items < 150:
        return [
            f"WARNING: only {n_items} Urdish test items (UC-11 wants at least 150). "
            "The owner decides whether to freeze; record the count in Limitations."
        ]
    return []


def _summary_lines(summary: dict[str, Any]) -> list[str]:
    metadata = summary["metadata"]
    counts = " ".join(f"{key}={value}" for key, value in summary["label_counts"].items())
    return [
        (
            f"built benchmark {metadata['version']} ({summary['lang']}, {summary['pack']}): "
            f"items={summary['n_items']} writers={summary['n_writers']} "
            f"critical={summary['critical_count']} lid_items={summary['lid_items']} "
            f"kappa={summary['kappa']}"
        ),
        f"intents: {counts}",
        f"exact_duplicates={len(summary['exact_duplicates'])} "
        f"near_duplicates={len(summary['near_duplicates'])}",
        f"items_sha256={summary['items_sha256']}",
        f"gold_sha256={summary['gold_sha256']}",
        f"wrote {summary['out_dir']}",
    ]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build a digest-frozen Farhang benchmark version.")
    parser.add_argument("--version", required=True, help="Benchmark version, e.g. v1")
    parser.add_argument("--lang", required=True, choices=tuple(PACK_BY_LANG), help="Benchmark language")
    parser.add_argument("--split", default="test", choices=("test",), help="Split to freeze (test only)")
    parser.add_argument("--pack", help="Pack id recorded in items.json (default by language)")
    parser.add_argument(
        "--benchmark-root", type=Path, default=DEFAULT_BENCHMARK_ROOT, help="Directory holding versions"
    )
    parser.add_argument(
        "--force-new-version",
        action="store_true",
        help="Overwrite an existing version directory (owner approval still required)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        summary = build(
            version=args.version,
            lang=args.lang,
            split=args.split,
            pack=args.pack,
            benchmark_root=args.benchmark_root,
            force_new_version=args.force_new_version,
        )
    except FrozenVersionError as exc:
        sys.stderr.write(f"build_benchmark: {exc}\n")
        return 2
    except BenchmarkBuildError as exc:
        sys.stderr.write(f"build_benchmark: {exc}\n")
        return 1
    except (LeakageError, FileNotFoundError, OSError) as exc:
        sys.stderr.write(f"build_benchmark: {exc}\n")
        return 1
    for warning in summary["warnings"]:
        sys.stderr.write(f"build_benchmark: {warning}\n")
    sys.stdout.write("\n".join(_summary_lines(summary)) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
