"""A Claude Code session record read once, from where a previous read stopped.

The words reader and the question log are walkers fed one record at a time; this read feeds both
from the same lines, so an update's work grows with what is new rather than with the record. The
place it stopped and the walkers' state are a cursor the caller keeps beside the ledgers."""

from __future__ import annotations

import ctypes
import hashlib
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from .. import reading
from . import primitives
from .claude_code import ClaudeCodeRecord
from .extraction import Extraction, Message
from .questions import QuestionLog, Shown


@dataclass
class Cursor:
    """Where a read stopped in one session record: the byte after the last whole line, that line's
    length and hash, so that a rewritten record is noticed, and the walker's state. `stored` is
    such a place too: what lies before it was stored by a version that kept no marks, or in the
    older state shape, and is read once more for the marks alone."""

    offset: int = 0
    last_length: int = 0
    last_sha256: str = ""
    state: dict = field(default_factory=dict)
    stored: tuple[int, int, str] = (0, 0, "")
    replay: bool = False
    progress: int = 0

    def as_dict(self) -> dict:
        return {
            "offset": self.offset,
            "last_length": self.last_length,
            "last_sha256": self.last_sha256,
            "state": self.state,
            "stored": self.stored,
            "replay": self.replay,
            "progress": self.progress,
        }

    @classmethod
    def from_dict(cls, kept: dict) -> Cursor:
        state = ClaudeCodeRecord.kept_state(kept)
        replay = bool(kept.get("replay"))
        return cls(
            int(kept["offset"]),
            int(kept["last_length"]),
            str(kept["last_sha256"]),
            state or {},
            tuple(kept.get("stored") or cls.stored),
            replay,
            0 if replay and state is None else int(kept.get("progress") or 0),
        )

    def resume(self, path: Path, size: int) -> Resume:
        """The plan to read this record from where the cursor stopped, or from the record's
        start when it was rewritten. A state without marks, or a rebuild that stopped before
        its boundary, replays the lines before the boundary first without returning them."""
        start = self if still_there(path, self, size) else Cursor()
        resuming = start.replay
        boundary = start.stored[0]
        if not resuming and boundary:
            boundary = 0  # an old boundary has no more work
        if (
            not resuming
            and not boundary
            and start.offset
            and not ClaudeCodeRecord.has_marks(start.state)
        ):
            boundary = start.offset
        return Resume(
            start.offset,
            start.progress if resuming else (0 if boundary else start.offset),
            boundary,
            start.state,
            start.state if resuming else {},
            (start.offset, start.last_length, start.last_sha256),
            start.stored
            if start.stored[0]
            else (start.offset, start.last_length, start.last_sha256),
        )


@dataclass(frozen=True)
class Resume:
    """Where one read begins: the offset the cursor held, the byte to start reading at, the byte
    up to which lines rebuild the walker (0 when none does), each walker's starting state, the
    last line the cursor knew and the boundary kept while a rebuild is unfinished."""

    begins: int
    start: int
    boundary: int
    state: dict
    replay_state: dict
    kept: tuple[int, int, str]
    stored: tuple[int, int, str]

    def finished(self, position: int, last_line: bytes, state: dict) -> Cursor:
        """The cursor after a read that reached the end of its replay, if one ran."""
        _offset, last_length, last_sha256 = self.kept
        if last_line:
            last_length, last_sha256 = len(last_line), hashlib.sha256(last_line).hexdigest()
        return Cursor(position, last_length, last_sha256, state)

    def unfinished(self, position: int, state: dict) -> Cursor:
        """The cursor after a read that stopped inside the replay, at `position`."""
        offset, last_length, last_sha256 = self.kept
        return Cursor(offset, last_length, last_sha256, state, self.stored, True, position)


@dataclass
class SessionRead:
    """What one read found: the messages and questions of the lines it read, the byte it began at,
    the cursor after them, whether it reached the record's end, and how many bytes it left. When a
    companion file holds the judged records, `seen_added` are the marks to append to it."""

    messages: list[Message]
    questions: list[Shown]
    unreadable_lines: int
    began: int
    cursor: Cursor
    reached_end: bool
    remaining: int
    seen_added: dict[str, str] = field(default_factory=dict)


