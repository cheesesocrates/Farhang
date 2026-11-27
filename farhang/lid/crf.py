"""CRF floor model for word-level language ID (ADR-0005).

Feature extraction is shared by training (``scripts/train_lid.py``) and inference so the
two can never drift. Features (DESIGN §5.2 [2]): character n-grams 1-4 with boundary
markers, word shape, length, neighbour tokens, seed-lexicon membership.
"""

from __future__ import annotations

import pickle
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

LABELS: tuple[str, ...] = ("UR", "EN", "OTH")

_DIGIT = re.compile(r"\d")
_ALPHA = re.compile(r"[A-Za-z]")
_NON_ASCII = re.compile(r"[^\x00-\x7f]")


def _shape(tok: str) -> str:
    s = re.sub(r"[A-Z]", "A", tok)
    s = re.sub(r"[a-z]", "a", s)
    s = re.sub(r"\d", "9", s)
    return re.sub(r"(.)\1+", r"\1\1", s)[:8]


def _reduce(tok: str) -> str:
    """Lower-case and squeeze letter runs to at most two (bhaiiii -> bhaii)."""
    return re.sub(r"(.)\1{2,}", r"\1\1", tok.lower())


@dataclass(frozen=True)
class Lexicons:
    """Seed word lists used as membership features. Lower-cased."""

    ur: frozenset[str] = field(default_factory=frozenset)
    en: frozenset[str] = field(default_factory=frozenset)

    @classmethod
    def from_files(cls, ur_path: Path | None, en_path: Path | None) -> Lexicons:
        def read(p: Path | None) -> frozenset[str]:
            if p is None or not p.exists():
                return frozenset()
            words: set[str] = set()
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.startswith("#"):
                    continue
                words.update(w.lower() for w in line.split())
            return frozenset(words)

        return cls(ur=read(ur_path), en=read(en_path))


def _word_feats(tok: str, lex: Lexicons, prefix: str) -> dict[str, Any]:
    low = _reduce(tok)
    f: dict[str, Any] = {
        f"{prefix}w": low,
        f"{prefix}shape": _shape(tok),
        f"{prefix}in_ur": low in lex.ur,
        f"{prefix}in_en": low in lex.en,
    }
    return f


def token_features(tokens: Sequence[str], i: int, lex: Lexicons) -> dict[str, Any]:
    """Feature dict for token ``i`` of a sentence."""
    tok = tokens[i]
    low = _reduce(tok)
    f: dict[str, Any] = {
        "bias": 1.0,
        "len": min(len(tok), 12),
        "is_title": tok[:1].isupper() and tok[1:].islower(),
        "is_upper": tok.isupper() and len(tok) > 1,
        "has_digit": bool(_DIGIT.search(tok)),
        "all_digit": tok.isdigit(),
        "no_alpha": not _ALPHA.search(tok),
        "non_ascii": bool(_NON_ASCII.search(tok)),
        "first": i == 0,
        "last": i == len(tokens) - 1,
    }
    f.update(_word_feats(tok, lex, ""))
    padded = f"<{low}>"
    for n in (1, 2, 3, 4):
        for j in range(len(padded) - n + 1):
            f[f"c{n}:{padded[j:j + n]}"] = 1.0
    for off in (-2, -1, 1, 2):
        k = i + off
        if 0 <= k < len(tokens):
            f.update(_word_feats(tokens[k], lex, f"{off}:"))
        else:
            f[f"{off}:pad"] = True
    return f


def sent_features(tokens: Sequence[str], lex: Lexicons) -> list[dict[str, Any]]:
    return [token_features(tokens, i, lex) for i in range(len(tokens))]


class CrfTagger:
    """Loaded CRF tagger. ``predict`` returns (label, probability) per token over UR/EN/OTH.

    A training label ``IGN`` may exist inside the model; it is never emitted: its
    probability mass is dropped and the remaining labels renormalised.
    """

    def __init__(self, crf: Any, lex: Lexicons) -> None:
        self.crf = crf
        self.lex = lex

    def predict(self, tokens: Sequence[str]) -> list[tuple[str, float]]:
        if not tokens:
            return []
        marg = self.crf.predict_marginals_single(sent_features(tokens, self.lex))
        out: list[tuple[str, float]] = []
        for m in marg:
            probs = {lab: float(m.get(lab, 0.0)) for lab in LABELS}
            z = sum(probs.values()) or 1.0
            lab = max(LABELS, key=lambda x: probs[x])
            out.append((lab, probs[lab] / z))
        return out

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as fh:
            pickle.dump({"crf": self.crf, "ur": sorted(self.lex.ur), "en": sorted(self.lex.en)}, fh)

    @classmethod
    def load(cls, path: Path) -> CrfTagger:
        with path.open("rb") as fh:
            blob = pickle.load(fh)  # noqa: S301 - our own committed artifact, sha256 in model card
        return cls(blob["crf"], Lexicons(ur=frozenset(blob["ur"]), en=frozenset(blob["en"])))
