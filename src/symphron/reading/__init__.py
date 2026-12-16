"""The one bounded JSON read: text nested deeper than the declared limit is refused before the
parser runs, so the bound belongs to the product and not to the interpreter's stack."""

from __future__ import annotations

import json
import re
from typing import IO, Any

MAX_DEPTH = 512

# One whole JSON string (to its closing quote, or an optional trailing backslash and the end of
# the text), or one bracket; a string token is skipped whole, so the brackets inside it never
# count.
_TOKEN = re.compile(r'"(?:\\.|[^"\\])*(?:"|\\?\Z)|[\[\]{}]', re.DOTALL)


class NestedTooDeep(ValueError, RecursionError):
    """JSON text nested deeper than `MAX_DEPTH`.

    It derives from both `ValueError` and `RecursionError` because every caller already reads "not
    parseable" as one of those two and the interpreter's parser has always raised `RecursionError`
    for text it cannot descend, so no caller needs a new path to refuse it.
    """


def loads(text: str) -> Any:
    """The value `json.loads` returns for `text`, once its nesting is within `MAX_DEPTH`."""
    _refuse_past_the_limit(text)
    return json.loads(text)


def load(stream: IO[str]) -> Any:
    """The value `json.load` returns for the stream, once its nesting is within `MAX_DEPTH`."""
    return loads(stream.read())


def _refuse_past_the_limit(text: str) -> None:
    """Refuse at the first level past `MAX_DEPTH`; brackets inside a string, escaped or not, do not
    count."""
    depth = 0
    for token in _TOKEN.findall(text):
        if token[0] == '"':
            continue
        if token in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise NestedTooDeep(f"the JSON text is nested deeper than {MAX_DEPTH} levels")
        else:
            depth -= 1


__all__ = [
    "MAX_DEPTH",
    "NestedTooDeep",
    "load",
    "loads",
]