def read_seen(path: Path) -> dict[str, str]:
    """The record marks an append-only companion file holds, one `key mark` per line."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    found: dict[str, str] = {}
    for line in text.splitlines():
        key, _, mark = line.partition(" ")
        if key and len(mark) == 64 and all(char in "0123456789abcdef" for char in mark):
            found[key] = mark
    return found


def claude_code_conversation(environ=os.environ) -> str | None:
    """The conversation id the client states for this process, or None when it states none."""
    value = environ.get(primitives.criteria("claude-code")["conversation_variable"])
    return value if isinstance(value, str) and value else None


def claude_code_started_by_client(environ=os.environ) -> bool:
    """Whether the client process that runs this hook was itself started by a client process, which
    passed it the conversation id of its own. False when the client states no process id or its
    environment cannot be read: the conversation id then names the session, as before."""
    criteria = primitives.criteria("claude-code")
    pid = environ.get(criteria["client_process_variable"], "")
    if not (pid.isascii() and pid.isdigit()):
        return False
    names = _environment_names(int(pid))
    return names is not None and criteria["started_by_client_variable"] in names


# `CTL_KERN` and `KERN_PROCARGS2` from macOS's <sys/sysctl.h>.
_PROCESS_ARGUMENTS = (1, 49)


def _environment_names(pid: int) -> frozenset[str] | None:
    """The variable names in a process's own environment, or None when they cannot be read. Only
    macOS is read: its kernel gives a process's arguments and environment as one block."""
    if sys.platform != "darwin":
        return None
    try:
        sysctl = ctypes.CDLL(None, use_errno=True).sysctl
        name = (ctypes.c_int * 3)(*_PROCESS_ARGUMENTS, pid)
        size = ctypes.c_size_t(0)
        if sysctl(name, 3, None, ctypes.byref(size), None, ctypes.c_size_t(0)) != 0:
            return None
        block = ctypes.create_string_buffer(size.value)
        if sysctl(name, 3, block, ctypes.byref(size), None, ctypes.c_size_t(0)) != 0:
            return None
    except OSError, AttributeError:
        return None
    return _names_in(block.raw[: size.value])


def _names_in(block: bytes) -> frozenset[str] | None:
    """The variable names in a `KERN_PROCARGS2` block: the argument count as a native integer, the
    executable's path, padding, the arguments, then the environment, each ending in a NUL byte, the
    environment ending at an empty string. None when the block shows no environment, as the kernel
    gives for a process whose environment it does not show."""
    if len(block) < 4:
        return None
    count = int.from_bytes(block[:4], sys.byteorder)
    _path, _, rest = block[4:].partition(b"\0")
    words = rest.lstrip(b"\0").split(b"\0")
    names = set()
    for word in words[count:]:
        if not word:
            break
        variable, equals, _value = word.partition(b"=")
        if equals:
            names.add(variable.decode("utf-8", "replace"))
    return frozenset(names) or None


def claude_code_record_beside(transcript: Path, session: str) -> Path:
    """Where the client keeps a session's record, beside the record of another of its sessions."""
    return transcript.parent / primitives.criteria("claude-code")["session_record"].format(
        session=session
    )


def still_there(path: Path, cursor: Cursor, size: int) -> bool:
    """Whether the record still holds, where the cursor stopped, the line it read last."""
    place = (cursor.offset, cursor.last_length, cursor.last_sha256)
    return all(primitives.still_there(path, *known, size) for known in (place, cursor.stored))


@primitives.stops_on_an_unexpected_shape
def read_claude_code(
    path: Path,
    cursor: Cursor | None = None,
    *,
    deadline: float | None = None,
    seen_path: Path | None = None,
) -> SessionRead:
    """Read a Claude Code session record from where `cursor` stopped, or from its start when the
    record was rewritten or replaced since, until its end or `deadline` (a `time.monotonic()`
    value), at least one line when one is there. A line without its line feed is still being
    written and is left. An assistant record whose control calls have no result yet is carried in
    the returned cursor, not logged. A shape the criteria do not know stops the read."""
    size = path.stat().st_size
    plan = (cursor or Cursor()).resume(path, size)
    stored_end = plan.boundary
    extraction, log = Extraction(), QuestionLog()
    shared = read_seen(seen_path) if seen_path is not None else None
    walk = ClaudeCodeRecord.from_state(extraction, log, plan.state)
    if shared:
        walk.seen.update(shared)
    replay = (
        ClaudeCodeRecord.from_state(Extraction(), QuestionLog(), plan.replay_state)
        if stored_end
        else None
    )
    if replay is not None and shared:
        replay.seen.update(shared)

    def finish_replay() -> None:
        nonlocal walk, replay
        walk = ClaudeCodeRecord.from_state(extraction, log, replay.state())
        replay = None

    unreadable, reached_end, position, last_line = 0, True, plan.start, b""
    with open(path, "rb") as record:
        record.seek(plan.start)
        while True:
            line = record.readline()
            if not line.endswith(b"\n"):
                break  # the end, or a line still being written
            if deadline is not None and position > plan.start and time.monotonic() >= deadline:
                record.seek(position)
                reached_end = False
                break
            if line.strip():
                try:
                    found = reading.loads(line.decode("utf-8"))
                except ValueError, RecursionError:
                    found = None
            else:
                found = None
            if stored_end and position < stored_end:
                if isinstance(found, dict):
                    replay.feed(found)
                elif line.strip():
                    unreadable += 1
            elif isinstance(found, dict) and line.strip():
                walk.feed(found)
            elif line.strip():
                unreadable += 1
            position += len(line)
            last_line = line
            if stored_end and position >= stored_end:
                finish_replay()
                stored_end = 0
    added: dict[str, str] = {}
    if stored_end:
        after = plan.unfinished(position, replay.state())
        kept = replay
    else:
        after = plan.finished(position, last_line, walk.state())
        kept = walk
    if shared is not None:
        added = {key: mark for key, mark in kept.seen.items() if shared.get(key) != mark}
        after.state["seen"] = True
    return SessionRead(
        extraction.messages,
        log.questions,
        unreadable,
        plan.begins,
        after,
        reached_end,
        max(0, size - (after.progress if after.replay else after.offset)),
        added,
    )
