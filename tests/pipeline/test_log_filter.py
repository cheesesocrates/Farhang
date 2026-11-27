"""ADR-0012 logging filter."""

from __future__ import annotations

import logging

from farhang.log import get_logger


def test_sensitive_records_dropped(capsys):
    log = get_logger("farhang.test")
    log.info("ok", extra={"stage": "lid", "ms": 1.0})
    log.info("bad", extra={"text": "35202-1234567-1"})
    log.info("bad2", extra={"masked_text": "x"})
    err = capsys.readouterr().err
    assert '"stage": "lid"' in err
    assert "35202" not in err and "bad2" not in err


def test_idempotent():
    a = get_logger("farhang.idem")
    b = get_logger("farhang.idem")
    assert a is b and len([h for h in a.handlers if isinstance(h, logging.StreamHandler)]) == 1
