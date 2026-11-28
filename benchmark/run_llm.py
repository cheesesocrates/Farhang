"""Fair LLM baseline runner (UC-13, ADR-0014).

Standard library only (R-53). The only per-model difference is the ``model`` field of the
request; messages, decoding parameters, the JSON Schema, and the failure rule are identical
for every model.

Usage::

    python benchmark/run_llm.py --model <id> --benchmark benchmark/v1 \
        --cap-usd 3.00 --i-have-owner-approval

Environment:
    LLM_BASE_URL        OpenAI-compatible base URL (required)
    LLM_API_KEY         API key (required; never logged or written)
    LLM_API_KEY_ENV     optional name of the variable that holds the key
    LLM_PROVIDER_PIN    optional provider to pin, recorded per request
    LLM_MODEL           default for --model
    LLM_PRICE_IN        default price per million prompt tokens
    LLM_PRICE_OUT       default price per million completion tokens

Exit codes: 0 done, 2 usage/config error, 4 cost cap reached (partial run kept).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:  # run as a script (`python benchmark/run_llm.py`) or as a package module
    from benchmark import prompt as prompt_mod
except ImportError:  # pragma: no cover - script invocation path
    import prompt as prompt_mod  # type: ignore[no-redef]

SEED = 20261128
TEMPERATURE = 0.0
TOP_P = 1.0
MAX_TRANSPORT_ATTEMPTS = 5
EXIT_OK = 0
EXIT_USAGE = 2
EXIT_CAP = 4
PER_MILLION = 1_000_000
USER_AGENT = "farhang-baseline/1"


@dataclass(frozen=True)
class Completion:
    """One model reply plus the accounting fields telemetry needs."""

    content: str
    prompt_tokens: int
    completion_tokens: int
    served_provider: str | None
    latency_ms: float


class TransportError(Exception):
    """The endpoint could not be reached or kept failing after the retry budget."""


def _safe_name(model: str) -> str:
    """Filesystem-safe stem for a model id (``a/b`` -> ``a-b``)."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", model).strip("-") or "model"


def request_body(model: str, messages: Sequence[Mapping[str, str]], schema: Mapping[str, Any],
                 n_tokens: int, *, provider_pin: str | None = None) -> dict[str, Any]:
    """Build the OpenAI-compatible request body for one call."""
    body: dict[str, Any] = {
        "model": model,
        "messages": list(messages),
        "temperature": TEMPERATURE,
        "top_p": TOP_P,
        "seed": SEED,
        "max_tokens": prompt_mod.max_tokens(n_tokens),
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "farhang_labels", "strict": True, "schema": dict(schema)},
        },
        "reasoning_effort": "none",
    }
    if provider_pin:
        body["provider"] = provider_pin
    return body


