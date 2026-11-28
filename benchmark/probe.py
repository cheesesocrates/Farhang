"""Preflight probe for the fair LLM baseline (UC-13 step 1-2, FR-39, R-44).

Standard library only (R-53). The probe sends one fixed item per model with the same strict
JSON Schema, temperature 0, and reasoning disabled. It records whether the model honoured
the schema, whether reasoning stayed off (checked with output tokens per word), the price,
and the served provider. Models that fail either check are excluded and the reason is kept.

Usage::

    python benchmark/probe.py --models m1,m2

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

PROBE_VERSION = "1"
# Above this ratio the model is spending reply tokens on reasoning, not on labels.
REASONING_TOKENS_PER_WORD_MAX = 3.0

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
    }
    try:
        completion = client.complete(model, prompt_mod.build_messages(item), schema, len(item["tokens"]))
    except run_llm.TransportError as exc:
        record["reason"] = f"transport: {exc}"
        record["transport_failures"] = 1
        return record

    record["served_provider"] = completion.served_provider
    reply, error = prompt_mod.parse_reply(completion.content, item)
    record["structured_output"] = reply is not None
    per_word = round(completion.completion_tokens / _words(item), 3)
    record["output_tokens_per_word"] = per_word
    record["reasoning_off"] = per_word <= REASONING_TOKENS_PER_WORD_MAX

    reasons = []
    if reply is None:
        reasons.append(f"structured output not honoured: {error}")
    if not record["reasoning_off"]:
        reasons.append(
            f"{per_word} completion tokens per word exceeds {REASONING_TOKENS_PER_WORD_MAX}"
        )
    record["excluded"] = bool(reasons)
    record["reason"] = "; ".join(reasons)
    return record


def run_probe(models: Sequence[str], client: run_llm.Client, *,
              price_in: float = 0.0, price_out: float = 0.0) -> dict[str, Any]:
    """Probe every model. Returns the ``probe.json`` document."""
    results: dict[str, Any] = {}
    transport_failures = 0
    for model in models:
        record = probe_model(model, client, price_in=price_in, price_out=price_out)
        results[model] = record
        transport_failures += int(record["transport_failures"])

    usable = [m for m, r in results.items() if not r["excluded"]]
    return {
        "probe_version": PROBE_VERSION,
        "prompt_version": prompt_mod.PROMPT_VERSION,
        "reasoning_tokens_per_word_max": REASONING_TOKENS_PER_WORD_MAX,
        "models": results,
        "usable_models": usable,
        "transport_failures": transport_failures,
    }


def write_probe(document: Mapping[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Probe models for the fair baseline (ADR-0014).")
    parser.add_argument("--models", help="comma-separated model ids")
    parser.add_argument("--out", type=Path, default=Path("results/probe.json"))
    parser.add_argument("--price-in", type=float)
    parser.add_argument("--price-out", type=float)
    parser.add_argument("--timeout", type=float, default=60.0)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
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
    document = run_probe(models, client, price_in=price_in, price_out=price_out)
    write_probe(document, args.out)
    return run_llm.EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
