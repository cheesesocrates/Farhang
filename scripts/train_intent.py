"""Train the intent classifier (WP-M3, UC-17, DESIGN §5.2 [6], §8.5).

Features come from the real pipeline (normalised text + concept hits), so training and
inference share one featurisation. Re-run after any normalisation/concept/pack change.

    python scripts/train_intent.py                       # auto: embed if available, else tfidf
    python scripts/train_intent.py --model tfidf --data data/synthetic/gen_1.jsonl

Outputs: models/intent/banking/{classifier.pkl, model_card.json, calibration.json},
results/learning_curve.json, results/tuning/tau-proposal.json.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import random
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402

from farhang.config import load_config  # noqa: E402
from farhang.errors import LeakageError  # noqa: E402
from farhang.graph.store import MemoryGraphStore  # noqa: E402
from farhang.intent.calibrate import apply_temperature  # noqa: E402
from farhang.intent.classifier import EmbedLrClassifier, HybridLrClassifier, TfidfLrClassifier  # noqa: E402
from farhang.packs import load_all  # noqa: E402
from farhang.pipeline import Pipeline  # noqa: E402
from farhang.types import IntentFeatures, ModelBundle, NumberRules, Pack, PhoneticRules  # noqa: E402

SEED = 13
PKT = timezone(timedelta(hours=5))
ENCODER = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EMBED_SCALE = 1.0  # hybrid: weight of the embedding block (set from --embed-scale)
DEFAULT_DATA = ["data/synthetic/gen_*.jsonl", "data/synthetic/team_*.jsonl", "data/external/*.jsonl", "data/synthetic/noise.jsonl", "data/human/ur/train*.jsonl"]


# ------------------------------------------------------------------ data
def guard(path: Path) -> None:
    """R-01/R-05: never read the benchmark or any test split."""
    rel = path.resolve().as_posix().lower()
    if "/benchmark/" in rel or rel.rsplit("/", 1)[-1].startswith("test"):
        raise LeakageError(f"train_intent: path: refused ({path.name})")


def load_records(patterns: list[str]) -> list[dict]:
    recs, seen = [], set()
    for pat in patterns:
        for f in sorted(glob.glob(str(ROOT / pat))):
            p = Path(f)
            guard(p)
            for line in p.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                key = r["text"].strip().lower()
                if key in seen or not r.get("intent"):
                    continue
                seen.add(key)
                r["_file"] = p.name
                recs.append(r)
    return recs


def bare_pack(pack_id: str) -> Pack:
    return Pack(id=pack_id, version="0.0", languages=(), scripts=(), phonetic=PhoneticRules(substitutions=()),
                thresholds={}, weights=(0.25, 0.25, 0.25, 0.25), slang_map={}, homographs=frozenset(),
                lid_model_path="models/lid/hi-roman-en/crf.pkl", graph=MemoryGraphStore(), gazetteer={},
                numbers=NumberRules(), tuned=False, intent_labels=0)


def featurise(texts: list[str], pack_id: str) -> tuple[list[IntentFeatures], str]:
    cfg = load_config(ROOT)
    packs = load_all(ROOT / "packs", cfg)
    pk = packs.get(pack_id) or bare_pack(pack_id)
    pipe = Pipeline(cfg, {pk.id: pk}, ModelBundle())
    feats = []
    for t in texts:
        r = pipe.understand(t, pk.id)
        counts = Counter(g.lid for g in r.lid_tags)
        n = max(len(r.lid_tags), 1)
        feats.append(IntentFeatures(normalised_text=r.normalised_text, concepts=r.concepts,
                                    entities=r.entities,
                                    lid_mix={k: counts.get(k, 0) / n for k in ("UR", "EN", "OTH")},
                                    pack=pk.id))
    return feats, f"{pk.id}@{pk.version}"


def stratified_split(recs: list[dict], dev_frac: float, rng: random.Random) -> tuple[list[int], list[int]]:
    by = defaultdict(list)
    for i, r in enumerate(recs):
        by[r["intent"]].append(i)
    tr, dv = [], []
    for _, idx in sorted(by.items()):
        rng.shuffle(idx)
        k = max(1, int(round(len(idx) * dev_frac)))
        dv += idx[:k]
        tr += idx[k:]
    return sorted(tr), sorted(dv)


# ------------------------------------------------------------------ metrics
def macro_f1(gold: list[str], pred: list[str]) -> float:
    labs = sorted(set(gold))
    f1 = []
    for lab in labs:
        tp = sum(g == p == lab for g, p in zip(gold, pred))
        fp = sum(p == lab and g != lab for g, p in zip(gold, pred))
        fn = sum(g == lab and p != lab for g, p in zip(gold, pred))
        pr, rc = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
        f1.append(2 * pr * rc / max(pr + rc, 1e-12))
    return sum(f1) / max(len(f1), 1)


def nll(probs: list[dict[str, float]], gold: list[str]) -> float:
    return -sum(math.log(max(p.get(g, 0.0), 1e-12)) for p, g in zip(probs, gold)) / max(len(gold), 1)


def ece(probs: list[dict[str, float]], gold: list[str], bins: int = 15) -> float:
    b: list[list[tuple[float, bool]]] = [[] for _ in range(bins)]
    for p, g in zip(probs, gold):
        top = max(p, key=p.get)
        c = p[top]
        b[min(int(c * bins), bins - 1)].append((c, top == g))
    n = max(len(gold), 1)
    return sum(len(x) / n * abs(sum(c for c, _ in x) / len(x) - sum(ok for _, ok in x) / len(x)) for x in b if x)


def fit_temperature(logits: list[dict[str, float]], gold: list[str]) -> float:
    grid = [round(0.25 + 0.05 * i, 2) for i in range(96)]  # 0.25 .. 5.0
    return min(grid, key=lambda t: nll([apply_temperature(lg, t) for lg in logits], gold))


def tau_proposal(probs: list[dict[str, float]], gold: list[str], handle_ok: set[str], target: float) -> dict:
    rows = []
    for t in [round(0.5 + 0.01 * i, 2) for i in range(50)]:
        sel = [(max(p, key=p.get), g) for p, g in zip(probs, gold)
               if max(p.values()) >= t and max(p, key=p.get) in handle_ok]
        prec = sum(a == b for a, b in sel) / len(sel) if sel else 0.0
        rows.append({"tau": t, "precision": round(prec, 4), "coverage": round(len(sel) / max(len(gold), 1), 4)})
    ok = [r for r in rows if r["precision"] >= target and r["coverage"] > 0]
    best = ok[0] if ok else rows[-1]
    return {"target_precision": target, "proposed_tau": best["tau"], "at_proposed": best, "sweep": rows,
            "note": "dev split of synthetic data; re-run on human dev data before adopting"}


# ------------------------------------------------------------------ training
def train_model(kind: str, feats: list[IntentFeatures], y: list[str], concept_ids: list[str]):
    lr = LogisticRegression(max_iter=3000, C=4.0, random_state=SEED)
    if kind in ("tfidf", "hybrid"):
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True)
        vec.fit([f.normalised_text for f in feats])
        clf = (TfidfLrClassifier(vec, lr, concept_ids, concept_scale=1.0) if kind == "tfidf" else
               HybridLrClassifier(vec, ENCODER, lr, concept_ids, concept_scale=1.0, embed_scale=EMBED_SCALE))
    else:
        clf = EmbedLrClassifier(ENCODER, lr, concept_ids, concept_scale=1.0)
    lr.fit(clf.matrix(feats), y)
    clf.classes = [str(c) for c in lr.classes_]
    return clf


def git_sha() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", nargs="*", default=DEFAULT_DATA)
    ap.add_argument("--pack", default="ur-roman-en")
    ap.add_argument("--model", choices=["auto", "tfidf", "embed", "hybrid"], default="auto")
    ap.add_argument("--embed-scale", type=float, default=1.0, help="hybrid: weight of the embedding block")
    ap.add_argument("--dev-frac", type=float, default=0.15)
    ap.add_argument("--out", type=Path, default=ROOT / "models" / "intent" / "banking")
    ap.add_argument("--no-curve", action="store_true")
    args = ap.parse_args()
    global EMBED_SCALE
    EMBED_SCALE = args.embed_scale
    rng = random.Random(SEED)
    np.random.seed(SEED)

    cfg = load_config(ROOT)
    recs = [r for r in load_records(args.data) if r["intent"] in cfg.intents]
    if len(recs) < 30:
        sys.exit(f"not enough training records ({len(recs)})")
    src = Counter(r.get("source", "?") for r in recs)
    print(f"records={len(recs)} sources={dict(src)} intents={dict(sorted(Counter(r['intent'] for r in recs).items()))}")

    t0 = time.perf_counter()
    feats, pack_version = featurise([r["text"] for r in recs], args.pack)
    print(f"featurised in {time.perf_counter() - t0:.1f}s with {pack_version}")
    y = [r["intent"] for r in recs]
    tr, dv = stratified_split(recs, args.dev_frac, rng)
    concept_ids = sorted(cfg.concepts)
    ftr, ytr = [feats[i] for i in tr], [y[i] for i in tr]
    fdv, ydv = [feats[i] for i in dv], [y[i] for i in dv]

    kinds = ["tfidf", "embed"] if args.model == "auto" else [args.model]
    results = {}
    for kind in kinds:
        try:
            t1 = time.perf_counter()
            clf = train_model(kind, ftr, ytr, concept_ids)
            lg = clf.predict_logits_batch(fdv)
            pred = [max(x, key=x.get) for x in lg]
            acc = sum(p == g for p, g in zip(pred, ydv)) / len(ydv)
            results[kind] = (clf, lg, {"accuracy": round(acc, 4), "macro_f1": round(macro_f1(ydv, pred), 4),
                                       "train_secs": round(time.perf_counter() - t1, 1)})
            print(kind, json.dumps(results[kind][2]))
        except ImportError as exc:
            print(f"{kind}: unavailable ({exc.name})")
    best_kind = max(results, key=lambda k: results[k][2]["macro_f1"])
    clf, lg, dev_m = results[best_kind]

    temp = fit_temperature(lg, ydv)
    before = [apply_temperature(x, 1.0) for x in lg]
    after = [apply_temperature(x, temp) for x in lg]
    calib = {"temperature": temp, "dev_ece_before": round(ece(before, ydv), 4),
             "dev_ece_after": round(ece(after, ydv), 4), "dev_nll_before": round(nll(before, ydv), 4),
             "dev_nll_after": round(nll(after, ydv), 4), "dev_size": len(ydv)}
    print("calibration", json.dumps(calib))

    handle_ok = {i for i, d in cfg.intents.items() if d.action_template}
    # alpha and tau are tuned on the COMBINED score that the router actually sees (ADR-0009/0010)
    from farhang.intent import predict as full_predict
    from farhang.types import ModelBundle as _MB

    bundle = _MB(intent_clf=clf, temperature=temp)
    alpha_rows, best_alpha, best_combined = [], cfg.combine_alpha, None
    for a in [round(0.1 * i, 1) for i in range(11)]:
        c2 = cfg.model_copy(update={"combine_alpha": a})
        res = [full_predict(f, c2, bundle) for f in fdv]
        acc = sum(r.top.intent == g for r, g in zip(res, ydv)) / len(ydv)
        alpha_rows.append({"alpha": a, "dev_accuracy": round(acc, 4)})
        key = (acc, -abs(a - cfg.combine_alpha))
        if best_combined is None or key > best_combined[0]:
            best_combined = (key, a, res)
    assert best_combined is not None
    _, best_alpha, res = best_combined
    print("alpha sweep", json.dumps(alpha_rows), "-> best", best_alpha)
    combined = [{r.top.intent: r.top.confidence} | {x.intent: x.confidence for x in r.alternatives} for r in res]
    tau = tau_proposal(combined, ydv, handle_ok, cfg.target_precision)
    tau["alpha_used"] = best_alpha
    print("tau proposal", tau["proposed_tau"], tau["at_proposed"])
    alpha_prop = {"proposed_alpha": best_alpha, "current_alpha": cfg.combine_alpha, "sweep": alpha_rows,
                  "note": "dev split of synthetic data; re-run on human dev data before adopting"}

    args.out.mkdir(parents=True, exist_ok=True)
    clf.save(args.out / "classifier.pkl")
    (args.out / "calibration.json").write_text(json.dumps(calib, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    curve = []
    if not args.no_curve:
        for n in (250, 500, 1000, len(tr)):
            if n > len(tr):
                continue
            sub = sorted(random.Random(SEED).sample(tr, n))
            c = train_model(best_kind, [feats[i] for i in sub], [y[i] for i in sub], concept_ids)
            pred = [max(x, key=x.get) for x in c.predict_logits_batch(fdv)]
            curve.append({"train_examples": n, "dev_accuracy": round(sum(p == g for p, g in zip(pred, ydv)) / len(ydv), 4),
                          "dev_macro_f1": round(macro_f1(ydv, pred), 4)})
            print("curve", json.dumps(curve[-1]))
        (ROOT / "results").mkdir(exist_ok=True)
        (ROOT / "results" / "learning_curve.json").write_text(json.dumps(
            {"model": best_kind, "dev_size": len(ydv), "data_sources": dict(src), "points": curve,
             "note": "dev split drawn from the same (mostly synthetic) pool; not a benchmark number"},
            indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (ROOT / "results" / "tuning").mkdir(parents=True, exist_ok=True)
    (ROOT / "results" / "tuning" / "alpha-proposal.json").write_text(
        json.dumps(alpha_prop, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (ROOT / "results" / "tuning" / "tau-proposal.json").write_text(json.dumps(tau, indent=2, sort_keys=True) + "\n",
                                                                    encoding="utf-8")

    blob = (args.out / "classifier.pkl").read_bytes()
    card = {
        "name": f"intent-{best_kind}", "domain": "banking", "trained_at": datetime.now(PKT).isoformat(timespec="seconds"),
        "git_sha": git_sha(), "seed": SEED, "featurised_with": pack_version,
        "data_sources": {"human": src.get("human", 0), "synthetic": src.get("synthetic", 0), "noise": src.get("noise", 0),
                         "external": src.get("external", 0)},
        "data_files": sorted({r["_file"] for r in recs}), "train_size": len(tr), "dev_size": len(dv),
        "candidates": {k: v[2] for k, v in results.items()}, "dev_metrics": dev_m, "calibration": calib,
        "external_models": [{"name": ENCODER, "version": "hf-hub", "licence": "Apache-2.0"}] if best_kind in ("embed", "hybrid") else [],
        "size_bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest(),
        "caveat": "dev metrics are on held-out synthetic/noise data; headline numbers come only from the frozen human benchmark",
    }
    (args.out / "model_card.json").write_text(json.dumps(card, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"saved {best_kind} -> {args.out}")


if __name__ == "__main__":
    main()
