"""Train the CRF word-level LID tagger for a pack (WP-E4, UC-17, ADR-0005).

Reads token-level CSV splits (sentence_id,token,token_index,label[,source_row]) with labels
UR/EN/OTH/IGN. IGN tokens stay in the sequence for context; they are excluded from scoring
and never emitted at inference. Hyperparameters (c1, c2) are chosen on the dev split only.

    python scripts/train_lid.py --pack hi-roman-en \
        --train data/lid/splits/train.csv --dev data/lid/splits/valid.csv \
        --test data/lid/splits/test.csv --curve
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import sklearn_crfsuite  # noqa: E402

from farhang.lid.crf import LABELS, CrfTagger, Lexicons, sent_features  # noqa: E402

SEED = 13
PKT = timezone(timedelta(hours=5))


def read_split(path: Path | str) -> list[tuple[list[str], list[str]]]:
    """CSV (sentence_id,token,token_index,label) or JSONL ({tokens, lid}); optional "@a:b" slice."""
    spec = str(path)
    lo = hi = None
    if "@" in spec:
        spec, rng = spec.rsplit("@", 1)
        a, b = rng.split(":")
        lo, hi = (int(a) if a else None), (int(b) if b else None)
    path = Path(spec)
    if path.suffix == ".jsonl":
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8-sig").splitlines() if x.strip()]
        return [(r["tokens"], r["lid"]) for r in rows][lo:hi]
    return _read_csv(path)[lo:hi]


def _read_csv(path: Path) -> list[tuple[list[str], list[str]]]:
    sents: dict[str, list[tuple[int, str, str]]] = defaultdict(list)
    order: list[str] = []
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            sid = row["sentence_id"]
            if sid not in sents:
                order.append(sid)
            sents[sid].append((int(row["token_index"]), row["token"], row["label"]))
    out = []
    for sid in order:
        toks = sorted(sents[sid])
        out.append(([t for _, t, _ in toks], [lab for _, _, lab in toks]))
    return out


def score(gold: list[list[str]], pred: list[list[str]]) -> dict[str, float]:
    tp: dict[str, int] = defaultdict(int)
    fp: dict[str, int] = defaultdict(int)
    fn: dict[str, int] = defaultdict(int)
    correct = total = 0
    for g_s, p_s in zip(gold, pred):
        for g, p in zip(g_s, p_s):
            if g == "IGN":
                continue
            total += 1
            if g == p:
                correct += 1
                tp[g] += 1
            else:
                fp[p] += 1
                fn[g] += 1
    res: dict[str, float] = {"accuracy": correct / max(total, 1), "tokens": float(total)}
    f1s = []
    for lab in LABELS:
        p = tp[lab] / max(tp[lab] + fp[lab], 1)
        r = tp[lab] / max(tp[lab] + fn[lab], 1)
        f = 2 * p * r / max(p + r, 1e-12)
        res[f"{lab}_precision"], res[f"{lab}_recall"], res[f"{lab}_f1"] = p, r, f
        f1s.append(f)
    res["macro_f1"] = sum(f1s) / len(f1s)
    return {k: round(v, 4) for k, v in res.items()}


def fit(data: list[tuple[list[str], list[str]]], lex: Lexicons, c1: float, c2: float,
        max_iter: int) -> sklearn_crfsuite.CRF:
    crf = sklearn_crfsuite.CRF(algorithm="lbfgs", c1=c1, c2=c2, max_iterations=max_iter,
                               all_possible_transitions=True)
    crf.fit([sent_features(t, lex) for t, _ in data], [y for _, y in data])
    return crf


def evaluate(tagger: CrfTagger, data: list[tuple[list[str], list[str]]]) -> dict[str, float]:
    pred = [[lab for lab, _ in tagger.predict(t)] for t, _ in data]
    return score([y for _, y in data], pred)


def git_sha() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--train", nargs="+", required=True)
    ap.add_argument("--dev", nargs="+", required=True)
    ap.add_argument("--test", nargs="*", default=[])
    ap.add_argument("--ur-lex", type=Path, default=ROOT / "data/lid/stage1_resources/roman_urdu_seed.txt")
    ap.add_argument("--en-lex", type=Path, default=ROOT / "data/lid/stage1_resources/english_seed.txt")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--max-iter", type=int, default=150)
    ap.add_argument("--curve", action="store_true", help="learning curve over train_* subsets")
    ap.add_argument("--data-source", default="human", choices=["human", "synthetic", "noise"],
                    help="provenance of the training tokens for the model card")
    args = ap.parse_args()
    random.seed(SEED)

    out = args.out or ROOT / "models" / "lid" / args.pack
    lex = Lexicons.from_files(args.ur_lex, args.en_lex)
    train = [s for f in args.train for s in read_split(f)]
    dev = [s for f in args.dev for s in read_split(f)]
    print(f"train sents={len(train)} dev sents={len(dev)} lex ur={len(lex.ur)} en={len(lex.en)}")

    grid = [(0.05, 0.01), (0.1, 0.05), (0.25, 0.01), (0.1, 0.1)]
    best = None
    search = []
    for c1, c2 in grid:
        t0 = time.perf_counter()
        crf = fit(train, lex, c1, c2, args.max_iter)
        m = evaluate(CrfTagger(crf, lex), dev)
        search.append({"c1": c1, "c2": c2, "dev_macro_f1": m["macro_f1"],
                       "secs": round(time.perf_counter() - t0, 1)})
        print(json.dumps(search[-1]))
        if best is None or m["macro_f1"] > best[0]["macro_f1"]:
            best = (m, crf, c1, c2)
    assert best is not None
    dev_m, crf, c1, c2 = best
    tagger = CrfTagger(crf, lex)
    model_path = out / "crf.pkl"
    tagger.save(model_path)

    test_m = {f: evaluate(tagger, read_split(f)) for f in args.test} if args.test else None

    curve = []
    if args.curve:
        for name in ("train_1000", "train_2000", "train_5000"):
            p = Path(str(args.train[0]).split("@")[0]).parent / f"{name}.csv"
            if p.exists():
                sub = read_split(p)
                m = evaluate(CrfTagger(fit(sub, lex, c1, c2, args.max_iter), lex), dev)
                curve.append({"sentences": len(sub), "dev_macro_f1": m["macro_f1"]})
                print(json.dumps(curve[-1]))
        curve.append({"sentences": len(train), "dev_macro_f1": dev_m["macro_f1"]})

    t_lat = dev[:200]
    t0 = time.perf_counter()
    for toks, _ in t_lat:
        tagger.predict(toks)
    ms_per_sent = (time.perf_counter() - t0) * 1000 / max(len(t_lat), 1)

    blob = model_path.read_bytes()
    n_tokens = sum(len(t) for t, _ in train)
    card = {
        "name": "lid-crf",
        "pack": args.pack,
        "trained_at": datetime.now(PKT).isoformat(timespec="seconds"),
        "git_sha": git_sha(),
        "seed": SEED,
        "data_sources": {"human": sum(len(t) for f in args.train if not str(f).split("@")[0].endswith(".jsonl") for t, _ in read_split(f)),
                         "synthetic": sum(len(t) for f in args.train if str(f).split("@")[0].endswith(".jsonl") for t, _ in read_split(f)),
                         "noise": 0},
        "train_files": [str(f) for f in args.train], "dev_files": [str(f) for f in args.dev],
        "hyperparameters": {"c1": c1, "c2": c2, "max_iterations": args.max_iter, "search": search},
        "dev_metrics": dev_m,
        "test_metrics": test_m,
        "learning_curve": curve,
        "latency_ms_per_sentence": round(ms_per_sent, 3),
        "external_models": [],
        "libraries": [{"name": "sklearn-crfsuite", "version": getattr(sklearn_crfsuite, "__version__", "?")}],
        "size_bytes": len(blob),
        "sha256": hashlib.sha256(blob).hexdigest(),
    }
    (out / "model_card.json").write_text(json.dumps(card, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("DEV", json.dumps(dev_m))
    if test_m:
        print("TEST", json.dumps(test_m))
    print(f"saved {model_path} ({len(blob)} bytes), {ms_per_sent:.2f} ms/sentence")


if __name__ == "__main__":
    main()