class Client:
    """Minimal OpenAI-compatible chat client over urllib, with bounded backoff."""

    def __init__(self, base_url: str, api_key: str, *, timeout: float = 60.0,
                 provider_pin: str | None = None, sleep: Callable[[float], None] = time.sleep,
                 backoff_base: float = 0.5) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self.timeout = timeout
        self.provider_pin = provider_pin
        self._sleep = sleep
        self.backoff_base = backoff_base

    @property
    def endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return f"{self.base_url}/chat/completions"

    def complete(self, model: str, messages: Sequence[Mapping[str, str]],
                 schema: Mapping[str, Any], n_tokens: int) -> Completion:
        """Send one request, retrying 429/5xx up to the transport budget."""
        body = request_body(model, messages, schema, n_tokens, provider_pin=self.provider_pin)
        data = json.dumps(body).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
            "User-Agent": USER_AGENT,
        }
        if self.provider_pin:
            headers["X-Provider"] = self.provider_pin

        last_error = "unknown"
        for attempt in range(MAX_TRANSPORT_ATTEMPTS):
            started = time.perf_counter()
            request = urllib.request.Request(self.endpoint, data=data, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    raw = response.read()
                    served = response.headers.get("X-Served-Provider")
            except urllib.error.HTTPError as exc:
                last_error = f"http {exc.code}"
                if exc.code == 429 or 500 <= exc.code < 600:
                    if attempt + 1 < MAX_TRANSPORT_ATTEMPTS:
                        self._sleep(self.backoff_base * (2 ** attempt))
                        continue
                raise TransportError(last_error) from exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = type(exc).__name__
                if attempt + 1 < MAX_TRANSPORT_ATTEMPTS:
                    self._sleep(self.backoff_base * (2 ** attempt))
                    continue
                raise TransportError(last_error) from exc

            latency_ms = (time.perf_counter() - started) * 1000.0
            try:
                return _parse_completion(raw, served, latency_ms)
            except (ValueError, KeyError, TypeError, AttributeError):
                last_error = "malformed response"
                if attempt + 1 < MAX_TRANSPORT_ATTEMPTS:
                    self._sleep(self.backoff_base * (2 ** attempt))
                    continue
                raise TransportError(last_error) from None

        raise TransportError(last_error)


def _parse_completion(raw: bytes, served_header: str | None, latency_ms: float) -> Completion:
    payload = json.loads(raw.decode("utf-8"))
    choice = (payload.get("choices") or [{}])[0]
    content = (choice.get("message") or {}).get("content") or ""
    usage = payload.get("usage") or {}
    served = served_header or payload.get("provider") or payload.get("system_fingerprint") or payload.get("model")
    return Completion(
        content=content,
        prompt_tokens=int(usage.get("prompt_tokens") or 0),
        completion_tokens=int(usage.get("completion_tokens") or 0),
        served_provider=served,
        latency_ms=round(latency_ms, 3),
    )


def load_benchmark(benchmark_dir: Path) -> list[dict[str, Any]]:
    """Load the frozen items in file order."""
    items_path = benchmark_dir / "items.json"
    items = json.loads(items_path.read_text(encoding="utf-8"))
    if not isinstance(items, list):
        raise ValueError("items.json must be a list")
    for item in items:
        if not {"item_id", "masked_text", "tokens"} <= set(item):
            raise ValueError(f"item missing required keys: {item.get('item_id')!r}")
    return items


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows


def _append_jsonl(path: Path, row: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def _resolve_price(model: str, probe_path: Path, price_in: float | None,
                   price_out: float | None) -> tuple[float, float]:
    if price_in is not None and price_out is not None:
        return price_in, price_out
    if probe_path.exists():
        probe = json.loads(probe_path.read_text(encoding="utf-8"))
        record = (probe.get("models") or {}).get(model) or {}
        price_in = price_in if price_in is not None else float(record.get("price_in") or 0.0)
        price_out = price_out if price_out is not None else float(record.get("price_out") or 0.0)
        if price_in or price_out:
            return price_in, price_out
    env_in = os.environ.get("LLM_PRICE_IN")
    env_out = os.environ.get("LLM_PRICE_OUT")
    price_in = price_in if price_in is not None else float(env_in or 0.0)
    price_out = price_out if price_out is not None else float(env_out or 0.0)
    return price_in, price_out


def cost_usd(prompt_tokens: int, completion_tokens: int, price_in: float, price_out: float) -> float:
    return (prompt_tokens * price_in + completion_tokens * price_out) / PER_MILLION


def _telemetry_row(item_id: str, model: str, completion: Completion | None, *,
                   retries: int, valid: bool, price_in: float, price_out: float) -> dict[str, Any]:
    """One telemetry row for one request (UC-13 success guarantee 3)."""
    if completion is None:
        return {
            "item_id": item_id,
            "model": model,
            "provider": None,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "latency_ms": 0.0,
            "cost_usd": 0.0,
            "retries": retries,
            "valid": False,
            "transport_failures": 1,
            "error": "transport",
        }
    return {
        "item_id": item_id,
        "model": model,
        "provider": completion.served_provider,
        "prompt_tokens": completion.prompt_tokens,
        "completion_tokens": completion.completion_tokens,
        "latency_ms": completion.latency_ms,
        "cost_usd": round(cost_usd(completion.prompt_tokens, completion.completion_tokens,
                                   price_in, price_out), 8),
        "retries": retries,
        "valid": valid,
        "transport_failures": 0,
    }


def _prediction(system: str, item: Mapping[str, Any], sha: str,
                reply: Mapping[str, Any] | None) -> dict[str, Any]:
    tokens = list(reply["tokens"]) if reply is not None else list(item["tokens"])
    return {
        "item_id": item["item_id"],
        "tokens": tokens,
        "lid": list(reply["lid"]) if reply is not None else [],
        "intent": reply["intent"] if reply is not None else None,
        "intent_scores": {reply["intent"]: 1.0} if reply is not None else {},
        "urgency": reply["urgency"] if reply is not None else None,
        "route": None,
        "valid": reply is not None,
        "system": system,
        "prompt_sha256": sha,
    }


def run(model: str, items: Sequence[Mapping[str, Any]], client: Client, *,
        cap_usd: float, out_dir: Path, price_in: float, price_out: float) -> int:
    """Run or resume the baseline; returns the process exit code.

    Every model request writes one telemetry row (with its own ``valid``); each finished
    item writes one prediction row and is checkpointed, so a restart skips completed item
    ids without re-billing them. The cost cap is checked before every request; on reaching
    it the run stops with ``EXIT_CAP`` and keeps the partial files.
    """
    pred_path = out_dir / "predictions" / f"llm-{_safe_name(model)}.jsonl"
    telemetry_path = out_dir / "metrics" / f"llm-{_safe_name(model)}.jsonl"

    done: set[str] = {row["item_id"] for row in read_jsonl(pred_path) if "item_id" in row}
    spent = sum(float(row.get("cost_usd") or 0.0) for row in read_jsonl(telemetry_path))
    system = f"llm-{model}"

    def call(messages: list[dict[str, str]], schema: Mapping[str, Any],
             item: Mapping[str, Any], retries: int) -> tuple[Completion | None, dict[str, Any] | None, str]:
        """Make one request, write its telemetry row, return (completion, reply, error)."""
        nonlocal spent
        completion: Completion | None = None
        reply: dict[str, Any] | None = None
        error = ""
        transport = False
        try:
            completion = client.complete(model, messages, schema, len(item["tokens"]))
            reply, error = prompt_mod.parse_reply(completion.content, item)
        except TransportError:
            transport = True

        row = _telemetry_row(item["item_id"], model, completion, retries=retries,
                             valid=reply is not None, price_in=price_in, price_out=price_out)
        _append_jsonl(telemetry_path, row)
        spent += float(row["cost_usd"])
        return completion, reply, ("transport" if transport else error)

    for item in items:
        item_id = item["item_id"]
        if item_id in done:
            continue
        if spent >= cap_usd:
            return EXIT_CAP

        n_tokens = len(item["tokens"])
        schema = prompt_mod.response_schema(n_tokens)
        sha = prompt_mod.prompt_sha256(item)
        messages = prompt_mod.build_messages(item)

        first, reply, error = call(messages, schema, item, retries=0)
        if reply is None and first is not None and error != "transport" and spent < cap_usd:
            correction = [
                *messages,
                {"role": "assistant", "content": first.content},
                {"role": "user", "content": prompt_mod.correction_message(error, n_tokens)},
            ]
            _second, reply, _error = call(correction, schema, item, retries=1)

        _append_jsonl(pred_path, _prediction(system, item, sha, reply))
        done.add(item_id)

    return EXIT_OK


def record_run_transport_failures(telemetry_path: Path, probe_path: Path, model: str) -> int:
    """Record this run's transport failures under ``probe.json: run_transport_failures``.

    UC-13 4a asks for transport failures to be reported separately, so they get their own
    key and never overwrite the preflight probe's per-model fields.
    """
    count = sum(1 for row in read_jsonl(telemetry_path) if row.get("error") == "transport")
    document: dict[str, Any] = {}
    if probe_path.exists():
        try:
            document = json.loads(probe_path.read_text(encoding="utf-8"))
        except ValueError:
            document = {}
    failures = document.get("run_transport_failures")
    if not isinstance(failures, dict):
        failures = {}
    failures[model] = count
    document["run_transport_failures"] = failures
    probe_path.parent.mkdir(parents=True, exist_ok=True)
    probe_path.write_text(
        json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return count


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the fair LLM baseline (ADR-0014).")
    parser.add_argument("--model", default=os.environ.get("LLM_MODEL"))
    parser.add_argument("--benchmark", type=Path, default=Path("benchmark/v1"))
    parser.add_argument("--cap-usd", type=float)
    parser.add_argument("--i-have-owner-approval", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("results"))
    parser.add_argument("--probe", type=Path, default=Path("results/probe.json"))
    parser.add_argument("--price-in", type=float)
    parser.add_argument("--price-out", type=float)
    parser.add_argument("--timeout", type=float, default=60.0)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.i_have_owner_approval:
        print("refusing to spend: pass --i-have-owner-approval after owner approval", file=sys.stderr)
        return EXIT_USAGE
    if args.cap_usd is None or args.cap_usd <= 0:
        print("refusing to run without a positive --cap-usd", file=sys.stderr)
        return EXIT_USAGE
    if not args.model:
        print("missing --model (or LLM_MODEL)", file=sys.stderr)
        return EXIT_USAGE

    base_url = os.environ.get("LLM_BASE_URL")
    key_name = os.environ.get("LLM_API_KEY_ENV", "LLM_API_KEY")
    api_key = os.environ.get(key_name)
    if not base_url or not api_key:
        print("set LLM_BASE_URL and LLM_API_KEY", file=sys.stderr)
        return EXIT_USAGE

    try:
        items = load_benchmark(args.benchmark)
    except (OSError, ValueError) as exc:
        print(f"cannot read benchmark: {exc}", file=sys.stderr)
        return EXIT_USAGE

    price_in, price_out = _resolve_price(args.model, args.probe, args.price_in, args.price_out)
    client = Client(base_url, api_key, timeout=args.timeout,
                    provider_pin=os.environ.get("LLM_PROVIDER_PIN"))
    code = run(args.model, items, client, cap_usd=args.cap_usd, out_dir=args.out,
               price_in=price_in, price_out=price_out)
    record_run_transport_failures(args.out / "metrics" / f"llm-{_safe_name(args.model)}.jsonl",
                                  args.probe, args.model)
    if code == EXIT_CAP:
        print("cap reached", file=sys.stderr)
    return code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
