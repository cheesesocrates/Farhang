"""Create reproducible, writer- and template-disjoint human data splits."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
import unicodedata

_ROOT = Path(__file__).resolve().parent
_SPLITS = ("train", "dev", "test")


def _normalise(text: str) -> str:
    return " ".join("".join(c for c in text.lower() if not unicodedata.category(c).startswith("P")).split())


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a or b else 1.0


def _grams(text: str) -> set[str]:
    return {text[i:i + 3] for i in range(len(text) - 2)}


def _create(lang: str, seed: int, all_test: bool, root: Path = _ROOT) -> dict:
    records = []
    seen = set()
    with (root / "human" / lang / "messages.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            if (row.get("source") != "human" or row.get("lang") != lang
                    or not isinstance(row.get("writer_id"), str) or not row["writer_id"].strip()
                    or not isinstance(row.get("text"), str) or not row["text"].strip()
                    or not isinstance(row.get("intent"), str) or not row["intent"].strip()
                    or not isinstance(row.get("msg_id"), str) or not row["msg_id"].strip()):
                raise ValueError("Invalid human record")
            key = _normalise(row["text"])
            if not key:
                raise ValueError("Empty normalised message")
            if key not in seen:
                seen.add(key)
                records.append(row)

    # Connected components enforce both writer and explicit template grouping.
    parent = {row["writer_id"]: row["writer_id"] for row in records}
    def find(writer: str) -> str:
        while parent[writer] != writer:
            parent[writer] = parent[parent[writer]]
            writer = parent[writer]
        return writer
    templates = {}
    for row in records:
        template = row.get("template_id")
        if template is not None and template != "":
            if not isinstance(template, str):
                raise ValueError("Invalid template_id")
            writer = row["writer_id"]
            if template in templates:
                parent[find(writer)] = find(templates[template])
            else:
                templates[template] = writer
    groups = defaultdict(list)
    for row in records:
        groups[find(row["writer_id"])].append(row)
    components = [groups[key] for key in sorted(groups)]
    random.Random(seed).shuffle(components)
    # Place large groups first and minimise deviation from target message counts.
    components.sort(key=len, reverse=True)
    assigned = {split: [] for split in _SPLITS}
    targets = dict(zip(_SPLITS, (0.60, 0.15, 0.25)))
    for group in components:
        if all_test:
            chosen = "test"
        else:
            chosen = min(_SPLITS, key=lambda s: sum(
                (len(assigned[t]) + (len(group) if t == s else 0) - targets[t] * len(records)) ** 2
                for t in _SPLITS))
        assigned[chosen].extend(group)

    flags = []
    for i, left_split in enumerate(_SPLITS):
        for right_split in _SPLITS[i + 1:]:
            for left in assigned[left_split]:
                a = _normalise(left["text"])
                for right in assigned[right_split]:
                    b = _normalise(right["text"])
                    char_score = _jaccard(_grams(a), _grams(b)) if len(a) >= 3 and len(b) >= 3 else 0.0
                    word_score = _jaccard(set(a.split()), set(b.split()))
                    if char_score >= 0.8 or word_score >= 0.9:
                        flags.append({"left_split": left_split, "left_msg_id": left["msg_id"],
                                      "right_split": right_split, "right_msg_id": right["msg_id"],
                                      "char_3gram_jaccard": char_score, "word_jaccard": word_score})
    destination = root / "splits" / lang
    destination.mkdir(parents=True, exist_ok=True)
    manifest = {"seed": seed, "writers": {}, "counts_per_intent": {},
                "sha256": {}, "near_duplicates": flags}
    for split in _SPLITS:
        rows = assigned[split]
        content = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows).encode("utf-8")
        (destination / (split + ".jsonl")).write_bytes(content)
        manifest["writers"][split] = sorted({row["writer_id"] for row in rows})
        manifest["counts_per_intent"][split] = dict(sorted(Counter(row["intent"] for row in rows).items()))
        manifest["sha256"][split] = hashlib.sha256(content).hexdigest()
    (destination / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", required=True, choices=("ur", "hi"))
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--all-test", action="store_true")
    args = parser.parse_args()
    _create(args.lang, args.seed, args.all_test or args.lang == "hi")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
