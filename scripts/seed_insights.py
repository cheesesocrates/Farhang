"""Replay explicitly split train/dev JSONL messages into the insights store."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _safe_path(path: Path) -> Path:
    path = path.resolve(strict=True)
    parts = [part.casefold() for part in path.parts]
    if "benchmark" in parts:
        raise ValueError("benchmark paths are forbidden")
    for index in range(len(parts) - 1):
        if parts[index:index + 2] == ["data", "human"] and any(p.startswith("test") for p in parts[index + 2:]):
            raise ValueError("human test paths are forbidden")
    return path


def _read_input(path: Path, writers: dict[str, str]) -> list[dict]:
    records = []
    with _safe_path(path).open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or row.get("split") not in ("train", "dev") or not isinstance(row.get("text"), str):
                raise ValueError("each input row requires text and a train/dev split")
            if row.get("source") == "human":
                writer = row.get("writer_id")
                if not isinstance(writer, str) or writers.get(writer) != row["split"]:
                    raise ValueError("human writer must match the trusted split manifest")
            elif row.get("source") not in ("synthetic", "noise"):
                raise ValueError("unknown input source")
            records.append(row)
    return records


def main() -> None:
    """Validate all input before replaying messages through the local pipeline."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSONL rows with text, source and train/dev split")
    parser.add_argument("--pack", required=True, help="installed language pack ID")
    parser.add_argument("--writers", type=Path, help="trusted JSON mapping of writer IDs to splits; required for human rows")
    parser.add_argument("--root", type=Path, default=_ROOT, help="configuration and pack root")
    args = parser.parse_args()
    writers = {}
    if args.writers:
        with _safe_path(args.writers).open(encoding="utf-8") as stream:
            writers = json.load(stream)
        if not isinstance(writers, dict):
            parser.error("writer manifest must be a JSON object")
    rows = _read_input(args.input, writers)
    from farhang.config import load_config
    from farhang.insights import JsonlSink
    from farhang.packs import load_all
    from farhang.pipeline import Pipeline
    from farhang.types import ModelBundle

    cfg = load_config(args.root)
    pipeline = Pipeline(cfg, load_all(cfg.paths.packs, cfg), ModelBundle())
    sink = JsonlSink(cfg, source="replay")
    for row in rows:
        sink.write(pipeline.understand(row["text"], args.pack), None)
    print(f"Replayed {len(rows)} train/dev records.")


if __name__ == "__main__":
    main()
