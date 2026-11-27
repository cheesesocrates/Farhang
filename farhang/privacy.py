"""STUB (WP-00), owned by WP-E2 after claim. Privacy masking (UC-02, ADR-0012)."""

from __future__ import annotations

from farhang.types import Prepared, PrivacyResult

PRIVACY_VERSION = "0.0-stub"


def mask(prepared: Prepared) -> PrivacyResult:
    """Identity stub: no detectors yet. offset_map composes NFC text -> original."""
    return PrivacyResult(masked_text=prepared.text, spans=(), offset_map=prepared.offset_map, vault={})
