"""External downstream check: does Farhang's preprocessing help an unrelated Roman Urdu task?

RUHSOLD (Rizwan et al., 2020; MIT): Roman Urdu tweets labelled Abusive/Offensive vs Normal by
three annotators (coarse-grained). Its published test split has no labels, so the labelled
validation split is the evaluation set; train is used for fitting only.

The same classifier (TF-IDF + logistic regression, fixed hyper-parameters, no tuning on the
evaluation split) is trained on three views of each tweet:
  raw         the tweet as published (lowercased by the vectoriser)
  masked      after Farhang ingest + privacy masking
  normalised  Farhang `normalised_text` (masking, tokenisation, LID, spelling normalisation)
Macro-F1 with a 1,000-resample bootstrap 95% interval (fixed seed) is reported per view.

  python benchmark/external/ruhsold.py --train <train.jsonl> --eval <validation.jsonl>
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(path: Path) -> list[tuple[str, int]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if r.get("label") is not None and (r.get("tweet") or "").strip():
                rows.append((r["tweet"], int(r["label"])))
    return rows


def _views(texts: list[str]) -> dict[str, list[str]]:
    from farhang import config, intent, packs  # noqa: PLC0415
    from farhang.pipeline import Pipeline  # noqa: PLC0415

    cfg = config.load_config(ROOT)
    pipe = Pipeline(cfg, packs.load_all(cfg.paths.packs, cfg), intent.load_bundle(cfg.paths.models))
    masked, norm = [], []
    for t in texts:
        res = pipe.understand(t, "ur-roman-en")
        masked.append(res.masked_text)
        norm.append(res.normalised_text)
    return {"raw": texts, "masked": masked, "normalised": norm}


def _macro_f1(y: list[int], p: list[int]) -> float:
    from sklearn.metrics import f1_score  # noqa: PLC0415

    return float(f1_score(y, p, average="macro"))


def _ci(y: list[int], p: list[int], n: int = 1000, seed: int = 13) -> tuple[float, float]:
    rng = random.Random(seed)
    idx = list(range(len(y)))
    vals = sorted(_macro_f1([y[i] for i in s], [p[i] for i in s])
                  for s in ([rng.choice(idx) for _ in idx] for _ in range(n)))
    return round(vals[int(0.025 * n)], 4), round(vals[int(0.975 * n)], 4)


def run(train: Path, evalp: Path) -> dict:
    from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: PLC0415
    from sklearn.linear_model import LogisticRegression  # noqa: PLC0415

    tr, ev = _load(train), _load(evalp)
    vtr, vev = _views([t for t, _ in tr]), _views([t for t, _ in ev])
    ytr, yev = [y for _, y in tr], [y for _, y in ev]
    out: dict = {"dataset": "RUHSOLD coarse (train -> validation)", "train": len(tr), "eval": len(ev), "views": {}}
    for feats in ("word", "char"):
        for view in ("raw", "masked", "normalised"):
            vec = (TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2, sublinear_tf=True)
                   if feats == "word" else
                   TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True))
            clf = LogisticRegression(max_iter=2000, C=4.0, class_weight="balanced")
            clf.fit(vec.fit_transform(vtr[view]), ytr)
            pred = [int(x) for x in clf.predict(vec.transform(vev[view]))]
            out["views"][f"{feats}/{view}"] = {"macro_f1": round(_macro_f1(yev, pred), 4), "ci95": _ci(yev, pred),
                                               "vocab": len(vec.vocabulary_)}
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train", type=Path, required=True)
    ap.add_argument("--eval", type=Path, required=True)
    a = ap.parse_args(argv)
    sys.stdout.write(json.dumps(run(a.train, a.eval), indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
