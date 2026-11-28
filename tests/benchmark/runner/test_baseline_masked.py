"""AT-13.5 / NFR-04: the baseline receives exactly the masked text, never raw PII.

The item is built by running the real privacy masker over text containing a canonical
canary, so this proves both that masking happens before prompting and that the request body
carries no canary digits.
"""

from __future__ import annotations

from typing import Any

from benchmark import prompt, run_llm
from farhang import ingest, privacy

CANARY_PHONE = "03001234567"
CANARY_CNIC = "35202-1234567-1"


def _masked_item(text: str) -> dict[str, Any]:
    masked = privacy.mask(ingest.prepare(text))
    tokens = masked.masked_text.split()
    return {"item_id": "u9001", "masked_text": masked.masked_text, "tokens": tokens}


def test_AT_13_5_request_body_has_no_canary_digits(mock_server: Any, tmp_path: Any) -> None:
    item = _masked_item(f"call {CANARY_PHONE} par karo mera account block ho gaya")
    client = run_llm.Client(mock_server.base_url, "k")
    run_llm.run("m", [item], client, cap_usd=10.0, out_dir=tmp_path,
                price_in=0.0, price_out=0.0)

    raw = mock_server.state.raw_bodies[0]
    assert CANARY_PHONE not in raw
    assert CANARY_PHONE[1:] not in raw
    assert "<PHONE_1>" in raw


def test_prompt_contains_only_the_masked_text() -> None:
    item = _masked_item(f"meri cnic {CANARY_CNIC} hai aur number {CANARY_PHONE}")
    messages = prompt.build_messages(item)
    joined = "\n".join(message["content"] for message in messages)
    assert "<CNIC_1>" in joined
    assert "<PHONE_1>" in joined
    assert CANARY_PHONE not in joined
    assert CANARY_CNIC not in joined
    assert CANARY_CNIC.replace("-", "") not in joined


def test_placeholders_appear_in_the_policy() -> None:
    assert "<CNIC_1>" in prompt.SYSTEM_PROMPT
    assert "OTH" in prompt.SYSTEM_PROMPT
