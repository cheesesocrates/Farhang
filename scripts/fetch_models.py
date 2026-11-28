"""Verify the configured default models; optionally fetch an encoder base offline of serving."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ENCODER_BASE = "microsoft/Multilingual-MiniLM-L12-H384"


def _verify(model: Path, card_path: Path) -> None:
    card = json.loads(card_path.read_text(encoding="utf-8"))
    expected = card.get("sha256")
    if not isinstance(expected, str) or len(expected) != 64:
        raise ValueError(f"Missing SHA-256 in {card_path}")
    digest = hashlib.sha256()
    with model.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected.lower():
        raise ValueError(f"SHA-256 mismatch: {model}")
    print(f"Verified {model.relative_to(ROOT)}")


def _verify_defaults() -> None:
    pack_files = sorted((ROOT / "packs").glob("*/pack.yaml"))
    if not pack_files:
        raise ValueError("No configured packs found")
    for pack_file in pack_files:
        pack = yaml.safe_load(pack_file.read_text(encoding="utf-8"))
        lid = pack.get("lid") or {}
        if lid.get("model", "crf") != "crf":
            raise ValueError(f"Unsupported default LID model in {pack_file}")
        path = ROOT / (lid.get("model_path") or f"models/lid/{pack['id']}/crf.pkl")
        _verify(path, path.parent / "model_card.json")
    directory = ROOT / "models" / "intent" / "banking"
    _verify(directory / "classifier.pkl", directory / "model_card.json")
    calibration = json.loads((directory / "calibration.json").read_text(encoding="utf-8"))
    card = json.loads((directory / "model_card.json").read_text(encoding="utf-8"))
    if calibration["temperature"] != card["calibration"]["temperature"]:
        raise ValueError("Calibration temperature differs from model card")
    print("Verified calibration temperature against model card (file has no recorded SHA-256)")


def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--encoder", action="store_true", help="download optional encoder base from Hugging Face")
    parser.add_argument("--revision", help="immutable Hugging Face commit SHA for the encoder base")
    parser.add_argument("--dry-run", action="store_true", help="describe the encoder download without network access")
    args = parser.parse_args()
    try:
        _verify_defaults()
        if args.encoder:
            if not args.revision or len(args.revision) != 40 or any(c not in "0123456789abcdef" for c in args.revision):
                raise ValueError("--encoder requires --revision with a lowercase 40-character commit SHA")
            destination = ROOT / "models" / "encoder-base"
            print(f"{'Would download' if args.dry_run else 'Downloading'} {ENCODER_BASE}@{args.revision} to {destination}")
            if not args.dry_run:
                from huggingface_hub import snapshot_download

                snapshot_download(repo_id=ENCODER_BASE, revision=args.revision, local_dir=destination)
        print("Default model verification complete")
        return 0
    except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
        print(f"Model verification failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(_main())
