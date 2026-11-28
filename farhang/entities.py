"""Stage 4: entity, amount and relative-date resolution (WP-E7, FR-13, FR-14, R-18).

``resolve(tokens, pack, now)`` reads only ``NormToken`` values and the pack's data:

* the gazetteer (``pack.gazetteer``) is matched longest alias first, on the normalised token
  forms and on the raw token text (the second pass is what makes Urdu-script aliases such as
  ``حبیب بینک`` work when normalisation leaves them untouched);
* unmatched single tokens are compared to gazetteer aliases with a padded character-bigram
  Dice score. The threshold key is ``pack.thresholds["fuzzy_entity"]`` and the fallback is
  ``0.85`` when the pack omits it;
* amounts are built from ``pack.numbers`` (digit words, multipliers, currency markers) and
  numeric tokens, so ``5k``, ``5 hazar``, ``paanch sau``, ``1.5 lakh``, ``500rs``,
  ``rs 500`` and ``PKR 2,000`` all yield exact values (BR-07, BR-08);
* relative dates come from ``pack.numbers.relative_days`` plus an "N unit before/after"
  pattern, resolved against ``now`` in ``Asia/Karachi`` (BR-09).

Masked privacy placeholders (``<CARD_1>``, ``‹PHONE_1›``) are never parsed as numbers.

Ambiguity: ``kal`` can mean yesterday or tomorrow. The pack data decides; both shipped
packs set ``kal: -1`` (past), the default for complaints.

Spans: ``EntityMatch.span`` is an offset into the reconstructed message (tokens re-joined
with normal spacing). For a message with single spaces between words and punctuation
attached to words — the normal case and every fixture here — this equals the masked and
original offsets. If ``NormToken`` ever carries ``start``/``end`` (change request
20261128-1200-WP-E7-normtoken-offsets) the exact original offsets are used automatically,
with no further change here.

The date-unit table and the past/future markers below are not pack data yet; they are
listed in that same change request so they can move into ``numbers.yaml`` later (R-30).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from farhang.types import EntityMatch, EntityType, NormToken, Pack

__all__ = ["resolve"]

try:  # Windows without tzdata cannot resolve the key; Pakistan is a fixed +05:00 zone.
    from zoneinfo import ZoneInfo

    _PKT: timezone | ZoneInfo = ZoneInfo("Asia/Karachi")
except Exception:  # noqa: BLE001 - a missing tzdata is not fatal
    _PKT = timezone(timedelta(hours=5))

_FUZZY_KEY = "fuzzy_entity"
_FUZZY_DEFAULT = 0.85
_MIN_FUZZY_LEN = 4

_PLACEHOLDER = re.compile(r"[<‹][A-Za-z]+_[0-9]+[>›]")
_NUMBER = re.compile(r"^[0-9]+(?:\.[0-9]+)?$")
_SUFFIX_NUMBER = re.compile(r"^([0-9]+(?:\.[0-9]+)?)([^\W\d_]+)$", re.UNICODE)
_OPENERS = frozenset("([{<‹")
_CLOSERS = frozenset(".,;:!?%)]}>›")
_NUM_SEPARATORS = frozenset({".", ","})

_CURRENCY_CODES = {"pkr": "PKR", "inr": "INR", "usd": "USD", "₹": "INR"}

_DATE_UNITS = {
    "din": 1, "dino": 1, "dinon": 1, "day": 1, "days": 1,
    "hafte": 7, "hafta": 7, "haftay": 7, "haftey": 7, "week": 7, "weeks": 7,
    "mahine": 30, "mahina": 30, "month": 30, "months": 30,
    "saal": 365, "sal": 365, "year": 365, "years": 365,
}
_PAST_MARKERS = frozenset({"pehle", "pehlay", "phle", "before", "ago", "back", "pichlay", "pichle"})
_FUTURE_MARKERS = frozenset({"baad", "bad", "after", "later"})


@dataclass(frozen=True)
class _Atom:
    """One number, multiplier, currency marker or word in the token stream."""

    kind: str
    idxs: tuple[int, ...]
    value: float | None = None
    key: str = ""
    raw: str = ""
    cur: str | None = None
    has_scale: bool = False
    digitword: bool = False


@dataclass(frozen=True)
class _Frame:
    """The token list plus a reconstruction that entity spans index into."""

    tokens: Sequence[NormToken]
    text: str
    offsets: tuple[tuple[int, int], ...]


def _is_placeholder(text: str) -> bool:
    return bool(_PLACEHOLDER.search(text))


def _has_alnum(text: str) -> bool:
    return any(ch.isalnum() for ch in text)


def _has_letter(text: str) -> bool:
    return any(ch.isalpha() for ch in text)


def _is_matchable(token: NormToken) -> bool:
    return not _is_placeholder(token.text) and _has_letter(token.text)


def _base_date(now: datetime) -> date:
    if now.tzinfo is None:
        return now.date()
    return now.astimezone(_PKT).date()


def _reconstruct(tokens: Sequence[NormToken]) -> tuple[str, tuple[tuple[int, int], ...]]:
    texts = [token.text for token in tokens]
    glued = [False] * len(texts)
    for i, text in enumerate(texts):
        if text in _NUM_SEPARATORS and 0 < i < len(texts) - 1:
            glued[i] = texts[i - 1][-1:].isdigit() and texts[i + 1][:1].isdigit()
    chunks: list[str] = []
    offsets: list[tuple[int, int]] = []
    pos = 0
    for i, text in enumerate(texts):
        if i > 0 and not glued[i - 1] and text[0] not in _CLOSERS and texts[i - 1][-1] not in _OPENERS:
            chunks.append(" ")
            pos += 1
        offsets.append((pos, pos + len(text)))
        chunks.append(text)
        pos += len(text)
    return "".join(chunks), tuple(offsets)


def _span(frame: _Frame, first: int, last: int) -> tuple[int, int]:
    start = getattr(frame.tokens[first], "start", None)
    end = getattr(frame.tokens[last], "end", None)
    if isinstance(start, int) and isinstance(end, int) and 0 <= start <= end:
        return (start, end)
    return (frame.offsets[first][0], frame.offsets[last][1])


def _surface(frame: _Frame, first: int, last: int) -> str:
    """Joined token text from ``first`` to ``last`` inclusive, with the reconstructed spacing."""
    start = frame.offsets[first][0]
    end = frame.offsets[last][1]
    return frame.text[start:end]


def _make(frame: _Frame, idxs: Sequence[int], entity_id: str | None, entity_type: EntityType,
          value: float | str | None, currency: str | None, method: str,
          score: float) -> EntityMatch:
    first, last = min(idxs), max(idxs)
    start, end = _span(frame, first, last)
    return EntityMatch(id=entity_id, type=entity_type, surface=_surface(frame, first, last),
                       token_idxs=tuple(frame.tokens[k].idx for k in sorted(idxs)),
                       span=(start, end), value=value, currency=currency,
                       method=method, score=score)  # type: ignore[arg-type]


def _find_phrases(frame: _Frame, table: dict[str, object], max_words: int,
                  used: set[int]) -> list[tuple[list[int], object]]:
    """Match table keys over token windows, longest alias first (R-16)."""
    tokens = frame.tokens
    found: list[tuple[list[int], object]] = []
    n = len(tokens)
    i = 0
    while i < n:
        if i in used or not _is_matchable(tokens[i]):
            i += 1
            continue
        window: list[int] = []
        j = i
        while j < n and len(window) < max_words:
            if _is_matchable(tokens[j]):
                window.append(j)
                j += 1
            elif not _has_alnum(tokens[j].text):
                j += 1
            else:
                break
        matched = False
        for length in range(len(window), 0, -1):
            chosen = window[:length]
            norm_phrase = " ".join(tokens[k].norm.lower() for k in chosen)
            data = table.get(norm_phrase)
            if data is None:
                raw_phrase = " ".join(tokens[k].text.lower() for k in chosen)
                if raw_phrase != norm_phrase:
                    data = table.get(raw_phrase)
            if data is not None:
                found.append((chosen, data))
                used.update(chosen)
                i = chosen[-1] + 1
                matched = True
                break
        if not matched:
            i += 1
    return found


def _char_bigrams(text: str) -> list[str]:
    padded = " " + text.strip().lower() + " "
    return [padded[k:k + 2] for k in range(len(padded) - 1)]


def _dice(a: str, b: str) -> float:
    """Dice coefficient over padded character bigrams, in ``[0, 1]``."""
    ga, gb = Counter(_char_bigrams(a)), Counter(_char_bigrams(b))
    total = sum(ga.values()) + sum(gb.values())
    if not total:
        return 0.0
    return 2.0 * sum((ga & gb).values()) / total


def _atomize(tokens: Sequence[NormToken], pack: Pack) -> list[_Atom]:
    numbers = pack.numbers
    digits = {str(k).lower(): int(v) for k, v in numbers.digits.items()}
    multipliers = {str(k).lower(): int(v) for k, v in numbers.multipliers.items()}
    markers = {str(m).lower() for m in numbers.currency_markers}
    markers |= {str(m).lower().rstrip(".") for m in numbers.currency_markers}

    def is_marker(text: str) -> bool:
        return text.rstrip(".") in markers or text in markers

    atoms: list[_Atom] = []
    n = len(tokens)
    i = 0
    while i < n:
        text = tokens[i].text
        if _is_placeholder(text) or not _has_alnum(text):
            i += 1
            continue
        if text.isdigit():
            value = text
            idxs = [i]
            j = i
            while j + 2 < n and tokens[j + 1].text in {",", "."} and tokens[j + 2].text.isdigit():
                value += tokens[j + 1].text + tokens[j + 2].text
                idxs.extend((j + 1, j + 2))
                j += 2
            atoms.append(_Atom("num", tuple(idxs), float(value.replace(",", ""))))
            i = j + 1
            continue
        stripped = text.replace(",", "")
        suffix = _SUFFIX_NUMBER.match(stripped)
        if suffix is not None:
            number = float(suffix.group(1))
            tail = suffix.group(2).lower()
            if tail in multipliers:
                atoms.append(_Atom("num", (i,), number * multipliers[tail], has_scale=True))
                i += 1
                continue
            if tail in markers:
                atoms.append(_Atom("num", (i,), number, cur=tail))
                i += 1
                continue
        if _NUMBER.match(stripped):
            atoms.append(_Atom("num", (i,), float(stripped)))
            i += 1
            continue
        low = stripped.lower()
        if low in digits:
            atoms.append(_Atom("num", (i,), float(digits[low]), key=low, raw=text.lower(),
                               digitword=True))
        elif low in multipliers:
            atoms.append(_Atom("mult", (i,), float(multipliers[low]), key=low, raw=text.lower()))
        elif is_marker(low):
            atoms.append(_Atom("cur", (i,), key=low, cur=low.rstrip(".")))
        else:
            atoms.append(_Atom("word", (i,), key=tokens[i].norm.lower(), raw=text.lower()))
        i += 1
    return atoms


def _resolve_unit_dates(atoms: Sequence[_Atom], frame: _Frame, base: date,
                        used: set[int]) -> list[EntityMatch]:
    out: list[EntityMatch] = []
    i = 0
    while i + 2 < len(atoms):
        number, unit_atom, marker = atoms[i], atoms[i + 1], atoms[i + 2]
        value = number.value or 0.0
        unit = _DATE_UNITS.get(unit_atom.key) or _DATE_UNITS.get(unit_atom.raw)
        if (number.kind == "num" and not number.has_scale and number.cur is None
                and value >= 0 and float(value).is_integer()
                and unit_atom.kind == "word" and marker.kind == "word" and unit is not None):
            keys = {marker.key, marker.raw}
            sign = -1 if keys & _PAST_MARKERS else 1 if keys & _FUTURE_MARKERS else 0
            idxs = list(number.idxs) + list(unit_atom.idxs) + list(marker.idxs)
            if sign and not (set(idxs) & used):
                used.update(idxs)
                due = (base + timedelta(days=sign * int(value) * unit)).isoformat()
                out.append(_make(frame, idxs, None, "date", due, None, "rule", 1.0))
                i += 3
                continue
        i += 1
    return out


def _parse_amount(atoms: Sequence[_Atom], start: int, frame: _Frame,
                  used: set[int]) -> tuple[EntityMatch, int] | None:
    j = start
    currency: str | None = None
    used_atoms: list[int] = []
    if atoms[j].kind == "cur":
        currency = atoms[j].cur
        used_atoms.append(j)
        j += 1
    if j >= len(atoms) or atoms[j].kind != "num":
        return None
    number = atoms[j]
    used_atoms.append(j)
    j += 1
    value = float(number.value or 0.0)
    scaled = number.has_scale
    if number.cur is not None and currency is None:
        currency = number.cur
    if not scaled and j < len(atoms) and atoms[j].kind == "mult":
        value *= float(atoms[j].value or 0.0)
        used_atoms.append(j)
        j += 1
        scaled = True
    if currency is None and j < len(atoms) and atoms[j].kind == "cur":
        currency = atoms[j].cur
        used_atoms.append(j)
        j += 1
    if not scaled and currency is None and number.digitword:
        return None
    idxs = [k for atom_index in used_atoms for k in atoms[atom_index].idxs]
    if set(idxs) & used:
        return None
    used.update(idxs)
    code = _CURRENCY_CODES.get(currency or "", "PKR")
    return (_make(frame, idxs, None, "amount", value, code, "rule", 1.0), j)


def _resolve_amounts(atoms: Sequence[_Atom], frame: _Frame,
                     used: set[int]) -> list[EntityMatch]:
    out: list[EntityMatch] = []
    i = 0
    while i < len(atoms):
        parsed = _parse_amount(atoms, i, frame, used)
        if parsed is None:
            i += 1
            continue
        entity, nxt = parsed
        out.append(entity)
        i = nxt
    return out


def _resolve_fuzzy(frame: _Frame, gazetteer: dict[str, tuple[str, EntityType]],
                   threshold: float, used: set[int]) -> list[EntityMatch]:
    by_first: dict[str, list[tuple[str, str, EntityType]]] = {}
    for alias, (entity_id, entity_type) in gazetteer.items():
        if len(alias) >= _MIN_FUZZY_LEN and " " not in alias and _has_letter(alias):
            by_first.setdefault(alias[0], []).append((alias, entity_id, entity_type))
    out: list[EntityMatch] = []
    for i, token in enumerate(frame.tokens):
        if i in used or not _is_matchable(token):
            continue
        key = token.norm.lower()
        if len(key) < _MIN_FUZZY_LEN or key in gazetteer:
            continue
        best: tuple[float, str, str, EntityType] | None = None
        for alias, entity_id, entity_type in by_first.get(key[:1], []):
            if abs(len(alias) - len(key)) > 2:
                continue
            score = _dice(key, alias)
            if best is None or score > best[0]:
                best = (score, alias, entity_id, entity_type)
        if best is not None and threshold <= best[0] < 1.0:
            used.add(i)
            out.append(_make(frame, [i], best[2], best[3], None, None, "fuzzy",
                             round(best[0], 4)))
    return out


def resolve(tokens: Sequence[NormToken], pack: Pack, now: datetime) -> list[EntityMatch]:
    """Return every gazetteer, amount and relative-date match, ordered by position."""
    if not tokens:
        return []
    text, offsets = _reconstruct(tokens)
    frame = _Frame(tokens=list(tokens), text=text, offsets=offsets)
    used: set[int] = set()
    entities: list[EntityMatch] = []

    gazetteer = dict(pack.gazetteer)
    if gazetteer:
        max_words = max((len(alias.split()) for alias in gazetteer), default=1)
        for idxs, data in _find_phrases(frame, gazetteer, max_words, used):
            entity_id, entity_type = data  # type: ignore[misc]
            entities.append(_make(frame, idxs, entity_id, entity_type, None, None,
                                  "exact", 1.0))

    relative_days = {str(k).lower(): int(v) for k, v in pack.numbers.relative_days.items()}
    if relative_days:
        base = _base_date(now)
        max_words = max((len(key.split()) for key in relative_days), default=1)
        for idxs, offset in _find_phrases(frame, dict(relative_days), max_words, used):
            due = (base + timedelta(days=int(offset))).isoformat()
            entities.append(_make(frame, idxs, None, "date", due, None, "rule", 1.0))

    atoms = _atomize(frame.tokens, pack)
    if atoms:
        entities.extend(_resolve_unit_dates(atoms, frame, _base_date(now), used))
        entities.extend(_resolve_amounts(atoms, frame, used))

    if gazetteer:
        threshold = float(pack.thresholds.get(_FUZZY_KEY, _FUZZY_DEFAULT))
        entities.extend(_resolve_fuzzy(frame, gazetteer, threshold, used))

    entities.sort(key=lambda entity: (entity.token_idxs[0], entity.type, entity.id or ""))
    return entities
