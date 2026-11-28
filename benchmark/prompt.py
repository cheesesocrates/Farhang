"""The single prompt builder for the fair LLM baseline (UC-13, ADR-0014, R-40).

Standard library only (R-53). There is no per-model branching here: every model receives
exactly the messages produced by :func:`build_messages`, and :func:`prompt_sha256` is
therefore identical across models for a given benchmark item.

The system prompt summarises the annotation policy in ``data/guidelines.md`` and the
intent/urgency rules in ``config/intents/banking.yaml``. Those files are owned by other
WPs, so the policy text is snapshotted here and a test checks the intent ids stay in sync
(``tests/benchmark/runner/test_prompt_policy.py``).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

PROMPT_VERSION = "1"

LID_LABELS: tuple[str, ...] = ("UR", "EN", "OTH")
URGENCY_LABELS: tuple[str, ...] = ("CRITICAL", "HIGH", "NORMAL")

# (intent id, one-line definition, default urgency), mirrored from data/guidelines.md §4.
INTENTS: tuple[tuple[str, str, str], ...] = (
    ("balance_inquiry", "asks for the current account or wallet balance", "NORMAL"),
    ("transfer_failed", "a transfer failed, is pending, or was deducted but not received", "HIGH"),
    ("card_block", "wants a card blocked, commonly after loss or theft", "HIGH"),
    ("card_activation_pin", "wants to activate a card or set/reset its card PIN", "NORMAL"),
    ("refund_request", "wants an authorised payment reversed, including wrong-recipient transfers", "HIGH"),
    ("fraud_report", "reports a scam or credential solicitation without a specific unauthorised transaction", "CRITICAL"),
    ("unauthorized_transaction", "denies making or approving a specific account or card transaction", "CRITICAL"),
    ("account_blocked", "the account or wallet is frozen, blocked, or restricted by the provider", "HIGH"),
    ("login_otp_issue", "cannot log in or does not receive the requested login OTP", "NORMAL"),
    ("bill_payment_issue", "a utility or mobile bill payment failed, is pending, or is not reflected", "NORMAL"),
    ("charges_dispute", "questions or disputes a fee or charge, its reason, or its amount", "NORMAL"),
    ("statement_request", "requests an account or card transaction statement or history document", "NORMAL"),
    ("complaint_status", "checks the progress or result of an already registered complaint", "NORMAL"),
    ("talk_to_human", "primarily asks to speak with an agent or person", "NORMAL"),
    ("out_of_scope", "no supported banking or wallet intent, or still ambiguous", "NORMAL"),
)

INTENT_IDS: tuple[str, ...] = tuple(intent for intent, _definition, _urgency in INTENTS)


def _build_system_prompt() -> str:
    lines = [
        "You label short customer banking and wallet messages written in Roman Urdu, English,",
        "or a mix of the two. Label every token exactly once. Do not split, merge, reorder,",
        "correct, lower-case, or drop tokens; label the token's function in THIS sentence.",
        "",
        "Token language label (choose exactly one per token):",
        "1. A privacy placeholder (<CNIC_1>, <PHONE_1>, <IBAN_1>, <CARD_1>, <EMAIL_1>), a",
        "   number/amount/date, a URL or URL piece, a hashtag, a mention, laughter, an emoji or",
        "   emoticon, or punctuation -> OTH.",
        "2. An Arabic-script token -> UR.",
        "3. A personal or place name, or part of a bank, brand, wallet, telco, or product name -> OTH.",
        "4. A token functioning as an English word, including absorbed loanwords, slang, and",
        "   abbreviations (bank, card, app, ok, plz, acc, a/c, OTP, PIN) -> EN.",
        "5. An Urdu word written in Latin letters, in any spelling -> UR.",
        "6. An orphan typo or unreadable fragment -> OTH.",
        "If two readings genuinely remain, choose the better-supported one.",
        "",
        "Intent (choose exactly one):",
    ]
    for intent, definition, urgency in INTENTS:
        lines.append(f"- {intent}: {definition} (default urgency {urgency})")
    lines += [
        "",
        "Urgency (start from the intent default; raise for evidence, never lower it):",
        "- CRITICAL: any fraud signal (someone asks for an OTP or PIN, or claims to be the bank)",
        "  or a transaction the customer says they did not make.",
        "- HIGH: a lost or frozen card/account, a wrong recipient, a card-block request, or money",
        "  deducted and not received.",
        "- NORMAL: everything else, including ordinary login/OTP trouble and balance requests.",
        "",
        "Reply with one JSON object and nothing else, with exactly these keys:",
        '{"tokens": [<echo every token, in order>], "lid": ["UR"|"EN"|"OTH", one per token], '
        '"intent": <one intent id>, "urgency": "CRITICAL"|"HIGH"|"NORMAL"}',
    ]
    return "\n".join(lines)


SYSTEM_PROMPT = _build_system_prompt()


def _user_prompt(item: Mapping[str, Any]) -> str:
    tokens = item["tokens"]
    numbered = "\n".join(f"{i}: {token}" for i, token in enumerate(tokens))
    return (
        "Message (already privacy-masked; never unmask or invent values):\n"
        f"{item['masked_text']}\n\n"
        f"Tokens to label, in order ({len(tokens)}):\n{numbered}"
    )


def build_messages(item: Mapping[str, Any]) -> list[dict[str, str]]:
    """Return the chat messages for one benchmark item. Pure and deterministic."""
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _user_prompt(item)},
    ]


def prompt_sha256(item: Mapping[str, Any]) -> str:
    """Stable hash of the exact prompt sent for ``item`` (identical across models)."""
    payload = {"version": PROMPT_VERSION, "messages": build_messages(item)}
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def max_tokens(n_tokens: int) -> int:
    """Reply token budget from the token count (ADR-0014: 64 + 12 * n)."""
    return 64 + 12 * n_tokens


def response_schema(n_tokens: int) -> dict[str, Any]:
    """Strict JSON Schema for one reply: fixed-length label array plus token echo."""
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["tokens", "lid", "intent", "urgency"],
        "properties": {
            "tokens": {
                "type": "array",
                "minItems": n_tokens,
                "maxItems": n_tokens,
                "items": {"type": "string"},
            },
            "lid": {
                "type": "array",
                "minItems": n_tokens,
                "maxItems": n_tokens,
                "items": {"enum": list(LID_LABELS)},
            },
            "intent": {"enum": list(INTENT_IDS)},
            "urgency": {"enum": list(URGENCY_LABELS)},
        },
    }


def correction_message(error: str, n_tokens: int) -> str:
    """The single fixed correction turn (ADR-0014)."""
    return (
        f"Your reply did not match the schema: {error}. "
        f"Reply again with exactly {n_tokens} labels."
    )


def parse_reply(content: str, item: Mapping[str, Any]) -> tuple[dict[str, Any] | None, str]:
    """Parse and validate one model reply against ``item``.

    Returns ``(reply, "")`` when valid, else ``(None, error)`` where ``error`` is a short,
    text-free description suitable for the correction turn.
    """
    tokens = list(item["tokens"])
    n = len(tokens)
    try:
        obj = json.loads(content)
    except (TypeError, ValueError):
        return None, "the reply is not valid JSON"
    if not isinstance(obj, dict):
        return None, "the reply is not a JSON object"

    missing = [key for key in ("tokens", "lid", "intent", "urgency") if key not in obj]
    if missing:
        return None, "missing key(s): " + ", ".join(missing)

    echoed = obj["tokens"]
    if not isinstance(echoed, list) or echoed != tokens:
        return None, "the echoed tokens do not match the input tokens exactly"

    lid = obj["lid"]
    if not isinstance(lid, list) or len(lid) != n:
        return None, f"expected {n} lid labels"
    bad = [label for label in lid if label not in LID_LABELS]
    if bad:
        return None, "lid labels must be UR, EN, or OTH"

    intent = obj["intent"]
    if intent not in INTENT_IDS:
        return None, "intent is not one of the listed intent ids"

    urgency = obj["urgency"]
    if urgency not in URGENCY_LABELS:
        return None, "urgency must be CRITICAL, HIGH, or NORMAL"

    return {
        "tokens": tokens,
        "lid": list(lid),
        "intent": intent,
        "urgency": urgency,
    }, ""
