"""Fine-tune a multilingual encoder for word-level LID on GPU (WP-E4, DESIGN §5.2 [2] upgrade).

First-subword labelling; IGN and non-first subwords get label -100 (ignored by the loss).
Word embeddings are frozen to fit a 2 GB GPU. Mixed precision when CUDA is available.

    python scripts/train_lid_encoder.py --pack hi-roman-en \
        --train data/lid/splits/train.csv --dev data/lid/splits/valid.csv --test data/lid/splits/test.csv
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402
import torch  # noqa: E402
from transformers import AutoModelForTokenClassification, AutoTokenizer  # noqa: E402

from farhang.lid.encoder import LABELS, EncoderTagger  # noqa: E402
from train_lid import git_sha, read_split, score  # noqa: E402

SEED = 13
PKT = timezone(timedelta(hours=5))
DEFAULT_BASE = "microsoft/Multilingual-MiniLM-L12-H384"


def encode(tok, data, label2id, max_len):
    feats = []
    for words, labels in data:
        enc = tok(words, is_split_into_words=True, truncation=True, max_length=max_len)
        lab, prev = [], None
        for wid in enc.word_ids():
            if wid is None or wid == prev or labels[wid] == "IGN":
                lab.append(-100)
            else:
                lab.append(label2id[labels[wid]])
            prev = wid
        feats.append((enc["input_ids"], enc["attention_mask"], lab))
    return feats


def batches(feats, bs, pad_id, shuffle, rng):
    idx = list(range(len(feats)))
    if shuffle:
        rng.shuffle(idx)
    for i in range(0, len(idx), bs):
        chunk = [feats[j] for j in idx[i:i + bs]]
        n = max(len(c[0]) for c in chunk)
        ids = [c[0] + [pad_id] * (n - len(c[0])) for c in chunk]
        att = [c[1] + [0] * (n - len(c[1])) for c in chunk]
        lab = [c[2] + [-100] * (n - len(c[2])) for c in chunk]
        yield torch.tensor(ids), torch.tensor(att), torch.tensor(lab)


def evaluate(tagger: EncoderTagger, data) -> dict[str, float]:
    pred = [[lab for lab, _ in tagger.predict(w)] for w, _ in data]
    return score([y for _, y in data], pred)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--train", type=Path, required=True)
    ap.add_argument("--dev", type=Path, required=True)
    ap.add_argument("--test", type=Path)
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--tokenizer", default=None, help="defaults to --base (MiniLM uses the XLM-R tokenizer)")
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--bs", type=int, default=16)
    ap.add_argument("--lr", type=float, default=5e-5)
    ap.add_argument("--max-len", type=int, default=128)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    rng = random.Random(SEED)
    dev_name = "cuda" if torch.cuda.is_available() else "cpu"
    out = args.out or ROOT / "models" / "lid" / args.pack / "encoder"

    labels = ["UR", "EN", "OTH"]
    label2id = {lab: i for i, lab in enumerate(labels)}
    tok_name = args.tokenizer or (
        "xlm-roberta-base" if "Multilingual-MiniLM" in args.base else args.base)
    tok = AutoTokenizer.from_pretrained(tok_name)
    model = AutoModelForTokenClassification.from_pretrained(
        args.base, num_labels=len(labels), id2label=dict(enumerate(labels)), label2id=label2id)
    for name, p in model.named_parameters():
        if "word_embeddings" in name:
            p.requires_grad = False
    model.to(dev_name)

    train, dev = read_split(args.train), read_split(args.dev)
    tr = encode(tok, train, label2id, args.max_len)
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.lr,
                            weight_decay=0.01)
    steps = args.epochs * ((len(tr) + args.bs - 1) // args.bs)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.lr, total_steps=steps,
                                                pct_start=0.1, anneal_strategy="linear")
    scaler = torch.amp.GradScaler("cuda", enabled=dev_name == "cuda")

    best_f1, history = -1.0, []
    t_start = time.perf_counter()
    for ep in range(args.epochs):
        model.train()
        tot, n = 0.0, 0
        for ids, att, lab in batches(tr, args.bs, tok.pad_token_id, True, rng):
            ids, att, lab = ids.to(dev_name), att.to(dev_name), lab.to(dev_name)
            with torch.autocast(device_type=dev_name, dtype=torch.float16, enabled=dev_name == "cuda"):
                loss = model(input_ids=ids, attention_mask=att, labels=lab).loss
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt)
            scaler.update()
            sched.step()
            tot += float(loss)
            n += 1
        model.eval()
        m = evaluate(EncoderTagger(model, tok, labels, args.max_len), dev)
        history.append({"epoch": ep + 1, "train_loss": round(tot / max(n, 1), 4), "dev_macro_f1": m["macro_f1"]})
        print(json.dumps(history[-1]), flush=True)
        if m["macro_f1"] > best_f1:
            best_f1, best_m = m["macro_f1"], m
            out.mkdir(parents=True, exist_ok=True)
            model.save_pretrained(str(out))
            tok.save_pretrained(str(out))
            (out / "labels.json").write_text(json.dumps({"labels": labels, "max_len": args.max_len}),
                                             encoding="utf-8")
    train_secs = time.perf_counter() - t_start

    cpu_tagger = EncoderTagger.load(out, device="cpu")
    test_m = evaluate(cpu_tagger, read_split(args.test)) if args.test else None
    sample = dev[:200]
    t0 = time.perf_counter()
    for w, _ in sample:
        cpu_tagger.predict(w)
    ms = (time.perf_counter() - t0) * 1000 / max(len(sample), 1)

    weights = next(p for p in out.iterdir() if p.suffix in (".safetensors", ".bin"))
    blob = weights.read_bytes()
    card = {
        "name": "lid-encoder", "pack": args.pack,
        "trained_at": datetime.now(PKT).isoformat(timespec="seconds"), "git_sha": git_sha(),
        "seed": SEED, "data_sources": {"human": sum(len(w) for w, _ in train), "synthetic": 0, "noise": 0},
        "hyperparameters": {"base": args.base, "tokenizer": tok_name, "epochs": args.epochs, "bs": args.bs,
                            "lr": args.lr, "max_len": args.max_len, "frozen": "word_embeddings",
                            "device": dev_name, "train_secs": round(train_secs, 1)},
        "history": history, "dev_metrics": best_m, "test_metrics": test_m,
        "latency_ms_per_sentence_cpu": round(ms, 2),
        "external_models": [{"name": args.base, "version": "hf-hub", "licence": "MIT"}],
        "size_bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest(),
    }
    (out.parent / "model_card.encoder.json").write_text(json.dumps(card, indent=2, sort_keys=True) + "\n",
                                                        encoding="utf-8")
    print("DEV", json.dumps(best_m))
    if test_m:
        print("TEST", json.dumps(test_m))
    print(f"cpu latency {ms:.1f} ms/sentence; saved {out}")


if __name__ == "__main__":
    main()
