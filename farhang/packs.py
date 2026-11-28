"""Language pack loader and validator (WP-E6, ADR-0008, packs/CONTRACT.md).

A pack is data: ``pack.yaml`` plus TSV/YAML resources. ``load_pack`` builds a ``Pack`` with a
``MemoryGraphStore`` from the seed lexicon, phrases and phonetic keys (or from
``build/graph.json`` once WP-G1's build exists). ``validate`` returns every problem found as
``"<file>:<line>: <field>: <problem>"``; an empty list means valid.

CLI: ``python -m farhang.packs validate <pack_id> [--root <repo>]``
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, get_args

import yaml

from farhang.errors import PackError
from farhang.graph.store import MemoryGraphStore, overlay_path
from farhang.log import get_logger
from farhang.types import (AppConfig, EdgeSource, EntityType, Lid, NumberRules, OverlayEdge, Pack,
                           PhoneticRules)

_LOG = get_logger(__name__)

__all__ = ["NumberRules", "Pack", "PhoneticRules", "load_all", "load_pack", "phonetic_key_for", "validate"]

_REQUIRED = ("pack.yaml", "seed_lexicon.tsv", "homographs.txt", "phrases.tsv", "gazetteer.tsv", "numbers.yaml")
_LIDS = set(get_args(Lid))
_ETYPES = set(get_args(EntityType))
_VOWELS = set("aeiou")


def phonetic_key_for(surface: str, rules: PhoneticRules) -> str:
    """DESIGN §6.2.1 key, used to index clusters at load time (mirrors WP-E5's phonetic_key)."""
    s = surface.lower()
    s = re.sub(r"(.)\1{%d,}" % rules.max_repeat, lambda m: m.group(1) * rules.max_repeat, s)
    for a, b in rules.substitutions:
        s = s.replace(a, b)
    if not s:
        return s
    head, tail = (s[0], s[1:]) if rules.keep_first_letter else ("", s)
    return head + "".join(ch for ch in tail if ch not in _VOWELS)


def _rows(path: Path, ncols: int, errors: list[str] | None) -> list[tuple[int, list[str]]]:
    out: list[tuple[int, list[str]]] = []
    if not path.exists():
        return out
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        cols = [c.strip() for c in line.split("\t")]
        if n == 1 and cols and cols[0].lower() in {"surface", "canonical", "canonical_phrase", "phrase"}:
            continue  # header row
        if len(cols) < ncols:
            if errors is not None:
                errors.append(f"{path.name}:{n}: columns: expected {ncols}, got {len(cols)}")
            continue
        out.append((n, cols))
    return out


def _yaml(path: Path, errors: list[str]) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        errors.append(f"{path.name}:0: yaml: cannot parse")
        return {}
    if not isinstance(data, dict):
        errors.append(f"{path.name}:0: root: must be a mapping")
        return {}
    return data


def _check(path: Path, cfg: AppConfig) -> tuple[list[str], dict[str, Any]]:
    """Validate a pack folder; returns (errors, parsed parts)."""
    errors: list[str] = []
    for f in _REQUIRED:
        if not (path / f).exists():
            errors.append(f"{f}:0: file: missing")
    if not (path / "pack.yaml").exists():
        return errors, {}
    y = _yaml(path / "pack.yaml", errors)
    for key in ("id", "version", "languages", "scripts", "phonetic", "thresholds", "weights"):
        if key not in y:
            errors.append(f"pack.yaml:0: {key}: missing")
    if y.get("id") is not None and str(y.get("id")) != path.name:
        errors.append(f"pack.yaml:0: id: must equal folder name {path.name!r}")
    w = y.get("weights", [0.25] * 4)
    if not (isinstance(w, list) and len(w) == 4 and all(isinstance(x, (int, float)) for x in w)):
        errors.append("pack.yaml:0: weights: must be four numbers")
    ph = y.get("phonetic") or {}
    subs = ph.get("substitutions") or []
    if not all(isinstance(s, list) and len(s) == 2 for s in subs):
        errors.append("pack.yaml:0: phonetic.substitutions: must be [from, to] pairs")
    lid_cfg = y.get("lid") or {}
    for pat in lid_cfg.get("laughter") or []:
        try:
            re.compile(pat)
        except re.error:
            errors.append(f"pack.yaml:0: lid.laughter: invalid regex {pat!r}")

    homographs = {ln.strip().lower() for _, ln in
                  ((n, line) for n, line in enumerate((path / "homographs.txt").read_text(encoding="utf-8").splitlines())
                   if (path / "homographs.txt").exists())
                  if ln.strip() and not ln.lstrip().startswith("#")} if (path / "homographs.txt").exists() else set()

    seed: dict[str, tuple[str, str]] = {}
    for n, cols in _rows(path / "seed_lexicon.tsv", 3, errors):
        surface, canonical, lid = cols[0].lower(), cols[1].lower(), cols[2].upper()
        if lid not in _LIDS:
            errors.append(f"seed_lexicon.tsv:{n}: lid: invalid value {cols[2]!r}")
            continue
        if surface in seed and seed[surface][0] != canonical and surface not in homographs:
            errors.append(f"seed_lexicon.tsv:{n}: surface: {surface!r} maps to two canonicals")
        seed.setdefault(surface, (canonical, lid))

    phrases: dict[str, list[str]] = {}
    for n, cols in _rows(path / "phrases.tsv", 2, errors):
        concepts = [c.strip() for c in cols[1].split(",") if c.strip()]
        for c in concepts:
            if c not in cfg.concepts:
                errors.append(f"phrases.tsv:{n}: concept: unknown id {c!r}")
        phrases.setdefault(" ".join(cols[0].lower().split()), [])
        for c in concepts:
            if c in cfg.concepts and c not in phrases[" ".join(cols[0].lower().split())]:
                phrases[" ".join(cols[0].lower().split())].append(c)

    gaz: dict[str, tuple[str, str]] = {}
    for n, cols in _rows(path / "gazetteer.tsv", 3, errors):
        if cols[2] not in _ETYPES:
            errors.append(f"gazetteer.tsv:{n}: type: invalid entity type {cols[2]!r}")
            continue
        gaz[" ".join(cols[0].lower().split())] = (cols[1], cols[2])

    nums = _yaml(path / "numbers.yaml", errors) if (path / "numbers.yaml").exists() else {}
    try:
        numbers = NumberRules(digits={str(k).lower(): int(v) for k, v in (nums.get("digits") or {}).items()},
                              multipliers={str(k).lower(): int(v) for k, v in (nums.get("multipliers") or {}).items()},
                              currency_markers=tuple(str(x).lower() for x in nums.get("currency_markers") or ()),
                              relative_days={str(k).lower(): int(v) for k, v in (nums.get("relative_days") or {}).items()})
    except (TypeError, ValueError):
        errors.append("numbers.yaml:0: values: must be integers")
        numbers = NumberRules()

    return errors, {"y": y, "seed": seed, "phrases": phrases, "gaz": gaz, "numbers": numbers,
                    "homographs": homographs, "subs": subs, "ph": ph, "lid": lid_cfg}


def validate(path: Path, cfg: AppConfig) -> list[str]:
    """All problems in the pack at ``path``; empty list == valid."""
    return _check(path, cfg)[0]


def _build_graph(parts: dict[str, Any], rules: PhoneticRules) -> MemoryGraphStore:
    seed: dict[str, tuple[str, str]] = parts["seed"]
    variants: dict[str, tuple[str, float, EdgeSource]] = {}
    keys: dict[str, list[str]] = {}
    for surface, (canonical, lid) in seed.items():
        cid = f"{lid}:{canonical}"
        variants[surface] = (cid, 1.0, "seed")
        variants.setdefault(canonical, (cid, 1.0, "seed"))
    for cid in sorted({v[0] for v in variants.values()}):
        if cid.startswith("UR:"):
            k = phonetic_key_for(cid[3:], rules)
            keys.setdefault(k, [])
            if cid not in keys[k]:
                keys[k].append(cid)
    expresses = {ph: [(c, 1.0, "seed") for c in cs] for ph, cs in parts["phrases"].items() if cs}
    # Guidelines rule 3: bank/wallet/brand names are OTH. Only single-token Latin aliases that are
    # not also ordinary lexicon words become context-free LID overrides ("easypaisa", "hbl").
    overrides = {alias: "OTH" for alias in parts["gaz"]
                 if " " not in alias and len(alias) > 2 and alias.isascii() and alias.isalpha()
                 and alias not in seed and alias not in parts["homographs"]}
    return MemoryGraphStore(variants=variants, expresses=expresses, keys=keys,  # type: ignore[arg-type]
                            overrides=overrides)  # type: ignore[arg-type]


def _replay_overlay(store: MemoryGraphStore, cfg: AppConfig, pack_id: str) -> int:
    """Re-apply human feedback edges from the append-only overlay (ADR-0017); bad lines are skipped."""
    path = overlay_path(cfg, pack_id)
    if not path.exists():
        return 0
    applied = skipped = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            edge = OverlayEdge.model_validate_json(line)
            if edge.pack != pack_id:
                continue
            store.add_edge(edge)
            applied += 1
        except ValueError:
            skipped += 1
    if skipped:
        _LOG.warning("overlay lines skipped", extra={"stage": "packs", "pack": pack_id, "skipped": skipped})
    return applied


def load_pack(path: Path, cfg: AppConfig) -> Pack:
    """Load and validate one pack; raises PackError listing the first problems."""
    errors, parts = _check(path, cfg)
    if errors:
        raise PackError("; ".join(errors[:5]) + (f" (+{len(errors) - 5} more)" if len(errors) > 5 else ""))
    y = parts["y"]
    ph = parts["ph"]
    rules = PhoneticRules(max_repeat=int(ph.get("max_repeat", 2)),
                          substitutions=tuple((str(a), str(b)) for a, b in parts["subs"]),
                          keep_first_letter=bool(ph.get("keep_first_letter", True)))
    lid_cfg = parts["lid"]
    model_path = str(lid_cfg.get("model_path") or "").split("#")[0].strip()
    if not model_path:
        model_path = f"models/lid/{y['id']}/crf.pkl"
    graph = _build_graph(parts, rules)
    _replay_overlay(graph, cfg, str(y["id"]))
    return Pack(
        id=str(y["id"]), version=str(y["version"]),
        languages=tuple(str(x) for x in y.get("languages", ())),
        scripts=tuple(str(x) for x in y.get("scripts", ())),
        phonetic=rules,
        thresholds={str(k): float(v) for k, v in (y.get("thresholds") or {}).items()},
        weights=tuple(float(x) for x in y["weights"]),  # type: ignore[arg-type]
        slang_map={str(k).lower(): str(v) for k, v in (y.get("slang_map") or {}).items()},
        homographs=frozenset(parts["homographs"]),
        lid_model_path=model_path,
        graph=graph,
        gazetteer=dict(parts["gaz"]),
        numbers=parts["numbers"],
        tuned=bool(y.get("tuned", False)),
        intent_labels=int(y.get("intent_labels", 0)),
        laughter_patterns=tuple(str(p) for p in lid_cfg.get("laughter") or ()),
    )


def load_all(root: Path, cfg: AppConfig) -> dict[str, Pack]:
    """Load every pack folder under ``root`` (folders starting with ``_`` are skipped)."""
    out: dict[str, Pack] = {}
    for p in sorted(root.iterdir()) if root.exists() else []:
        if p.is_dir() and not p.name.startswith("_") and (p / "pack.yaml").exists():
            pk = load_pack(p, cfg)
            out[pk.id] = pk
    return out


def _main(argv: list[str], out: Callable[[str], Any] = sys.stdout.write) -> int:
    from farhang.config import load_config

    if len(argv) < 2 or argv[0] != "validate":
        out("usage: python -m farhang.packs validate <pack_id> [--root <repo>]\n")
        return 2
    root = Path(argv[argv.index("--root") + 1]) if "--root" in argv else Path.cwd()
    cfg = load_config(root)
    errs = validate(root / "packs" / argv[1], cfg)
    for e in errs:
        out(e + "\n")
    out(f"{argv[1]}: {'OK' if not errs else f'{len(errs)} error(s)'}\n")
    return 0 if not errs else 1


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
