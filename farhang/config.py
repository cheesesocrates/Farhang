"""Load and validate shared configuration (``config/*.yaml``) into ``AppConfig`` (ADR-0020).

Formats are defined in ``config/CONTRACT.md``; ``config/schemas/*.json`` document them as
JSON Schema. Validation here is hand-written (no jsonschema dependency) and fails fast with
``ConfigError("<file>: <field>: <problem>")``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from farhang.errors import ConfigError
from farhang.types import AppConfig, IntentDef, RuntimePaths

__all__ = ["AppConfig", "IntentDef", "RuntimePaths", "load_config", "runtime_paths"]

_URGENCIES = {"CRITICAL", "HIGH", "NORMAL"}


def _read(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ConfigError(f"{path.name}: file: missing")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path.name}: yaml: parse error at {getattr(exc, 'problem_mark', '?')}") from None
    if not isinstance(data, dict):
        raise ConfigError(f"{path.name}: root: must be a mapping")
    return data


def _need(data: dict[str, Any], key: str, typ: type | tuple[type, ...], where: str) -> Any:
    if key not in data:
        raise ConfigError(f"{where}: {key}: missing")
    val = data[key]
    if not isinstance(val, typ) or (typ in (int, float, (int, float)) and isinstance(val, bool)):
        raise ConfigError(f"{where}: {key}: wrong type")
    return val


def runtime_paths(root: Path, config_dir: Path | None = None) -> RuntimePaths:
    root = root.resolve()
    return RuntimePaths(root=root, config=(config_dir or root / "config").resolve(),
                        state=root / "state", models=root / "models", packs=root / "packs",
                        results=root / "results")


def load_config(root: Path, config_dir: Path | None = None) -> AppConfig:
    """Load ``<root>/config`` (or ``config_dir``) and validate cross references."""
    paths = runtime_paths(root, config_dir)
    cdir = paths.config

    cy = _read(cdir / "concepts.yaml")
    where = "concepts.yaml"
    concepts_raw = _need(cy, "concepts", dict, where)
    concepts: dict[str, dict[str, str]] = {}
    for cid, gl in concepts_raw.items():
        if not isinstance(cid, str) or not cid.isupper():
            raise ConfigError(f"{where}: concepts.{cid}: id must be UPPER_SNAKE")
        if not isinstance(gl, dict) or not {"gloss_en", "gloss_ur"} <= set(gl):
            raise ConfigError(f"{where}: concepts.{cid}: needs gloss_en and gloss_ur")
        concepts[cid] = {k: str(v) for k, v in gl.items()}

    def known(ids: Any, field: str, file: str) -> list[str]:
        if not isinstance(ids, list):
            raise ConfigError(f"{file}: {field}: must be a list")
        for c in ids:
            if c not in concepts:
                raise ConfigError(f"{file}: {field}: unknown concept {c}")
        return [str(c) for c in ids]

    fraud = frozenset(known(_need(cy, "fraud_concepts", list, where), "fraud_concepts", where))
    pairs = []
    for i, pr in enumerate(_need(cy, "fraud_pairs", list, where)):
        pairs.append(frozenset(known(pr, f"fraud_pairs[{i}]", where)))
    high = frozenset(known(_need(cy, "high_concepts", list, where), "high_concepts", where))

    intent_files = sorted((cdir / "intents").glob("*.yaml"))
    if not intent_files:
        raise ConfigError("intents/: file: no intent files")
    intents: dict[str, IntentDef] = {}
    alpha: float | None = None
    for f in intent_files:
        iy = _read(f)
        w = f"intents/{f.name}"
        comb = _need(iy, "combine", dict, w)
        a = _need(comb, "alpha", (int, float), f"{w}: combine")
        if not 0.0 <= float(a) <= 1.0:
            raise ConfigError(f"{w}: combine.alpha: must be in [0,1]")
        alpha = float(a)
        for iid, d in _need(iy, "intents", dict, w).items():
            wi = f"{w}: intents.{iid}"
            if not isinstance(d, dict):
                raise ConfigError(f"{wi}: must be a mapping")
            urg = _need(d, "default_urgency", str, wi)
            if urg not in _URGENCIES:
                raise ConfigError(f"{wi}: default_urgency: invalid value")
            tmpl = d.get("action_template", "")
            if not isinstance(tmpl, str):
                raise ConfigError(f"{wi}: action_template: must be a string")
            sig = d.get("signature") or {}
            req = [frozenset(known(alt, "signature.required", wi)) for alt in sig.get("required") or []]
            opt = frozenset(known(sig.get("optional") or [], "signature.optional", wi))
            if iid in intents:
                raise ConfigError(f"{wi}: id: duplicate intent")
            intents[iid] = IntentDef(id=iid, default_urgency=urg, action_template=tmpl,
                                     signature_required=tuple(req), signature_optional=opt)
    if "out_of_scope" not in intents:
        raise ConfigError("intents/: out_of_scope: required intent missing")

    ry = _read(cdir / "router.yaml")
    w = "router.yaml"
    tau = float(_need(ry, "tau", (int, float), w))
    tp = float(_need(ry, "target_precision", (int, float), w))
    if not (0 <= tau <= 1 and 0 <= tp <= 1):
        raise ConfigError(f"{w}: tau/target_precision: must be in [0,1]")
    mpc = _need(ry, "max_payload_chars", int, w)
    pid = _need(ry, "llm_system_prompt_id", str, w)

    assert alpha is not None
    return AppConfig(concepts=concepts, fraud_concepts=fraud, fraud_pairs=tuple(pairs),
                     high_concepts=high, intents=intents, combine_alpha=alpha, tau=tau,
                     target_precision=tp, max_payload_chars=mpc, llm_system_prompt_id=pid,
                     paths=paths)
