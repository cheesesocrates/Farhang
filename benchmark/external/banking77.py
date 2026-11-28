"""External English banking-intent check on Banking77 (PolyAI, CC BY 4.0; human-written queries).

Banking77 has 77 fine-grained intents. Only labels with a clear one-to-one meaning in Farhang's
15 banking intents are mapped (MAPPING); the rest are out of the mapped evaluation. Farhang
never sees Banking77 during the zero-shot run. `export-train` writes the mapped TRAIN split as
training records (source "external") for the adaptation run; the TEST split is never trained on.

  python benchmark/external/banking77.py eval --test <test.jsonl> --labels <labels.txt> [--models <dir>]
  python benchmark/external/banking77.py export-train --train <train.jsonl> --labels <labels.txt> --out <jsonl>
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

MAPPING = {
    "activate_my_card": "card_activation_pin",
    "change_pin": "card_activation_pin",
    "pin_blocked": "card_activation_pin",
    "lost_or_stolen_card": "card_block",
    "compromised_card": "card_block",
    "card_payment_not_recognised": "unauthorized_transaction",
    "cash_withdrawal_not_recognised": "unauthorized_transaction",
    "direct_debit_payment_not_recognised": "unauthorized_transaction",
    "failed_transfer": "transfer_failed",
    "transfer_not_received_by_recipient": "transfer_failed",
    "pending_transfer": "transfer_failed",
    "request_refund": "refund_request",
    "Refund_not_showing_up": "refund_request",
    "transaction_charged_twice": "refund_request",
    "card_payment_fee_charged": "charges_dispute",
    "transfer_fee_charged": "charges_dispute",
    "cash_withdrawal_charge": "charges_dispute",
    "extra_charge_on_statement": "charges_dispute",
    "exchange_charge": "charges_dispute",
    "passcode_forgotten": "login_otp_issue",
}


def _labels(path: Path) -> list[str]:
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.startswith("[")]
    return list(ast.literal_eval(lines[-1]))


def _rows(path: Path, names: list[str]) -> list[tuple[str, str]]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out.append((r["text"], names[int(r["label"])]))
    return out


def evaluate(test: Path, labels: Path, models: Path | None = None, pack: str = "ur-roman-en") -> dict:
    from farhang import config, intent, packs  # noqa: PLC0415
    from farhang.pipeline import Pipeline  # noqa: PLC0415

    cfg = config.load_config(ROOT)
    pipe = Pipeline(cfg, packs.load_all(cfg.paths.packs, cfg), intent.load_bundle(models or cfg.paths.models))
    rows = [(t, MAPPING[n]) for t, n in _rows(test, _labels(labels)) if n in MAPPING]
    ok = handled = handled_ok = crit_gold = crit_hit = 0
    per = defaultdict(Counter)
    confusion = Counter()
    for text, gold in rows:
        res = pipe.understand(text, pack)
        pred = res.intent.top.intent
        ok += pred == gold
        per[gold]["n"] += 1
        per[gold]["ok"] += pred == gold
        if pred != gold:
            confusion[(gold, pred)] += 1
        if res.route.route == "HANDLE":
            handled += 1
            handled_ok += pred == gold
        if gold == "unauthorized_transaction":
            crit_gold += 1
            crit_hit += res.intent.urgency == "CRITICAL"
    n = len(rows)
    return {"dataset": "Banking77 test (mapped subset)", "items": n, "accuracy": round(ok / max(n, 1), 4),
            "handle_coverage": round(handled / max(n, 1), 4),
            "handle_precision": round(handled_ok / max(handled, 1), 4),
            "critical_recall_unauthorized": round(crit_hit / max(crit_gold, 1), 4),
            "per_intent_accuracy": {k: round(v["ok"] / v["n"], 4) for k, v in sorted(per.items())},
            "top_confusions": [[g, p, c] for (g, p), c in confusion.most_common(8)]}


def export_train(train: Path, labels: Path, out: Path) -> dict:
    import yaml  # noqa: PLC0415

    intents = yaml.safe_load((ROOT / "config/intents/banking.yaml").read_text(encoding="utf-8"))
    intents = intents.get("intents") or intents
    urg = {k: v.get("default_urgency") or v.get("urgency") for k, v in intents.items() if isinstance(v, dict)}
    rows = [(t, MAPPING[n]) for t, n in _rows(train, _labels(labels)) if n in MAPPING]
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        for i, (text, gold) in enumerate(rows, 1):
            fh.write(json.dumps({"msg_id": f"b77-{i:06d}", "text": text, "intent": gold, "urgency": urg[gold],
                                 "source": "external", "writer_id": None, "lang": "en",
                                 "collected_at": "2026-11-28T20:00:00+05:00",
                                 "notes": "external: Banking77 train split (CC BY 4.0), label-mapped"},
                                ensure_ascii=False) + "\n")
    return {"written": len(rows), "per_intent": dict(Counter(g for _, g in rows))}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("eval")
    e.add_argument("--test", type=Path, required=True)
    e.add_argument("--labels", type=Path, required=True)
    e.add_argument("--models", type=Path)
    x = sub.add_parser("export-train")
    x.add_argument("--train", type=Path, required=True)
    x.add_argument("--labels", type=Path, required=True)
    x.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    res = evaluate(a.test, a.labels, a.models) if a.cmd == "eval" else export_train(a.train, a.labels, a.out)
    sys.stdout.write(json.dumps(res, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
