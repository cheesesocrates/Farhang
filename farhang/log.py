"""Structured JSON logging with a fail-closed sensitive-field filter."""

from __future__ import annotations

import json
import logging
from typing import Any

_ALLOWED_FIELDS = ("message_id", "stage", "ms", "pack", "route", "error_type")
_SENSITIVE_FIELDS = frozenset(
    {"text", "masked_text", "vault", "original", "normalised_text"}
)
_HANDLER_MARKER = "_farhang_json_handler"


class _SensitiveFieldFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return _SENSITIVE_FIELDS.isdisjoint(record.__dict__)


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        event: dict[str, Any] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in _ALLOWED_FIELDS:
            if field in record.__dict__:
                event[field] = record.__dict__[field]
        return json.dumps(event, ensure_ascii=False, sort_keys=True, default=str)


def get_logger(name: str) -> logging.Logger:
    """Return an idempotent structured logger that drops sensitive records."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not any(getattr(handler, _HANDLER_MARKER, False) for handler in logger.handlers):
        handler = logging.StreamHandler()
        setattr(handler, _HANDLER_MARKER, True)
        handler.setFormatter(_JsonFormatter())
        handler.addFilter(_SensitiveFieldFilter())
        logger.addHandler(handler)
    return logger
