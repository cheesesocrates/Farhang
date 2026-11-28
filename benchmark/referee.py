from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path
from typing import Any, Sequence

BOOTSTRAP_RESAMPLES = 1_000
BOOTSTRAP_SEED = 20_261_128
LID_LABELS = ("UR", "EN", "OTH")
URGENCY_LABELS = {"CRITICAL", "HIGH", "NORMAL"}
ROUTE_LABELS = {"HANDLE", "LLM", "HUMAN_PRIORITY"}
INVALID = "INVALID"


class RefereeError(Exception):
    def __init__(self, message: str, exit_code: int = 3) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def exact_mcnemar(b: int, c: int) -> dict[str, int | float]:
    if not isinstance(b, int) or isinstance(b, bool) or b < 0:
        raise ValueError("b must be a non-negative integer")
    if not isinstance(c, int) or isinstance(c, bool) or c < 0:
        raise ValueError("c must be a non-negative integer")
    n = b + c
    if n == 0:
        p = 1.0
    else:
        tail = sum(math.comb(n, k) for k in range(min(b, c) + 1)) / (2**n)
        p = min(1.0, 2.0 * tail)
    return {"b": b, "c": c, "p": p}


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise RefereeError(f"cannot read {path}: {exc}") from exc


def _decode_json(data: bytes, path: Path) -> Any:
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RefereeError(f"unparseable JSON in {path}: {exc}") from exc


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise RefereeError(f"cannot read prediction file {path}: {exc}") from exc
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise RefereeError(f"unparseable prediction file {path} at line {line_number}: {exc}") from exc
        if not isinstance(row, dict):
            raise RefereeError(f"unparseable prediction file {path} at line {line_number}: expected an object")
        rows.append(row)
    return rows


