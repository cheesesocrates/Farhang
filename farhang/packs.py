"""STUB (WP-00), owned by WP-E6 after claim. Pack loader (ADR-0008)."""

from __future__ import annotations

from pathlib import Path

import yaml

from farhang.errors import PackError
from farhang.graph.store import MemoryGraphStore
from farhang.types import AppConfig, NumberRules, Pack, PhoneticRules

__all__ = ["NumberRules", "Pack", "PhoneticRules", "load_all", "load_pack", "validate"]


def load_pack(path: Path, cfg: AppConfig) -> Pack:
    """Minimal stub: reads pack.yaml id/version; empty graph."""
    f = path / "pack.yaml"
    if not f.exists():
        raise PackError(f"{f.name}:0: file: missing")
    y = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    return Pack(id=str(y.get("id", path.name)), version=str(y.get("version", "0.0")),
                languages=tuple(y.get("languages", ())), scripts=tuple(y.get("scripts", ())),
                phonetic=PhoneticRules(substitutions=()), thresholds={}, weights=(0.25, 0.25, 0.25, 0.25),
                slang_map={}, homographs=frozenset(), lid_model_path="", graph=MemoryGraphStore(),
                gazetteer={}, numbers=NumberRules(), tuned=False, intent_labels=0)


def load_all(root: Path, cfg: AppConfig) -> dict[str, Pack]:
    out: dict[str, Pack] = {}
    for p in sorted(root.iterdir()) if root.exists() else []:
        if p.is_dir() and not p.name.startswith("_") and (p / "pack.yaml").exists():
            pk = load_pack(p, cfg)
            out[pk.id] = pk
    return out


def validate(path: Path, cfg: AppConfig) -> list[str]:
    return []
