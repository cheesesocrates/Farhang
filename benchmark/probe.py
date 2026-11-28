"""Preflight probe for the fair LLM baseline (UC-13 step 1-2, FR-39, R-44).

Standard library only (R-53). The probe sends one fixed item per model with the same strict
JSON Schema, temperature 0, and reasoning disabled. It records whether the model honoured
the schema, whether reasoning stayed off (checked with output tokens per word), the price,
and the served provider. Models that fail either check are excluded and the reason is kept.

The probe spends money, so like the runner it refuses to start without the owner's approval
and a positive cost cap (AGENTS §8, R-43, UC-13 extension "*a"). It stops between models once
the cumulative estimated cost reaches the cap.

Usage::

    python benchmark/probe.py --models m1,m2 --cap-usd 1.00 --i-have-owner-approval

Environment: ``LLM_BASE_URL``, ``LLM_API_KEY`` (or ``LLM_API_KEY_ENV``),
optional ``LLM_PROVIDER_PIN``, ``LLM_PRICE_IN``, ``LLM_PRICE_OUT``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

try:  # script or package import
    from benchmark import prompt as prompt_mod
    from benchmark import run_llm
except ImportError:  # pragma: no cover - script invocation path
    import prompt as prompt_mod  # type: ignore[no-redef]
    import run_llm  # type: ignore[no-redef]

PROBE_VERSION = "2"
# Tokens per input word is reported so it can be checked to cluster across models (ADR-0014),
# but a JSON reply with one label per token is ~8 tokens/word even with reasoning off, so it is
# not the exclusion test. Hidden reasoning shows up as completion tokens far above the size of
# the visible reply (estimated at ~3 characters per token).
REASONING_TOKENS_PER_WORD_MAX = 3.0  # v1 rule, kept for reference only
CHARS_PER_TOKEN_EST = 3.0
REASONING_OVERHEAD_MAX = 2.5

# A fixed, synthetic-origin label-only item. No personal data, no benchmark text (R-03).
PROBE_ITEM: dict[str, Any] = {
    "item_id": "probe-001",
    "masked_text": "mere account se 5k kat gaye dost ko nahi mile",
    "tokens": ["mere", "account", "se", "5k", "kat", "gaye", "dost", "ko", "nahi", "mile"],
}


def _words(item: Mapping[str, Any]) -> int:
    return max(len(str(item.get("masked_text", "")).split()), 1)


def probe_model(model: str, client: run_llm.Client, *, price_in: float, price_out: float,
                item: Mapping[str, Any] = PROBE_ITEM) -> dict[str, Any]:
    """Probe one model and return its record for ``probe.json``."""
    schema = prompt_mod.response_schema(len(item["tokens"]))
    record: dict[str, Any] = {
        "structured_output": False,
        "reasoning_off": False,
        "price_in": price_in,
        "price_out": price_out,
        "served_provider": None,
        "excluded": True,
        "reason": "",
        "output_tokens_per_word": None,
        "transport_failures": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "cost_usd": 0.0,
    }
    try:
        completion = client.complete(model, prompt_mod.build_messages(item), schema, len(item["tokens"]))
    except run_llm.TransportError as exc:
        record["reason"] = f"transport: {exc}"
        record["transport_failures"] = 1
        return record

    record["served_provider"] = completion.served_provider
    record["prompt_tokens"] = completion.prompt_tokens
    record["completion_tokens"] = completion.completion_tokens
    record["cost_usd"] = round(
        run_llm.cost_usd(completion.prompt_tokens, completion.completion_tokens,
                         price_in, price_out),
        8,
    )
    reply, error = prompt_mod.parse_reply(completion.content, item)
    record["structured_output"] = reply is not None
    per_word = round(completion.completion_tokens / _words(item), 3)
    record["output_tokens_per_word"] = per_word
    visible = max(len(completion.content) / CHARS_PER_TOKEN_EST, 1.0)
    overhead = round(completion.completion_tokens / visible, 3)
    record["completion_over_visible"] = overhead
    record["reasoning_off"] = overhead <= REASONING_OVERHEAD_MAX

    reasons = []
    if reply is None:
        reasons.append(f"structured output not honoured: {error}")
    if not record["reasoning_off"]:
        reasons.append(
            f"{overhead}x completion tokens over the visible reply exceeds {REASONING_OVERHEAD_MAX}"
            " (hidden reasoning)"
        )
    record["excluded"] = bool(reasons)
    record["reason"] = "; ".join(reasons)
    return record


def run_probe(models: Sequence[str], client: run_llm.Client, *, cap_usd: float,
              price_in: float = 0.0, price_out: float = 0.0) -> dict[str, Any]:
    """Probe every model. Returns the ``probe.json`` document.

    ``cap_usd`` is required: the probe makes paid requests, so it never runs uncapped
    (R-43). It stops before the next model once cumulative cost reaches the cap; models that
    were not probed are absent from ``models`` and ``cap_reached`` is set.
    """
    results: dict[str, Any] = {}
    transport_failures = 0
    spent = 0.0
    cap_reached = False
    for model in models:
        if spent >= cap_usd:
            cap_reached = True
            break
        record = probe_model(model, client, price_in=price_in, price_out=price_out)
        results[model] = record
        transport_failures += int(record["transport_failures"])
        spent += float(record["cost_usd"])

    usable = [m for m, r in results.items() if not r["excluded"]]
    return {
        "probe_version": PROBE_VERSION,
        "prompt_version": prompt_mod.PROMPT_VERSION,
        "reasoning_overhead_max": REASONING_OVERHEAD_MAX,
        "models": results,
        "usable_models": usable,
        "transport_failures": transport_failures,
        "cost_usd": round(spent, 8),
        "cap_usd": cap_usd,
        "cap_reached": cap_reached,
    }


def write_probe(document: Mapping[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Probe models for the fair baseline (ADR-0014).")
    parser.add_argument("--models", help="comma-separated model ids")
    parser.add_argument("--out", type=Path, default=Path("results/probe.json"))
    parser.add_argument("--cap-usd", type=float, help="hard spend cap for the whole probe")
    parser.add_argument("--i-have-owner-approval", action="store_true")
    parser.add_argument("--price-in", type=float)
    parser.add_argument("--price-out", type=float)
    parser.add_argument("--timeout", type=float, default=60.0)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.i_have_owner_approval:
        print("refusing to spend: pass --i-have-owner-approval after owner approval", file=sys.stderr)
        return run_llm.EXIT_USAGE
    if args.cap_usd is None or args.cap_usd <= 0:
        print("refusing to run without a positive --cap-usd", file=sys.stderr)
        return run_llm.EXIT_USAGE

    raw = args.models or os.environ.get("LLM_MODELS") or os.environ.get("LLM_MODEL")
    if not raw:
        print("missing --models (or LLM_MODELS)", file=sys.stderr)
        return run_llm.EXIT_USAGE
    models = [m.strip() for m in raw.split(",") if m.strip()]

    base_url = os.environ.get("LLM_BASE_URL")
    key_name = os.environ.get("LLM_API_KEY_ENV", "LLM_API_KEY")
    api_key = os.environ.get(key_name)
    if not base_url or not api_key:
        print("set LLM_BASE_URL and LLM_API_KEY", file=sys.stderr)
        return run_llm.EXIT_USAGE

    price_in = args.price_in if args.price_in is not None else float(os.environ.get("LLM_PRICE_IN") or 0.0)
    price_out = args.price_out if args.price_out is not None else float(os.environ.get("LLM_PRICE_OUT") or 0.0)
    client = run_llm.Client(base_url, api_key, timeout=args.timeout,
                            provider_pin=os.environ.get("LLM_PROVIDER_PIN"))
    document = run_probe(models, client, cap_usd=args.cap_usd,
                         price_in=price_in, price_out=price_out)
    write_probe(document, args.out)
    return run_llm.EXIT_CAP if document["cap_reached"] else run_llm.EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
