"""Phonetic key per DESIGN §6.2.1, driven entirely by the pack's PhoneticRules (WP-E5)."""

from __future__ import annotations

import re

from farhang.types import PhoneticRules

_VOWELS = frozenset("aeiou")


def phonetic_key(surface: str, rules: PhoneticRules) -> str:
    """Lower-case, squeeze repeats to ``max_repeat``, apply ordered substitutions, drop
    interior vowels (keeping the first letter when configured). "kiya"->"ky", "pesay"->"ps"."""
    s = surface.lower()
    s = re.sub(r"(.)\1{%d,}" % rules.max_repeat, lambda m: m.group(1) * rules.max_repeat, s)
    for a, b in rules.substitutions:
        s = s.replace(a, b)
    if not s:
        return s
    head, tail = (s[0], s[1:]) if rules.keep_first_letter else ("", s)
    return head + "".join(ch for ch in tail if ch not in _VOWELS)
