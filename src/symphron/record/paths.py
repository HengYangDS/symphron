"""Recording a path as the disk spells it and a moment in the host's local time."""

from __future__ import annotations

import fcntl
import os
import re
from datetime import datetime
from pathlib import Path


def real(value: str) -> Path:
    """An absolute path with its symbolic links resolved and its letter case as the disk spells
    it, so that two spellings of one place compare and contain alike."""
    resolved = Path(os.path.realpath(Path(value).expanduser()))
    try:
        handle = os.open(resolved, os.O_RDONLY | os.O_NONBLOCK)
    except OSError:
        return resolved
    try:
        if hasattr(fcntl, "F_GETPATH"):
            spelled = fcntl.fcntl(handle, fcntl.F_GETPATH, bytes(1024)).rstrip(b"\0")
            if spelled:
                return Path(os.fsdecode(spelled))
    except OSError:
        pass
    finally:
        os.close(handle)
    return resolved


def local_stamp(stamp: object) -> str:
    """The time of a message in the host's local time with its offset; no time stays as stored."""
    if not isinstance(stamp, str):
        return ""
    try:
        return datetime.fromisoformat(stamp).astimezone().isoformat(sep=" ")
    except ValueError, OverflowError, OSError:
        return stamp


def local_minute(stamp: object) -> str:
    return local_stamp(stamp)[:16]


OPENERS = {
    "`": "`",
    "(": ")",
    "（": "）",
    "「": "」",
    "『": "』",
    "“": "”",
    "‘": "’",
    '"': '"',
    "'": "'",
    "【": "】",
    "《": "》",
    "*": "*",
}


def _path_token(raw: str) -> str:
    """The path a split token holds: the text after the last wrapper or sentence mark before
    its first `/`, up to that wrapper's closer; the token itself when no such mark comes before
    the slash, so a path holding parentheses or brackets stays whole."""
    slash = raw.find("/")
    if slash < 0:
        return raw
    start, closer, index = 0, "", 0
    while index < slash:
        char = raw[index]
        if char in OPENERS:
            double = char == "*" and raw.startswith("**", index)
            start, closer = index + (2 if double else 1), "**" if double else OPENERS[char]
            index += 1 if double else 0
        elif char in "。！？!?":
            start, closer = index + 1, ""
        index += 1
    if not start:
        return raw
    end = -1
    if closer == "**":
        end = raw.find(closer, start)
    elif closer:
        opener = raw[start - 1]
        depth, index = 1, start
        while index < len(raw):
            if raw[index] == opener and opener != closer:
                depth += 1
            elif raw[index] == closer:
                depth -= 1
                if depth == 0:
                    end = index
                    break
            index += 1
    return raw[start : end if end >= 0 else len(raw)]


def _link_target(piece: str, start: int) -> str:
    r"""The target of a markdown link that opens at `](` just before `start`: the text inside
    `<...>` when it starts with one, up to the first `>` that is not escaped by a backslash;
    else the text up to the matching `)`, counting nested parentheses and taking a
    backslash-escaped `(`, `)` or `\` literally (unescaped in the result); else the rest of the
    piece, unescaped the same way."""
    if piece[start : start + 1] == "<":
        index = start + 1
        while index < len(piece):
            if piece[index] == "\\":
                index += 2
                continue
            if piece[index] == ">":
                return piece[start + 1 : index]
            index += 1
    depth, index, out = 1, start, []
    while index < len(piece):
        char = piece[index]
        if char == "\\" and piece[index + 1 : index + 2] in ("(", ")", "\\"):
            out.append(piece[index + 1])
            index += 2
            continue
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return "".join(out)
        out.append(char)
        index += 1
    return "".join(out)


def prompt_paths(prompt: str, cwd: str | Path | None) -> list[Path]:
    """The paths named in the prompt: tokens holding `/` and no `://`, with surrounding punctuation
    and a trailing line and column number dropped, a relative one resolved against the session's
    directory (skipped without one). One above the session's directory is not named: it holds every
    place beside it and tells none."""
    above = real(str(cwd)).parents if cwd is not None else ()
    opening = "\"'`“‘([{<「『（【《*—–"
    closing = "\"'`”’)]}>.,;:!?。，、；：！？）】》」』*—–…"
    paths: list[Path] = []
    seen: set[Path] = set()
    raws: list[str] = []
    for piece in re.split(r"[\s,;，；、]+", prompt):
        if "](" in piece:
            raws += [
                _link_target(piece, at + 2)
                for at in range(len(piece))
                if piece.startswith("](", at)
            ]
        elif piece:
            raws.append(piece)
    for raw in dict.fromkeys(raws):
        token = _path_token(raw).lstrip(opening)
        while token and token[-1] in closing:
            keep = token.endswith("..") and not token.endswith("...")
            if keep and (len(token) == 2 or token[-3] == "/"):
                break
            token = token[:-3] if token.endswith("...") else token[:-1]
        if "/" not in token or "://" in token:
            continue
        token = re.sub(r"(?::\d+){1,2}$", "", token)  # `file:line` and `file:line:column`
        if "\x00" in token:
            continue  # a byte a path cannot hold names no place
        path = Path(token)
        if not path.is_absolute():
            if cwd is None:
                continue
            path = Path(cwd) / path
        try:
            resolved = real(str(path))
        except ValueError, OSError:
            continue
        # the filesystem root covers every absolute path, so it is never a named path
        if resolved == resolved.parent or resolved in above or resolved in seen:
            continue
        seen.add(resolved)
        paths.append(resolved)
    return paths
