"""Stage 2: word-level language ID. Rules first (ADR-0004), then a trained tagger (ADR-0005).

``pack.lid_model_path`` points at either a CRF file (``.../crf.pkl``) or an encoder
directory (``.../encoder``); the pack loader resolves it from ``pack.yaml: lid.model``.
A relative path is resolved against the repository root. Loaded taggers are cached per
path (read-only inference objects). Without a model, untagged words fall back to EN with
p=0.5 so the pipeline still runs; that fallback is visible in ``LidTag.p``.
"""

from __future__ import annotations

import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from farhang.errors import ModelError
from farhang.lid.rules import rule_tag
from farhang.types import LidSource, LidTag, Pack, Token

_ROOT = Path(__file__).resolve().parents[2]
_CACHE: dict[str, tuple[Any, LidSource] | None] = {}
_LOCK = threading.Lock()


def _resolve(path_str: str) -> Path:
    p = Path(path_str)
    return p if p.is_absolute() else _ROOT / p


def load_tagger(path_str: str) -> tuple[Any, LidSource] | None:
    """Load (and cache) the tagger at ``path_str``; None when no model is configured/present."""
    if not path_str:
        return None
    with _LOCK:
        if path_str in _CACHE:
            return _CACHE[path_str]
        p = _resolve(path_str)
        loaded: tuple[Any, LidSource] | None = None
        try:
            if p.is_file() and p.suffix == ".pkl":
                from farhang.lid.crf import CrfTagger

                loaded = (CrfTagger.load(p), "crf")
            elif p.is_dir() and (p / "labels.json").exists():
                from farhang.lid.encoder import EncoderTagger

                loaded = (EncoderTagger.load(p), "encoder")
            elif p.is_dir() and (p / "crf.pkl").exists():
                from farhang.lid.crf import CrfTagger

                loaded = (CrfTagger.load(p / "crf.pkl"), "crf")
        except Exception as exc:  # noqa: BLE001
            raise ModelError(f"lid: model: failed to load ({type(exc).__name__})") from None
        _CACHE[path_str] = loaded
        return loaded


def tag(tokens: Sequence[Token], pack: Pack) -> list[LidTag]:
    """One LidTag per token, same order (I-1). Rule/override tags win over the model."""
    ruled = [rule_tag(t, pack) for t in tokens]
    if all(r is not None for r in ruled):
        return [r for r in ruled if r is not None]
    tagger = load_tagger(pack.lid_model_path)
    preds: list[tuple[str, float]] | None = None
    source: LidSource = "crf"
    if tagger is not None:
        model, source = tagger
        preds = model.predict([t.text for t in tokens])  # full sentence for context
    out: list[LidTag] = []
    for i, (t, r) in enumerate(zip(tokens, ruled)):
        if r is not None:
            out.append(r)
        elif preds is not None:
            lab, p = preds[i]
            out.append(LidTag(idx=t.idx, lid=lab, p=round(float(p), 4), source=source))  # type: ignore[arg-type]
        else:
            out.append(LidTag(idx=t.idx, lid="EN", p=0.5, source="crf"))
    return out
