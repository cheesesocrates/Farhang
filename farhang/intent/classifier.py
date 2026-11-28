"""Intent classifier implementations (WP-M3, FR-16, ADR-0009).

Two ``IntentClassifier`` implementations share one featuriser:

* ``EmbedLrClassifier``: multilingual MiniLM sentence embedding of the normalised text,
  concatenated with concept indicators, into a logistic regression (DESIGN §5.2 [6] floor).
* ``TfidfLrClassifier``: character n-gram TF-IDF + concept indicators into a logistic
  regression (fallback when no sentence encoder is available).

``predict_logits`` returns natural-log probabilities per intent (uncalibrated); the
calibration temperature is applied by ``farhang.intent`` (WP-M4).
"""

from __future__ import annotations

import os
import pickle
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from farhang.types import IntentClassifier, IntentFeatures

__all__ = ["EmbedLrClassifier", "HybridLrClassifier", "IntentClassifier", "TfidfLrClassifier", "load_classifier"]

_ENCODERS: dict[str, Any] = {}


def concept_vector(features: IntentFeatures, concept_ids: Sequence[str]) -> np.ndarray:
    present = {c.concept: max(c.weight, 0.0) for c in features.concepts}
    return np.array([present.get(c, 0.0) for c in concept_ids], dtype=np.float32)


def _encoder(name: str) -> Any:
    if name not in _ENCODERS:
        from sentence_transformers import SentenceTransformer

        # CPU by default (serving); FARHANG_ENCODER_DEVICE=cuda speeds up offline training.
        _ENCODERS[name] = SentenceTransformer(name, device=os.environ.get("FARHANG_ENCODER_DEVICE", "cpu"))
    return _ENCODERS[name]


class _LrBase:
    kind = "base"

    def __init__(self, lr: Any, concept_ids: Sequence[str], concept_scale: float) -> None:
        self.lr = lr
        self.concept_ids = list(concept_ids)
        self.concept_scale = concept_scale
        self.classes = [str(c) for c in getattr(lr, "classes_", [])]

    def _text_matrix(self, texts: list[str]) -> Any:
        raise NotImplementedError

    def matrix(self, feats: Sequence[IntentFeatures]) -> Any:
        from scipy import sparse

        text = self._text_matrix([f.normalised_text for f in feats])
        conc = np.stack([concept_vector(f, self.concept_ids) for f in feats]) * self.concept_scale
        if sparse.issparse(text):
            return sparse.hstack([text, sparse.csr_matrix(conc)]).tocsr()
        return np.hstack([text, conc])

    def predict_logits_batch(self, feats: Sequence[IntentFeatures]) -> list[dict[str, float]]:
        lp = self.lr.predict_log_proba(self.matrix(feats))
        return [{c: float(v) for c, v in zip(self.classes, row)} for row in lp]

    def predict_logits(self, features: IntentFeatures) -> dict[str, float]:
        return self.predict_logits_batch([features])[0]

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as fh:
            pickle.dump(self._state(), fh)

    def _state(self) -> dict[str, Any]:
        raise NotImplementedError


class TfidfLrClassifier(_LrBase):
    kind = "tfidf_lr"

    def __init__(self, vec: Any, lr: Any, concept_ids: Sequence[str], concept_scale: float = 1.0) -> None:
        super().__init__(lr, concept_ids, concept_scale)
        self.vec = vec

    def _text_matrix(self, texts: list[str]) -> Any:
        return self.vec.transform(texts)

    def _state(self) -> dict[str, Any]:
        return {"kind": self.kind, "vec": self.vec, "lr": self.lr, "concept_ids": self.concept_ids,
                "concept_scale": self.concept_scale}


class EmbedLrClassifier(_LrBase):
    kind = "embed_lr"

    def __init__(self, encoder_name: str, lr: Any, concept_ids: Sequence[str],
                 concept_scale: float = 1.0) -> None:
        super().__init__(lr, concept_ids, concept_scale)
        self.encoder_name = encoder_name

    def _text_matrix(self, texts: list[str]) -> Any:
        return _encoder(self.encoder_name).encode(texts, batch_size=64, normalize_embeddings=True,
                                                  show_progress_bar=False)

    def _state(self) -> dict[str, Any]:
        return {"kind": self.kind, "encoder": self.encoder_name, "lr": self.lr,
                "concept_ids": self.concept_ids, "concept_scale": self.concept_scale}


class HybridLrClassifier(_LrBase):
    """Character n-gram TF-IDF and sentence embeddings side by side, plus concepts, in one LR."""

    kind = "hybrid_lr"

    def __init__(self, vec: Any, encoder_name: str, lr: Any, concept_ids: Sequence[str],
                 concept_scale: float = 1.0, embed_scale: float = 1.0) -> None:
        super().__init__(lr, concept_ids, concept_scale)
        self.vec = vec
        self.encoder_name = encoder_name
        self.embed_scale = embed_scale

    def _text_matrix(self, texts: list[str]) -> Any:
        from scipy import sparse

        emb = _encoder(self.encoder_name).encode(texts, batch_size=64, normalize_embeddings=True,
                                                 show_progress_bar=False)
        return sparse.hstack([self.vec.transform(texts), sparse.csr_matrix(emb * self.embed_scale)]).tocsr()

    def _state(self) -> dict[str, Any]:
        return {"kind": self.kind, "vec": self.vec, "encoder": self.encoder_name, "lr": self.lr,
                "concept_ids": self.concept_ids, "concept_scale": self.concept_scale,
                "embed_scale": self.embed_scale}


def load_classifier(path: Path) -> _LrBase:
    with path.open("rb") as fh:
        st = pickle.load(fh)  # noqa: S301 - our own artifact; sha256 in model card
    if st["kind"] == "tfidf_lr":
        return TfidfLrClassifier(st["vec"], st["lr"], st["concept_ids"], st["concept_scale"])
    if st["kind"] == "hybrid_lr":
        return HybridLrClassifier(st["vec"], st["encoder"], st["lr"], st["concept_ids"], st["concept_scale"],
                                  st.get("embed_scale", 1.0))
    return EmbedLrClassifier(st["encoder"], st["lr"], st["concept_ids"], st["concept_scale"])
