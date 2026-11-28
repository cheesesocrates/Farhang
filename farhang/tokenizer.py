"""The shared tokenizer for masked text (ADR-0002).

Keep ``a/c`` atomic for the English slang map and keep internal straight or
curly apostrophes in words. Punctuation, including repetitions, is split into
individual tokens. Emails use kind ``url``: the TokenKind contract has no
email kind, and both are deterministic OTH conventions.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from farhang.types import Token

TOKENIZER_VERSION = "1.0"

# Ordered alternatives make privacy placeholders and multi-character forms
# atomic. The final alternative preserves every non-whitespace character.
_RX = re.compile(
    r"""(?P<placeholder><[A-Z]+_[0-9]+>)
    |(?P<url>(?:https?://|www\.)[^\s<>]*[^\s<>.,!?;:])
    |(?P<email>[\w.+%-]+@[\w-]+(?:\.[\w-]+)+)
    |(?P<hashtag>\#[\w]+)
    |(?P<mention>@[\w]+)
    |(?P<emoji>(?:[0-9\#*]\ufe0f?\u20e3|[\U0001F1E6-\U0001F1FF]{2}|[\U0001F000-\U0001FAFF\u2600-\u27BF](?:[\ufe0e\ufe0f\U0001F3FB-\U0001F3FF])* )(?:\u200d[\U0001F000-\U0001FAFF\u2600-\u27BF][\ufe0e\ufe0f\U0001F3FB-\U0001F3FF]*)*)
    |(?P<amount>[0-9]+(?:(?:,[0-9]{3})+|(?:,[0-9]{2})+,[0-9]{3})?(?:\.[0-9]+)?[A-Za-z]+)
    |(?P<number>[0-9]+(?:(?:,[0-9]{3})+|(?:,[0-9]{2})+,[0-9]{3})?(?:\.[0-9]+)?)
    |(?P<arabic_script>[\u0600-\u0605\u0610-\u061a\u0620-\u065f\u066e-\u06d3\u06d5-\u06dc\u06df-\u06e8\u06ea-\u06fc\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufefc]+)
    |(?P<word>(?i:a/c)(?!\w)|(?:(?![\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufefc])[^\W\d_])+(?:['’](?:(?![\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufefc])[^\W\d_])+)*)
    |(?P<punct>[^\s])""",
    re.VERBOSE,
)


def tokenize(masked_text: str, offset_map: Sequence[int]) -> list[Token]:
    """Tokenize masked text and map half-open spans to original offsets."""
    result: list[Token] = []
    for match in _RX.finditer(masked_text):
        kind = match.lastgroup
        if kind == "email":
            kind = "url"
        result.append(Token(idx=len(result), text=match.group(),
                            start=offset_map[match.start()],
                            end=offset_map[match.end()], kind=kind))
    return result


def tokenize_plain(text: str) -> list[str]:
    """Return token strings using the same tokenizer and identity offsets."""
    return [token.text for token in tokenize(text, range(len(text) + 1))]
