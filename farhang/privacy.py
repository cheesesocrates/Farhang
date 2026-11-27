"""Request-scoped PII masking (UC-02, ADR-0012)."""

from __future__ import annotations

import re

from farhang.errors import PrivacyError
from farhang.types import MaskedSpan, Prepared, PrivacyResult

PRIVACY_VERSION = "1.0"

_IBAN = re.compile(r"(?<![A-Za-z0-9])PK[0-9]{2}(?: ?[A-Z]{4})(?: ?[0-9]{4}){4}(?![A-Za-z0-9])", re.I)
_CARD = re.compile(r"(?<![A-Za-z0-9])(?:[0-9][ -]?){12,18}[0-9](?![A-Za-z0-9])")
_CNIC = re.compile(r"(?<![0-9])[0-9]{5}[ -]?[0-9]{7}[ -]?[0-9](?![0-9])")
_PHONE = re.compile(r"(?<![0-9])(?:\+92[ -]?|0092[ -]?|0)3[0-9](?:[ -]?[0-9]){8}(?![0-9])")
_EMAIL = re.compile(r"(?<![A-Za-z0-9.!#$%&'*+/=?^_`{|}~-])[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+(?![A-Za-z0-9-])")
_FAKE = re.compile(r"<[A-Z]+_[0-9]+>")
_DETECTORS = (("IBAN", _IBAN), ("CARD", _CARD), ("CNIC", _CNIC),
              ("PHONE", _PHONE), ("EMAIL", _EMAIL))


def _luhn(value: str) -> bool:
    digits = [int(c) for c in value if c in "0123456789"]
    total = 0
    for i, digit in enumerate(reversed(digits)):
        if i % 2:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def mask(prepared: Prepared) -> PrivacyResult:
    """Replace detected values with typed placeholders and compose original offsets."""
    try:
        text = _FAKE.sub(lambda m: "‹" + m.group()[1:-1] + "›", prepared.text)
        offsets = prepared.offset_map
        if (len(offsets) != len(text) + 1 or offsets[-1] != len(prepared.original)
                or any(a > b for a, b in zip(offsets, offsets[1:]))
                or any(i < 0 or i > len(prepared.original) for i in offsets)):
            raise ValueError("invalid offset map")

        matches: list[tuple[int, int, str]] = []
        for kind, pattern in _DETECTORS:
            for match in pattern.finditer(text):
                start, end = match.span()
                if kind == "CARD" and not _luhn(match.group()):
                    continue
                if any(start < b and a < end for a, b, _ in matches):
                    continue
                matches.append((start, end, kind))

        matches.sort()
        counts: dict[str, int] = {}
        names: dict[tuple[str, str], str] = {}
        vault: dict[str, str] = {}
        spans: list[MaskedSpan] = []
        replacements: list[tuple[int, int, str]] = []
        for start, end, kind in matches:
            raw = prepared.original[offsets[start]:offsets[end]]
            key = (kind, raw)
            if key not in names:
                counts[kind] = counts.get(kind, 0) + 1
                names[key] = f"<{kind}_{counts[kind]}>"
                vault[names[key]] = raw
            name = names[key]
            spans.append(MaskedSpan(placeholder=name, type=kind, start=offsets[start], end=offsets[end]))
            replacements.append((start, end, name))
        chunks: list[str] = []
        mapped: list[int] = []
        cursor = 0
        for start, end, replacement in sorted(replacements):
            chunks.append(text[cursor:start])
            mapped.extend(offsets[cursor:start])
            chunks.append(replacement)
            mapped.extend([offsets[start]] * len(replacement))
            cursor = end
        chunks.append(text[cursor:])
        mapped.extend(offsets[cursor:])
        return PrivacyResult(masked_text="".join(chunks), spans=tuple(spans),
                             offset_map=tuple(mapped), vault=vault)
    except Exception:
        raise PrivacyError("privacy processing failed") from None