def _load_benchmark(
    benchmark_path: Path,
    items_path: Path | None,
    gold_path: Path | None,
    tokenizer_version: str | None,
    privacy_version: str | None,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    metadata_path = benchmark_path / "benchmark.json" if benchmark_path.is_dir() else benchmark_path
    root = metadata_path.parent
    items_path = items_path or root / "items.json"
    gold_path = gold_path or root / "gold.json"
    metadata = _decode_json(_read_bytes(metadata_path), metadata_path)
    if not isinstance(metadata, dict):
        raise RefereeError(f"invalid benchmark metadata in {metadata_path}")

    item_bytes = _read_bytes(items_path)
    gold_bytes = _read_bytes(gold_path)
    for key, data in (("items_sha256", item_bytes), ("gold_sha256", gold_bytes)):
        expected = metadata.get(key)
        actual = hashlib.sha256(data).hexdigest()
        if not isinstance(expected, str) or expected != actual:
            raise RefereeError(f"benchmark modified: {key} expected {expected} got {actual}", 2)

    for key, supplied in (("tokenizer_version", tokenizer_version), ("privacy_version", privacy_version)):
        expected = metadata.get(key)
        if supplied is not None and expected != supplied:
            raise RefereeError(f"benchmark version mismatch: {key} expected {expected} got {supplied}", 2)

    items = _decode_json(item_bytes, items_path)
    gold = _decode_json(gold_bytes, gold_path)
    if not isinstance(items, list) or not isinstance(gold, list):
        raise RefereeError("invalid benchmark: items.json and gold.json must contain arrays")
    if metadata.get("n_items") is not None and metadata.get("n_items") != len(items):
        raise RefereeError(f"benchmark modified: n_items expected {metadata.get('n_items')} got {len(items)}", 2)
    if not items:
        raise RefereeError("invalid benchmark: no items")

    item_by_id: dict[str, dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("item_id"), str):
            raise RefereeError("invalid benchmark: every item needs a string item_id")
        item_id = item["item_id"]
        if item_id in item_by_id:
            raise RefereeError(f"invalid benchmark: duplicate item_id {item_id}")
        if not isinstance(item.get("tokens"), list) or not all(isinstance(t, str) for t in item["tokens"]):
            raise RefereeError(f"invalid benchmark: tokens must be strings for {item_id}")
        item_by_id[item_id] = item

    gold_by_id: dict[str, dict[str, Any]] = {}
    for row in gold:
        if not isinstance(row, dict) or not isinstance(row.get("item_id"), str):
            raise RefereeError("invalid benchmark: every gold row needs a string item_id")
        item_id = row["item_id"]
        if item_id not in item_by_id or item_id in gold_by_id:
            raise RefereeError(f"invalid benchmark: unknown or duplicate gold item_id {item_id}")
        labels = row.get("lid")
        if not isinstance(labels, list) or len(labels) != len(item_by_id[item_id]["tokens"]):
            raise RefereeError(f"invalid benchmark: LID alignment failed for {item_id}")
        if any(label not in (*LID_LABELS, "IGN") for label in labels):
            raise RefereeError(f"invalid benchmark: invalid gold LID label for {item_id}")
        if not isinstance(row.get("intent"), str) or not row["intent"]:
            raise RefereeError(f"invalid benchmark: invalid intent for {item_id}")
        if row.get("urgency") not in URGENCY_LABELS:
            raise RefereeError(f"invalid benchmark: invalid urgency for {item_id}")
        gold_by_id[item_id] = row
    if len(gold_by_id) != len(items):
        raise RefereeError("invalid benchmark: missing gold rows")
    return metadata, items, gold


def _blank_record(item_id: str) -> dict[str, Any]:
    return {
        "item_id": item_id,
        "present": False,
        "valid": False,
        "lid": None,
        "intent": None,
        "urgency": None,
        "route": None,
        "errors": ["missing item"],
    }


def _load_predictions(
    path: Path, items: list[dict[str, Any]]
) -> tuple[str, list[dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    rows = _load_jsonl(path)
    item_ids = [item["item_id"] for item in items]
    item_by_id = {item["item_id"]: item for item in items}
    system_names = {row["system"] for row in rows if isinstance(row.get("system"), str) and row["system"]}
    if len(system_names) > 1:
        raise RefereeError(f"unparseable prediction file {path}: multiple system names")
    system = next(iter(system_names), path.stem)
    has_lid = any("lid" in row and row["lid"] is not None for row in rows)

    records = {item_id: _blank_record(item_id) for item_id in item_ids}
    errors_by_id = {item_id: records[item_id]["errors"] for item_id in item_ids}
    seen: set[str] = set()
    extra_errors: list[dict[str, Any]] = []

    for line_number, row in enumerate(rows, 1):
        item_id = row.get("item_id")
        if not isinstance(item_id, str) or item_id not in item_by_id:
            extra_errors.append({"item_id": str(item_id), "line": line_number, "errors": ["extra item"]})
            continue
        if item_id in seen:
            records[item_id]["valid"] = False
            records[item_id]["errors"].append(f"duplicate item at line {line_number}")
            continue
        seen.add(item_id)
        item = item_by_id[item_id]
        errors: list[str] = []
        tokens = row.get("tokens")
        if not isinstance(tokens, list) or tokens != item["tokens"]:
            errors.append("tokens do not match benchmark exactly")

        lid = row.get("lid")
        if has_lid:
            if not isinstance(lid, list) or len(lid) != len(item["tokens"]):
                errors.append("LID labels do not align with benchmark tokens")
            elif any(label not in LID_LABELS for label in lid):
                errors.append("invalid LID label")
        else:
            lid = None

        intent = row.get("intent")
        if not isinstance(intent, str) or not intent:
            errors.append("invalid or missing intent")
            intent = None
        urgency = row.get("urgency")
        if urgency not in URGENCY_LABELS:
            errors.append("invalid or missing urgency")
            urgency = None
        route = row.get("route")
        if route not in ROUTE_LABELS:
            errors.append("invalid or missing route")
            route = None
        valid_flag = row.get("valid", True)
        if not isinstance(valid_flag, bool):
            errors.append("valid must be boolean")
        elif not valid_flag:
            errors.append("valid:false")

        records[item_id] = {
            "item_id": item_id,
            "present": True,
            "valid": not errors,
            "lid": lid if isinstance(lid, list) else None,
            "intent": intent,
            "urgency": urgency,
            "route": route,
            "errors": errors,
        }
        errors_by_id[item_id] = errors

    for item_id in item_ids:
        if item_id not in seen:
            records[item_id] = _blank_record(item_id)
            errors_by_id[item_id] = records[item_id]["errors"]

    ordered_records = [records[item_id] for item_id in item_ids]
    validation_errors = [
        {"item_id": item_id, "errors": list(errors_by_id[item_id])}
        for item_id in item_ids
        if errors_by_id[item_id]
    ]
    validation_errors.extend(extra_errors)
    invalid_benchmark_items = sum(not record["valid"] for record in ordered_records)
    stats = {
        "invalid_items": invalid_benchmark_items + len(extra_errors),
        "invalid_benchmark_items": invalid_benchmark_items,
        "missing_items": sum(not record["present"] for record in ordered_records),
        "extra_items": len(extra_errors),
        "duplicate_items": sum(
            any(error.startswith("duplicate item") for error in record["errors"])
            for record in ordered_records
        ),
        "has_lid": has_lid,
    }
    return system, ordered_records, stats, validation_errors


def _safe_ratio(numerator: int | float, denominator: int | float) -> float | None:
    return float(numerator) / float(denominator) if denominator else None


def _prf(tp: int, predicted: int, gold: int) -> tuple[float | None, float | None, float | None]:
    if predicted == 0 and gold == 0:
        return None, None, None
    precision = _safe_ratio(tp, predicted)
    recall = _safe_ratio(tp, gold)
    precision = 0.0 if precision is None else precision
    recall = 0.0 if recall is None else recall
    f1 = 2.0 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def _macro_f1(per_label: dict[str, dict[str, float | None]]) -> float | None:
    values = [values["f1"] for values in per_label.values() if values["f1"] is not None]
    return sum(values) / len(values) if values else None


def _compute_lid(
    records: list[dict[str, Any]],
    gold_by_id: dict[str, dict[str, Any]],
    indices: Sequence[int],
    available: bool,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "available": available,
        "accuracy": None,
        "macro_f1": None,
        "per_label": {label: {"precision": None, "recall": None, "f1": None} for label in LID_LABELS},
        "oth_precision": None,
        "oth_recall": None,
        "ur_en_only_accuracy": None,
    }
    if not available:
        return result

    tp = {label: 0 for label in LID_LABELS}
    predicted = {label: 0 for label in LID_LABELS}
    gold_counts = {label: 0 for label in LID_LABELS}
    correct = 0
    total = 0
    ur_en_correct = 0
    ur_en_total = 0

    for index in indices:
        record = records[index]
        gold_lid = gold_by_id[record["item_id"]]["lid"]
        pred_lid = record["lid"]
        usable_pred = isinstance(pred_lid, list) and len(pred_lid) == len(gold_lid)
        for token_index, gold_label in enumerate(gold_lid):
            if gold_label == "IGN":
                continue
            pred_label = pred_lid[token_index] if usable_pred else None
            total += 1
            gold_counts[gold_label] += 1
            if pred_label in LID_LABELS:
                predicted[pred_label] += 1
            if record["valid"] and pred_label == gold_label:
                tp[gold_label] += 1
                correct += 1
            if gold_label in {"UR", "EN"}:
                ur_en_total += 1
                if record["valid"] and pred_label == gold_label:
                    ur_en_correct += 1

    per_label: dict[str, dict[str, float | None]] = {}
    for label in LID_LABELS:
        precision, recall, f1 = _prf(tp[label], predicted[label], gold_counts[label])
        per_label[label] = {"precision": precision, "recall": recall, "f1": f1}
    result.update(
        {
            "accuracy": _safe_ratio(correct, total),
            "macro_f1": _macro_f1(per_label),
            "per_label": per_label,
            "oth_precision": per_label["OTH"]["precision"],
            "oth_recall": per_label["OTH"]["recall"],
            "ur_en_only_accuracy": _safe_ratio(ur_en_correct, ur_en_total),
        }
    )
    return result


def _intent_labels(gold: list[dict[str, Any]]) -> list[str]:
    return sorted({row["intent"] for row in gold})


def _compute_intent(
    records: list[dict[str, Any]],
    gold_by_id: dict[str, dict[str, Any]],
    indices: Sequence[int],
    labels: list[str],
    include_confusion: bool,
) -> dict[str, Any]:
    tp = {label: 0 for label in labels}
    predicted = {label: 0 for label in labels}
    gold_counts = {label: 0 for label in labels}
    correct = 0
    confusion = {gold_label: {pred_label: 0 for pred_label in [*labels, INVALID]} for gold_label in labels}

    for index in indices:
        record = records[index]
        gold_label = gold_by_id[record["item_id"]]["intent"]
        pred_label = record["intent"] if record["intent"] in labels else INVALID
        gold_counts[gold_label] += 1
        if pred_label in labels:
            predicted[pred_label] += 1
        if record["valid"] and pred_label == gold_label:
            tp[gold_label] += 1
            correct += 1
        if include_confusion:
            confusion[gold_label][pred_label] += 1

    per_label: dict[str, dict[str, float | None]] = {}
    for label in labels:
        precision, recall, f1 = _prf(tp[label], predicted[label], gold_counts[label])
        per_label[label] = {"precision": precision, "recall": recall, "f1": f1}
    result: dict[str, Any] = {
        "accuracy": _safe_ratio(correct, len(indices)),
        "macro_f1": _macro_f1(per_label),
        "per_label": per_label,
    }
    if include_confusion:
        used_columns = [label for label in [*labels, INVALID] if any(confusion[row][label] for row in labels)]
        result["confusion_matrix"] = {
            row: {column: confusion[row][column] for column in used_columns} for row in labels
        }
    return result


def _compute_urgency(
    records: list[dict[str, Any]], gold_by_id: dict[str, dict[str, Any]], indices: Sequence[int]
) -> dict[str, float | None]:
    tp = 0
    predicted = 0
    gold_count = 0
    for index in indices:
        record = records[index]
        gold_critical = gold_by_id[record["item_id"]]["urgency"] == "CRITICAL"
        pred_critical = record["urgency"] == "CRITICAL"
        gold_count += int(gold_critical)
        predicted += int(pred_critical)
        if record["valid"] and gold_critical and pred_critical:
            tp += 1
    precision, recall, _ = _prf(tp, predicted, gold_count)
    return {"critical_recall": recall, "critical_precision": precision}


def _compute_routing(
    records: list[dict[str, Any]], gold_by_id: dict[str, dict[str, Any]], indices: Sequence[int]
) -> dict[str, float | None]:
    route_counts = {route: 0 for route in ROUTE_LABELS}
    handle_correct = 0
    for index in indices:
        record = records[index]
        route = record["route"]
        if route in ROUTE_LABELS:
            route_counts[route] += 1
        if record["valid"] and route == "HANDLE" and record["intent"] == gold_by_id[record["item_id"]]["intent"]:
            handle_correct += 1
    total = len(indices)
    return {
        "handle_share": _safe_ratio(route_counts["HANDLE"], total),
        "llm_share": _safe_ratio(route_counts["LLM"], total),
        "human_priority_share": _safe_ratio(route_counts["HUMAN_PRIORITY"], total),
        "handle_precision": _safe_ratio(handle_correct, route_counts["HANDLE"]),
    }


def _percentile(values: Sequence[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * percentile / 100.0
    lower = math.floor(position)
    upper = math.ceil(position)
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def _number(row: dict[str, Any], key: str, default: float = 0.0) -> float:
    value = row.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise RefereeError(f"invalid metrics value for {key}: {value}")
    return float(value)


def _load_metrics(path: Path, item_ids: set[str]) -> dict[str, dict[str, Any]]:
    rows = _load_jsonl(path)
    aggregated: dict[str, dict[str, Any]] = {}
    for row in rows:
        item_id = row.get("item_id")
        if not isinstance(item_id, str) or item_id not in item_ids:
            continue
        prompt_tokens = _number(row, "prompt_tokens")
        cost = _number(row, "cost_usd")
        latency = _number(row, "latency_ms") if "latency_ms" in row else None
        retries_value = row.get("retries", 0)
        if isinstance(retries_value, bool) or not isinstance(retries_value, int) or retries_value < 0:
            raise RefereeError(f"invalid metrics value for retries: {retries_value}")
        is_llm_call = row.get("route", "LLM") == "LLM"
        calls = 1 + retries_value if is_llm_call else 0
        entry = aggregated.setdefault(
            item_id, {"prompt_tokens": 0.0, "calls": 0.0, "cost": 0.0, "latencies": []}
        )
        entry["prompt_tokens"] += prompt_tokens
        entry["calls"] += calls
        entry["cost"] += cost
        if latency is not None:
            entry["latencies"].append(latency)
    return aggregated


def _compute_efficiency(
    records: list[dict[str, Any]],
    indices: Sequence[int],
    telemetry: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    available = telemetry is not None
    result: dict[str, Any] = {
        "available": available,
        "llm_tokens_per_1000": None,
        "llm_calls_per_1000": None,
        "cost_per_1000": None,
        "p50_latency_ms": None,
        "p95_latency_ms": None,
    }
    if telemetry is None:
        return result
    prompt_tokens = 0.0
    calls = 0.0
    cost = 0.0
    latencies: list[float] = []
    for index in indices:
        entry = telemetry.get(records[index]["item_id"])
        if entry is None:
            continue
        prompt_tokens += entry["prompt_tokens"]
        calls += entry["calls"]
        cost += entry["cost"]
        latencies.extend(entry["latencies"])
    scale = 1_000.0 / len(indices) if indices else 0.0
    result.update(
        {
            "llm_tokens_per_1000": prompt_tokens * scale,
            "llm_calls_per_1000": calls * scale,
            "cost_per_1000": cost * scale,
            "p50_latency_ms": _percentile(latencies, 50.0),
            "p95_latency_ms": _percentile(latencies, 95.0),
        }
    )
    return result


def _compute_metrics(
    records: list[dict[str, Any]],
    gold_by_id: dict[str, dict[str, Any]],
    indices: Sequence[int],
    has_lid: bool,
    intent_labels: list[str],
    telemetry: dict[str, dict[str, Any]] | None,
    include_confusion: bool,
) -> dict[str, Any]:
    return {
        "lid": _compute_lid(records, gold_by_id, indices, has_lid),
        "intent": _compute_intent(records, gold_by_id, indices, intent_labels, include_confusion),
        "urgency": _compute_urgency(records, gold_by_id, indices),
        "routing": _compute_routing(records, gold_by_id, indices),
        "efficiency": _compute_efficiency(records, indices, telemetry),
    }


def _path_value(value: Any, path: tuple[str, ...]) -> Any:
    for key in path:
        value = value[key]
    return value


def _interval(samples: list[dict[str, Any]], path: tuple[str, ...]) -> tuple[float | None, float | None]:
    values = []
    for sample in samples:
        value = _path_value(sample, path)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            values.append(float(value))
    return _percentile(values, 2.5), _percentile(values, 97.5)


def _with_intervals(current: Any, samples: list[dict[str, Any]], path: tuple[str, ...] = ()) -> Any:
    if isinstance(current, dict):
        return {
            key: value if key == "confusion_matrix" else _with_intervals(value, samples, (*path, key))
            for key, value in current.items()
        }
    if isinstance(current, bool):
        return current
    if current is None or isinstance(current, (int, float)):
        low, high = _interval(samples, path)
        return {"value": current, "ci_low": low, "ci_high": high}
    return current


def _critical_misses(records: list[dict[str, Any]], gold_by_id: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    misses = []
    for record in records:
        gold = gold_by_id[record["item_id"]]
        if gold["urgency"] != "CRITICAL":
            continue
        if not (record["valid"] and record["urgency"] == "CRITICAL"):
            misses.append(
                {
                    "item_id": record["item_id"],
                    "gold_intent": gold["intent"],
                    "predicted_intent": record["intent"],
                    "predicted_urgency": record["urgency"],
                    "valid": record["valid"],
                }
            )
    return misses


def _metric_text(metric: dict[str, Any], with_ci: bool = True) -> str:
    value = metric.get("value")
    if value is None:
        return "—"
    text = f"{value:.4f}"
    if with_ci and metric.get("ci_low") is not None and metric.get("ci_high") is not None:
        text += f" [{metric['ci_low']:.4f}, {metric['ci_high']:.4f}]"
    return text


def _markdown(scores: dict[str, Any]) -> str:
    lines = [
        "# Referee scores",
        "",
        f"Benchmark: `{scores['benchmark']['version']}` ({scores['benchmark']['n_items']} items)",
        "",
        "| System | Intent acc [95% CI] | CRITICAL recall | LLM calls / 1k | Cost / 1k msgs | p50 latency |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    systems = scores["systems"]
    for name in sorted(systems):
        metrics = systems[name]["metrics"]
        lines.append(
            "| "
            + " | ".join(
                [
                    name,
                    _metric_text(metrics["intent"]["accuracy"]),
                    _metric_text(metrics["urgency"]["critical_recall"]),
                    _metric_text(metrics["efficiency"]["llm_calls_per_1000"], False),
                    _metric_text(metrics["efficiency"]["cost_per_1000"], False),
                    _metric_text(metrics["efficiency"]["p50_latency_ms"], False),
                ]
            )
            + " |"
        )

    for name in sorted(systems):
        system = systems[name]
        metrics = system["metrics"]
        lines.extend(
            [
                "",
                f"## {name}",
                "",
                f"Invalid items: {system['invalid_items']} "
                f"(benchmark {system['invalid_benchmark_items']}, missing {system['missing_items']}, "
                f"extra {system['extra_items']}, duplicate {system['duplicate_items']}).",
                "",
                "### Token LID",
                "",
            ]
        )
        if not metrics["lid"]["available"]:
            lines.append("LID metrics unavailable: this system has no LID output.")
        else:
            lines.extend(
                [
                    f"Accuracy: {_metric_text(metrics['lid']['accuracy'])}; "
                    f"macro-F1: {_metric_text(metrics['lid']['macro_f1'])}; "
                    f"UR/EN-only accuracy: {_metric_text(metrics['lid']['ur_en_only_accuracy'])}.",
                    "",
                    "| Label | Precision | Recall | F1 |",
                    "|---|---:|---:|---:|",
                ]
            )
            for label, values in metrics["lid"]["per_label"].items():
                lines.append(
                    f"| {label} | {_metric_text(values['precision'])} | "
                    f"{_metric_text(values['recall'])} | {_metric_text(values['f1'])} |"
                )
        lines.extend(
            [
                "",
                "### Intent per-label scores",
                "",
                "| Label | Precision | Recall | F1 |",
                "|---|---:|---:|---:|",
            ]
        )
        for label, values in metrics["intent"]["per_label"].items():
            lines.append(
                f"| {label} | {_metric_text(values['precision'])} | "
                f"{_metric_text(values['recall'])} | {_metric_text(values['f1'])} |"
            )
        lines.extend(
            [
                "",
                "### Urgency and routing",
                "",
                f"CRITICAL precision: {_metric_text(metrics['urgency']['critical_precision'])}; "
                f"HANDLE precision: {_metric_text(metrics['routing']['handle_precision'])}.",
                "",
                f"Route shares: HANDLE {_metric_text(metrics['routing']['handle_share'], False)}, "
                f"LLM {_metric_text(metrics['routing']['llm_share'], False)}, "
                f"HUMAN_PRIORITY {_metric_text(metrics['routing']['human_priority_share'], False)}.",
                "",
                "### Intent confusion matrix",
                "",
            ]
        )
        confusion = metrics["intent"]["confusion_matrix"]
        columns = sorted({column for row in confusion.values() for column in row})
        lines.append("| Gold \\ Predicted | " + " | ".join(columns) + " |")
        lines.append("|---|---|" + "---:|" * len(columns))
        for gold_label, row in confusion.items():
            lines.append(f"| {gold_label} | " + " | ".join(str(row[column]) for column in columns) + " |")

    if scores["mcnemar"]:
        lines.extend(["", "## Exact McNemar comparisons", "", "| Pair | b | c | p |", "|---|---:|---:|---:|"])
        for pair, values in scores["mcnemar"].items():
            lines.append(f"| {pair} | {values['b']} | {values['c']} | {values['p']:.4f} |")
    return "\n".join(lines) + "\n"


def _critical_markdown(scores: dict[str, Any]) -> str:
    lines = ["# CRITICAL misses", ""]
    for name in sorted(scores["systems"]):
        misses = scores["systems"][name]["critical_misses"]
        lines.extend([f"## {name}", ""])
        if not misses:
            lines.extend(["None.", ""])
            continue
        lines.extend(
            [
                "| Item | Gold intent | Predicted intent | Predicted urgency | Valid |",
                "|---|---|---|---|---|",
            ]
        )
        for miss in misses:
            lines.append(
                f"| {miss['item_id']} | {miss['gold_intent']} | {miss['predicted_intent'] or '—'} | "
                f"{miss['predicted_urgency'] or '—'} | {str(miss['valid']).lower()} |"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _canonical_json(value: Any, level: int = 0) -> str:
    indent = "  " * level
    child_indent = "  " * (level + 1)
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("non-finite float in scores")
        if value == 0:
            value = 0.0
        return f"{value:.4f}"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        if not value:
            return "[]"
        return "[\n" + ",\n".join(child_indent + _canonical_json(item, level + 1) for item in value) + "\n" + indent + "]"
    if isinstance(value, dict):
        if not value:
            return "{}"
        entries = []
        for key in sorted(value):
            entries.append(
                child_indent
                + json.dumps(str(key), ensure_ascii=False)
                + ": "
                + _canonical_json(value[key], level + 1)
            )
        return "{\n" + ",\n".join(entries) + "\n" + indent + "}"
    raise TypeError(f"unsupported JSON value: {type(value).__name__}")


def _write_outputs(out: Path, scores: dict[str, Any]) -> str:
    markdown = _markdown(scores)
    critical = _critical_markdown(scores)
    try:
        out.mkdir(parents=True, exist_ok=True)
        (out / "scores.json").write_text(_canonical_json(scores) + "\n", encoding="utf-8", newline="\n")
        (out / "scores.md").write_text(markdown, encoding="utf-8", newline="\n")
        (out / "critical_misses.md").write_text(critical, encoding="utf-8", newline="\n")
    except OSError as exc:
        raise RefereeError(f"cannot write outputs to {out}: {exc}") from exc
    return markdown


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Score predictions against a digest-frozen Farhang benchmark.")
    parser.add_argument("--benchmark", required=True, type=Path, help="Benchmark directory or benchmark.json")
    parser.add_argument("--items", type=Path, help="Override items.json path")
    parser.add_argument("--gold", type=Path, help="Override gold.json path")
    parser.add_argument("--pred", required=True, action="append", type=Path, help="Prediction JSONL; repeatable")
    parser.add_argument("--metrics", action="append", type=Path, help="Telemetry JSONL in --pred order; repeatable")
    parser.add_argument("--out", required=True, type=Path, help="Output directory")
    parser.add_argument("--tokenizer-version", help="Expected current tokenizer version")
    parser.add_argument("--privacy-version", help="Expected current privacy version")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    metrics_paths = args.metrics or []
    if metrics_paths and len(metrics_paths) != len(args.pred):
        print("referee: provide exactly one --metrics file per --pred file, or none", file=sys.stderr)
        return 3
    try:
        metadata, items, gold = _load_benchmark(
            args.benchmark, args.items, args.gold, args.tokenizer_version, args.privacy_version
        )
        gold_by_id = {row["item_id"]: row for row in gold}
        item_ids = {item["item_id"] for item in items}
        loaded = []
        for index, prediction_path in enumerate(args.pred):
            name, records, stats, validation_errors = _load_predictions(prediction_path, items)
            telemetry = None
            if metrics_paths:
                telemetry = _load_metrics(metrics_paths[index], item_ids)
            loaded.append((name, records, stats, validation_errors, telemetry))
            for error in validation_errors:
                if any("tokens do not match" in message for message in error["errors"]):
                    print(f"{name}: token mismatch on {error['item_id']}", file=sys.stderr)

        names = [entry[0] for entry in loaded]
        if len(set(names)) != len(names):
            raise RefereeError("prediction files must have distinct system names")

        rng = random.Random(BOOTSTRAP_SEED)
        resamples = [
            [rng.randrange(len(items)) for _ in range(len(items))]
            for _ in range(BOOTSTRAP_RESAMPLES)
        ]
        systems: dict[str, Any] = {}
        correctness: dict[str, list[bool]] = {}
        for name, records, stats, validation_errors, telemetry in sorted(loaded, key=lambda entry: entry[0]):
            labels = _intent_labels(gold)
            indices = list(range(len(items)))
            raw = _compute_metrics(records, gold_by_id, indices, stats["has_lid"], labels, telemetry, True)
            samples = [
                _compute_metrics(records, gold_by_id, sample, stats["has_lid"], labels, telemetry, False)
                for sample in resamples
            ]
            systems[name] = {
                "n_items": len(items),
                "invalid_items": stats["invalid_items"],
                "invalid_benchmark_items": stats["invalid_benchmark_items"],
                "missing_items": stats["missing_items"],
                "extra_items": stats["extra_items"],
                "duplicate_items": stats["duplicate_items"],
                "validation_errors": validation_errors,
                "metrics": _with_intervals(raw, samples),
                "critical_misses": _critical_misses(records, gold_by_id),
            }
            correctness[name] = [
                record["valid"] and record["intent"] == gold_by_id[record["item_id"]]["intent"]
                for record in records
            ]

        mcnemar: dict[str, Any] = {}
        ordered_names = sorted(systems)
        for left_index, left in enumerate(ordered_names):
            for right in ordered_names[left_index + 1 :]:
                b = sum(a and not other for a, other in zip(correctness[left], correctness[right]))
                c = sum(not a and other for a, other in zip(correctness[left], correctness[right]))
                mcnemar[f"{left} vs {right}"] = exact_mcnemar(b, c)

        scores = {
            "benchmark": {
                "version": metadata.get("version", args.benchmark.name),
                "n_items": len(items),
                "items_sha256": metadata["items_sha256"],
                "gold_sha256": metadata["gold_sha256"],
                "tokenizer_version": metadata.get("tokenizer_version"),
                "privacy_version": metadata.get("privacy_version"),
            },
            "bootstrap": {
                "confidence": 0.95,
                "resamples": BOOTSTRAP_RESAMPLES,
                "seed": BOOTSTRAP_SEED,
            },
            "systems": systems,
            "mcnemar": mcnemar,
        }
        markdown = _write_outputs(args.out, scores)
        sys.stdout.write(markdown)
        return 0
    except RefereeError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
