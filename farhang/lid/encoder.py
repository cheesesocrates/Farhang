"""Encoder upgrade for word-level LID (DESIGN §5.2 [2], ADR-0005 "upgrade" path).

A multilingual transformer token classifier with first-subword labelling. Trained on GPU by
``scripts/train_lid_encoder.py``; inference runs on CPU. Loaded only when a pack's
``pack.yaml`` sets ``lid.model: encoder`` and the model directory exists.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

LABELS: tuple[str, ...] = ("UR", "EN", "OTH")


class EncoderTagger:
    """Loaded encoder tagger; ``predict`` returns (label, prob) per input word."""

    def __init__(self, model: Any, tokenizer: Any, labels: Sequence[str], max_len: int = 128) -> None:
        self.model = model
        self.tok = tokenizer
        self.labels = list(labels)
        self.max_len = max_len

    @classmethod
    def load(cls, path: Path, device: str = "cpu") -> EncoderTagger:
        from transformers import AutoModelForTokenClassification, AutoTokenizer

        meta = json.loads((path / "labels.json").read_text(encoding="utf-8"))
        model = AutoModelForTokenClassification.from_pretrained(str(path)).to(device).eval()
        tok = AutoTokenizer.from_pretrained(str(path))
        return cls(model, tok, meta["labels"], meta.get("max_len", 128))

    def predict(self, tokens: Sequence[str]) -> list[tuple[str, float]]:
        import torch

        if not tokens:
            return []
        enc = self.tok(list(tokens), is_split_into_words=True, truncation=True,
                       max_length=self.max_len, return_tensors="pt")
        with torch.no_grad():
            logits = self.model(**{k: v.to(self.model.device) for k, v in enc.items()}).logits[0]
        probs = torch.softmax(logits.float(), dim=-1).cpu()
        keep = [self.labels.index(lab) for lab in LABELS if lab in self.labels]
        out: list[tuple[str, float] | None] = [None] * len(tokens)
        for pos, wid in enumerate(enc.word_ids(0)):
            if wid is None or out[wid] is not None:
                continue
            p = probs[pos, keep]
            p = p / p.sum()
            j = int(p.argmax())
            out[wid] = (LABELS[j], float(p[j]))
        # words cut off by truncation fall back to OTH with low confidence
        return [o if o is not None else ("OTH", 0.34) for o in out]
