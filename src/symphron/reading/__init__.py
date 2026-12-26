"""The product's file foundation: the one bounded JSON read, where text nested deeper than the
declared limit is refused before the parser runs, so the bound belongs to the product and not to
the interpreter's stack; and the one whole-file write, which replaces a file the product keeps in
one step."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import tempfile
from pathlib import Path
from typing import IO, Any

MAX_DEPTH = 512
# The form, in UTC, of every time the product stores, independent of the host's zone.
STAMP = "%Y-%m-%dT%H:%M:%SZ"


def now_stamp() -> str:
    """The current time in the one stored UTC form."""
    return dt.datetime.now(dt.UTC).strftime(STAMP)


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
    if text.count("[") + text.count("{") <= MAX_DEPTH:
        return  # nesting cannot pass the limit without that many opening brackets
    depth = 0
    for match in _TOKEN.finditer(text):
        first = text[match.start()]
        if first == '"':
            continue
        if first in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise NestedTooDeep(f"the JSON text is nested deeper than {MAX_DEPTH} levels")
        else:
            depth -= 1


def stage_file(path: Path, data: bytes, mode: int | None = None) -> tuple[Path, Path]:
    """Write data to a scratch file beside path, ready for os.replace(scratch, target), and return
    (target, scratch). The caller moves scratch onto target or removes it. A symbolic link is kept
    and the file it points to is written; an existing file keeps its permission bits and a new one
    is private to its owner, unless `mode` is given."""
    target = path.resolve() if path.is_symlink() else path
    target.parent.mkdir(parents=True, exist_ok=True)
    if mode is None and target.exists():
        mode = target.stat().st_mode & 0o7777
    descriptor, scratch = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    scratch_path = Path(scratch)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(scratch_path, mode if mode is not None else 0o600)
    except BaseException:
        scratch_path.unlink(missing_ok=True)
        raise
    return target, scratch_path


def replace_file(path: Path, data: bytes, mode: int | None = None) -> None:
    """Replace a file's bytes in one step, so a reader sees the old bytes or the new. The bytes are
    on disk before they replace the old ones. A symbolic link is kept and the file it points to is
    written; an existing file keeps its permission bits and a new one is private to its owner,
    unless `mode` is given. On any failure the old file stays and the scratch beside it is
    removed."""
    target, scratch = stage_file(path, data, mode)
    try:
        os.replace(scratch, target)
    except BaseException:
        scratch.unlink(missing_ok=True)
        raise


__all__ = [
    "MAX_DEPTH",
    "NestedTooDeep",
    "STAMP",
    "load",
    "loads",
    "now_stamp",
    "replace_file",
    "stage_file",
]
