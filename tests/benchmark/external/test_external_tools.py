"""External-benchmark tooling: label mapping validity and Dakshina pair construction (WP-V5)."""
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]


def _module(name: str):  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location(name, ROOT / "benchmark" / "external" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def test_banking77_mapping_targets_are_real_intents() -> None:
    b77 = _module("banking77")
    intents = yaml.safe_load((ROOT / "config/intents/banking.yaml").read_text(encoding="utf-8"))
    intents = intents.get("intents") or intents
    assert set(b77.MAPPING.values()) <= set(intents)
    assert "out_of_scope" not in b77.MAPPING.values()


def test_banking77_export_marks_records_external(tmp_path: Path) -> None:
    b77 = _module("banking77")
    labels = tmp_path / "labels.txt"
    labels.write_text("2\n['activate_my_card', 'age_limit']\n", encoding="utf-8")
    train = tmp_path / "train.jsonl"
    train.write_text(json.dumps({"text": "how do I activate my card", "label": 0}) + "\n"
                     + json.dumps({"text": "minimum age?", "label": 1}) + "\n", encoding="utf-8")
    out = tmp_path / "out.jsonl"
    assert b77.export_train(train, labels, out)["written"] == 1
    rec = json.loads(out.read_text(encoding="utf-8").splitlines()[0])
    assert (rec["source"], rec["intent"], rec["lang"]) == ("external", "card_activation_pin", "en")


def test_dakshina_pairs_split_and_labels(tmp_path: Path) -> None:
    dk = _module("dakshina_variants")
    rows = [("ur", "پابندی ہے", "pabandi hai"), ("ur", "پابندی ہے", "paabandi hai"),
            ("ur", "پابندی ہے", "pabandi hai"), ("ur", "پابندی ہے", "paabandi hai"),
            ("hi", "x", "y")]
    path = tmp_path / "r.csv"
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["lang_code", "indic", "roman"])
        w.writerows(rows)
    for by in ("word", "sentence"):
        stats = dk.build(path, tmp_path / by, by=by)
        assert stats["fit"]["same_pairs"] + stats["eval"]["same_pairs"] >= 1
        pairs = (tmp_path / by / "fit_pairs.tsv").read_text(encoding="utf-8") + \
            (tmp_path / by / "eval_pairs.tsv").read_text(encoding="utf-8")
        assert "pabandi\tpaabandi\tsame" in pairs or "paabandi\tpabandi\tsame" in pairs
