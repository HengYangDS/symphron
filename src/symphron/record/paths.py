"""Recording a path as the disk spells it and a moment in the host's local time."""

from __future__ import annotations

import fcntl
import os
from datetime import datetime
from pathlib import Path


def real(value: str) -> Path:
    """An absolute path with its symbolic links resolved and its letter case as the disk spells
    it, so that two spellings of one place compare and contain alike."""
    resolved = Path(os.path.realpath(Path(value).expanduser()))
    try:
        handle = os.open(resolved, os.O_RDONLY)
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
