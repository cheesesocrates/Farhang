"""WP-M6: the in-memory review queue (UC-06, FR-27)."""

from __future__ import annotations

from farhang.learning import ReviewQueue

from _support import make_result  # noqa: F401 - pytest fixture


def test_AT_06_1_unknown_variant_result_enters_the_queue(make_result):
    queue = ReviewQueue()
    result = make_result(flags=("unknown_variant",), method="unknown_variant")

    assert queue.offer(result) is True

    item = queue.get("m1")
    assert item is not None
    assert item.status == "open"
    assert item.pack == "xx-mini"
    assert item.masked_text == "pesy nahi"
    assert [token.text for token in item.flagged_tokens] == ["pesy"]
    assert [score.intent for score in item.top3] == ["out_of_scope", "transfer_failed"]
    assert queue.list("xx-mini") == [item]
    assert queue.list("xx-mini", "resolved") == []


def test_clean_result_is_not_queued(make_result):
    queue = ReviewQueue()

    assert queue.offer(make_result(flags=(), method="lookup")) is False
    assert queue.get("m1") is None


def test_low_confidence_item_has_no_flagged_tokens(make_result):
    queue = ReviewQueue()
    queue.offer(make_result(flags=("low_confidence",), method="lower", surface="hello"))

    item = queue.get("m1")
    assert item is not None
    assert item.flagged_tokens == ()
    assert item.status == "open"


def test_get_unknown_message_returns_none():
    assert ReviewQueue().get("missing") is None


def test_set_status_and_dismiss(make_result):
    queue = ReviewQueue()
    queue.offer(make_result())

    resolved = queue.set_status("m1", "resolved")
    assert resolved is not None and resolved.status == "resolved"
    assert queue.list("xx-mini", "open") == []
    assert queue.list("xx-mini", "resolved")[0].message_id == "m1"

    dismissed = queue.dismiss("m1")
    assert dismissed is not None and dismissed.status == "dismissed"
    assert queue.set_status("missing", "resolved") is None
    assert queue.dismiss("missing") is None


def test_queue_is_capped_and_evicts_the_oldest(make_result):
    queue = ReviewQueue(cap=2)
    for number in range(3):
        assert queue.offer(make_result(message_id=f"m{number}")) is True

    assert queue.get("m0") is None
    assert queue.get("m1") is not None
    assert queue.get("m2") is not None
    assert [item.message_id for item in queue.list("xx-mini")] == ["m1", "m2"]
