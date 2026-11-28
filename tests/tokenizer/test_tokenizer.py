"""Shared tokenizer behavior, offsets, robustness, and timing."""

import random
import time

import pytest

from farhang.tokenizer import tokenize, tokenize_plain


@pytest.mark.parametrize(("text", "expected", "kind"), [
    ("hello", "hello", "word"), ("nhi", "nhi", "word"),
    ("kya", "kya", "word"), ("bank", "bank", "word"),
    ("a/c", "a/c", "word"), ("A/C", "A/C", "word"),
    ("don't", "don't", "word"), ("us'ka", "us'ka", "word"),
    ("can’t", "can’t", "word"), ("123", "123", "number"),
    ("0", "0", "number"), ("1,500", "1,500", "number"),
    ("1,500.25", "1,500.25", "number"), ("5k", "5k", "amount"),
    ("500rs", "500rs", "amount"), ("2KG", "2KG", "amount"),
    ("<CNIC_1>", "<CNIC_1>", "placeholder"),
    ("<PHONE_2>", "<PHONE_2>", "placeholder"),
    ("<CARD_1>", "<CARD_1>", "placeholder"),
    ("<EMAIL_1>", "<EMAIL_1>", "placeholder"),
    ("<IBAN_1>", "<IBAN_1>", "placeholder"),
    ("https://example.com/a", "https://example.com/a", "url"),
    ("http://example.org", "http://example.org", "url"),
    ("www.example.com", "www.example.com", "url"),
    ("person@example.com", "person@example.com", "url"),
    ("#help", "#help", "hashtag"), ("#help_2", "#help_2", "hashtag"),
    ("@bank", "@bank", "mention"), ("@user_1", "@user_1", "mention"),
    ("😀", "😀", "emoji"), ("👍🏽", "👍🏽", "emoji"),
    ("👩🏽‍💻", "👩🏽‍💻", "emoji"), ("👨‍👩‍👧‍👦", "👨‍👩‍👧‍👦", "emoji"),
    ("🇵🇰", "🇵🇰", "emoji"), ("1️⃣", "1️⃣", "emoji"),
    ("❤️", "❤️", "emoji"), ("اردو", "اردو", "arabic_script"),
    ("پیسے", "پیسے", "arabic_script"), ("عَرَبِي", "عَرَبِي", "arabic_script"),
    ("!", "!", "punct"), ("?", "?", "punct"), ("/", "/", "punct"),
    (".", ".", "punct"), (",", ",", "punct"), ("_", "_", "punct"),
])
def test_atomic_cases(text, expected, kind):
    tokens = tokenize(text, range(len(text) + 1))
    assert [(t.text, t.kind, t.start, t.end) for t in tokens] == [
        (expected, kind, 0, len(text))
    ]


def test_mixed_script_punctuation_and_plain():
    text = "helloاردو 5k!!! a/c <PHONE_1>"
    expected = ["hello", "اردو", "5k", "!", "!", "!", "a/c", "<PHONE_1>"]
    tokens = tokenize(text, range(len(text) + 1))
    assert [t.text for t in tokens] == tokenize_plain(text) == expected
    assert [t.idx for t in tokens] == list(range(len(tokens)))
    assert all(text[t.start:t.end] == t.text for t in tokens)


def test_AT_01_2_placeholder_original_offsets():
    text = "call <PHONE_1> now"
    offsets = tuple(range(5)) + (5,) * len("<PHONE_1>") + (16, 17, 18, 19, 20)
    tokens = tokenize(text, offsets)
    assert (tokens[1].text, tokens[1].kind, tokens[1].start, tokens[1].end) == (
        "<PHONE_1>", "placeholder", 5, 16
    )
    assert (tokens[2].start, tokens[2].end) == (17, 20)


def test_AT_01_1_golden_tokenization():
    assert tokenize_plain("mere acc se 5k kat gaye easypaisa pe bheje the mila nhi") == [
        "mere", "acc", "se", "5k", "kat", "gaye", "easypaisa", "pe", "bheje", "the", "mila", "nhi"
    ]


def test_AT_01_6_deterministic():
    text = "a/c اردو 👩🏽‍💻 <CARD_1>"
    assert tokenize(text, range(len(text) + 1)) == tokenize(text, range(len(text) + 1))


def test_unicode_fuzz_seeded():
    rng = random.Random(12345)
    for _ in range(1000):
        text = "".join(chr(rng.randrange(0x110000)) for _ in range(rng.randrange(80)))
        tokens = tokenize(text, range(len(text) + 1))
        assert all(text[t.start:t.end] == t.text for t in tokens)
        assert [t.idx for t in tokens] == list(range(len(tokens)))


def test_performance_200_chars():
    text = ("mere a/c se 5k kat gaye 👩🏽‍💻 " * 10)[:200]
    offsets = range(len(text) + 1)
    start = time.perf_counter()
    for _ in range(1000):
        tokenize(text, offsets)
    assert (time.perf_counter() - start) / 1000 < 0.001
