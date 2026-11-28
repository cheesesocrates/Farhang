"""External normalisation benchmark from Dakshina romanized Urdu (Google Research, CC BY-SA 4.0).

Native speakers romanized Urdu Wikipedia sentences. Aligning native-script and romanized tokens
(sentences with equal token counts) gives, for each Urdu word, the set of human romanizations:
real spelling variants. Words are split 50/50 by a hash of the native word into `fit` (may be
used to extend a pack lexicon) and `eval` (never used for fitting).

Pairs: SAME = two different romanizations of the same native word (each attested >= 2 times);
DIFF = romanizations of two different native words that share a phonetic key (hard negatives).

Usage:
  python benchmark/external/dakshina_variants.py build --csv <romanized.csv> --out <dir>
  python benchmark/external/dakshina_variants.py eval --pairs <dir>/eval_pairs.tsv --pack ur-roman-en
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_LATIN = re.compile(r"[^a-z]")
# Arabic-script punctuation, ASCII punctuation and quote marks stripped from native tokens.
_PUNCT_UR = re.compile("[،؛؟۔!-/:-@\\[-`{-~«»]+")


def _split(key: str) -> str:
    return "fit" if int(hashlib.sha256(key.encode("utf-8")).hexdigest(), 16) % 2 == 0 else "eval"


def _groups(csv_path: Path, part: str | None = None) -> tuple[dict[str, Counter], int]:
    """Native word -> romanization counts; with ``part`` only sentences hashed to that half."""
    csv.field_size_limit(10**7)
    groups: dict[str, Counter] = defaultdict(Counter)
    n_sent = 0
    with csv_path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["lang_code"] != "ur":
                continue
            nat = [_PUNCT_UR.sub("", t) for t in row["indic"].split()]
            rom = [_LATIN.sub("", t.lower()) for t in row["roman"].split()]
            if len(nat) != len(rom) or (part and _split(row["indic"]) != part):
                continue
            n_sent += 1
            for a, b in zip(nat, rom):
                if a and len(b) >= 2 and not any(c.isdigit() for c in a):
                    groups[a][b] += 1
    return groups, n_sent


def build(csv_path: Path, out: Path, min_count: int = 2, seed: int = 13, by: str = "word") -> dict:
    """``by="word"``: unseen-word generalisation (fit/eval share no native word).
    ``by="sentence"``: corpus adaptation (fit/eval share no sentence; words may recur)."""
    from farhang import config, packs  # noqa: PLC0415
    from farhang.packs import phonetic_key_for  # noqa: PLC0415

    cfg = config.load_config(ROOT)
    rules = packs.load_pack(ROOT / "packs" / "ur-roman-en", cfg).phonetic
    rng = random.Random(seed)
    out.mkdir(parents=True, exist_ok=True)
    stats: dict = {"source": "Dakshina v1.0 romanized Urdu (CC BY-SA 4.0)", "split_by": by, "min_count": min_count}
    for part in ("fit", "eval"):
        groups, n_sent = _groups(csv_path, part if by == "sentence" else None)
        variants_of = {}
        for nat, cnt in sorted(groups.items()):
            if by == "sentence" or _split(nat) == part:
                forms = sorted(f for f, c in cnt.items() if c >= min_count)
                if forms:
                    variants_of[nat] = forms
        owner: dict[str, str | None] = {}
        for nat, forms in variants_of.items():
            for f in forms:
                owner[f] = None if (f in owner and owner[f] != nat) else nat  # shared romanization: ambiguous
        same = [(forms[i], forms[j], nat) for nat, forms in variants_of.items()
                for i in range(len(forms)) for j in range(i + 1, len(forms))
                if owner.get(forms[i]) and owner.get(forms[j])]
        by_key: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for f, nat in sorted(owner.items()):
            if nat:
                by_key[phonetic_key_for(f, rules)].append((f, nat))
        diff = [(m[i][0], m[j][0]) for m in by_key.values()
                for i in range(len(m)) for j in range(i + 1, len(m)) if m[i][1] != m[j][1]]
        rng.shuffle(diff)
        diff = sorted(diff[: max(len(same), 1)])
        with (out / f"{part}_pairs.tsv").open("w", encoding="utf-8", newline="\n") as fh:
            fh.write("surface_a\tsurface_b\tlabel\tnative\n")
            for a, b, nat in sorted(same):
                fh.write(f"{a}\t{b}\tsame\t{nat}\n")
            for a, b in diff:
                fh.write(f"{a}\t{b}\tdifferent\t-\n")
        (out / f"{part}_groups.json").write_text(json.dumps(variants_of, ensure_ascii=False, sort_keys=True),
                                                 encoding="utf-8")
        stats[part] = {"sentences": n_sent, "native_words": len(variants_of), "same_pairs": len(same),
                       "different_pairs": len(diff)}
    (out / "stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    return stats


def evaluate(pairs: Path, pack_id: str, root: Path = ROOT) -> dict:
    from farhang import config, packs  # noqa: PLC0415
    from farhang.normalise import normalise  # noqa: PLC0415
    from farhang.types import LidTag, Token  # noqa: PLC0415

    cfg = config.load_config(root)
    pk = packs.load_pack(root / "packs" / pack_id, cfg)
    cache: dict[str, tuple[str, str]] = {}

    def canon(s: str) -> tuple[str, str]:
        if s not in cache:
            t = Token(idx=0, text=s, start=0, end=len(s), kind="word")
            n = normalise([t], [LidTag(idx=0, lid="UR", p=1.0, source="crf")], pk)[0]
            cache[s] = (n.norm.lower(), n.method)
        return cache[s]

    tp = fp = fn = tn = 0
    surfaces: set[str] = set()
    for line in pairs.read_text(encoding="utf-8").splitlines()[1:]:
        a, b, lab, _ = line.split("\t")
        surfaces.update((a, b))
        same = canon(a)[0] == canon(b)[0]
        if lab == "same":
            tp += same
            fn += not same
        else:
            fp += same
            tn += not same
    unknown = sum(1 for s in surfaces if canon(s)[1] == "unknown_variant")
    p = tp / max(tp + fp, 1)
    r = tp / max(tp + fn, 1)
    return {"pack": pack_id, "same_pairs": tp + fn, "different_pairs": fp + tn, "recall": round(r, 4),
            "precision": round(p, 4), "f1": round(2 * p * r / max(p + r, 1e-9), 4),
            "different_kept_apart": round(tn / max(tn + fp, 1), 4),
            "unknown_surface_rate": round(unknown / max(len(surfaces), 1), 4), "surfaces": len(surfaces)}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--csv", type=Path, required=True)
    b.add_argument("--out", type=Path, required=True)
    b.add_argument("--by", choices=["word", "sentence"], default="word")
    e = sub.add_parser("eval")
    e.add_argument("--pairs", type=Path, required=True)
    e.add_argument("--pack", default="ur-roman-en")
    a = ap.parse_args(argv)
    res = build(a.csv, a.out, by=a.by) if a.cmd == "build" else evaluate(a.pairs, a.pack)
    sys.stdout.write(json.dumps(res, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
