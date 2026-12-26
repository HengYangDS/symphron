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
from .extract import ClaudeCodeWords
from .extraction import Extraction, Message
from .questions import ClaudeCodeQuestions, QuestionLog, Shown


@dataclass
class Cursor:
    """Where a read stopped in one session record: the byte after the last whole line, that line's
    length and hash, so that a rewritten record is noticed, and what the walkers carry across.
    `stored` is such a place too: what lies before it was stored by a version that kept no marks,
    and is read once more for the marks alone."""

    offset: int = 0
    last_length: int = 0
    last_sha256: str = ""
    words: dict = field(default_factory=dict)
    questions: dict = field(default_factory=dict)
    stored: tuple[int, int, str] = (0, 0, "")
    replay: str = ""
    progress: int = 0

    def as_dict(self) -> dict:
        return {
            "offset": self.offset,
            "last_length": self.last_length,
            "last_sha256": self.last_sha256,
            "words": self.words,
            "questions": self.questions,
            "stored": self.stored,
            "replay": self.replay,
            "progress": self.progress,
        }

    @classmethod
    def from_dict(cls, kept: dict) -> Cursor:
        return cls(
            int(kept["offset"]),
            int(kept["last_length"]),
            str(kept["last_sha256"]),
            dict(kept.get("words") or {}),
            dict(kept.get("questions") or {}),
            tuple(kept.get("stored") or cls.stored),
            str(kept.get("replay") or ""),
            int(kept.get("progress") or 0),
        )


@dataclass
class SessionRead:
    """What one read found: the messages and questions of the lines it read, the byte it began at,
    the cursor after them, whether it reached the record's end, and how many bytes it left."""

    messages: list[Message]
    questions: list[Shown]
    unreadable_lines: int
    began: int
    cursor: Cursor
    reached_end: bool
    remaining: int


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
    path: Path, cursor: Cursor | None = None, *, deadline: float | None = None
) -> SessionRead:
    """Read a Claude Code session record from where `cursor` stopped, or from its start when the
    record was rewritten or replaced since, until its end or `deadline` (a `time.monotonic()`
    value), at least one line when one is there. A line without its line feed is still being
    written and is left. An assistant record whose control calls have no result yet is carried in
    the returned cursor, not logged. A shape the criteria do not know stops the read."""
    size = path.stat().st_size
    start = cursor if cursor is not None and still_there(path, cursor, size) else Cursor()
    # A walker whose state has no `seen` came from a version that kept no marks: its state is
    # rebuilt by replaying the lines before the cursor, and what was stored then is not returned.
    resuming = bool(start.replay)
    stored_end = start.stored[0]
    legacy = bool(stored_end)
    missing_words = bool(start.offset) and "seen" not in start.words
    missing_questions = bool(start.offset) and (
        "seen" not in start.questions or (legacy and not start.questions.get("seen"))
    )
    if not resuming and (missing_words or missing_questions) and not stored_end:
        stored_end = start.offset
        legacy = True
    if resuming:
        replay_words_on = start.replay in ("words", "both")
        replay_questions_on = start.replay in ("questions", "both")
        seek = start.progress
    else:
        replay_words_on = missing_words
        replay_questions_on = missing_questions
        seek = 0 if stored_end and (missing_words or missing_questions) else start.offset
    if not (replay_words_on or replay_questions_on):
        stored_end = 0  # nothing to replay: an old boundary has no more work
    boundary = (
        start.stored if start.stored[0] else (start.offset, start.last_length, start.last_sha256)
    )
    after = Cursor(start.offset, start.last_length, start.last_sha256)
    extraction, log = Extraction(), QuestionLog()
    words = ClaudeCodeWords(extraction, start.words)
    questions = ClaudeCodeQuestions(log, start.questions)
    replay_words = (
        ClaudeCodeWords(Extraction(), start.words if resuming else {}) if replay_words_on else None
    )
    replay_questions = (
        ClaudeCodeQuestions(QuestionLog(), start.questions if resuming else {})
        if replay_questions_on
        else None
    )

    def finish_replay() -> None:
        nonlocal words, questions
        if replay_words is not None:
            words = ClaudeCodeWords(extraction, replay_words.state())
        if replay_questions is not None:
            questions = ClaudeCodeQuestions(log, replay_questions.state())

    unreadable, reached_end, position, last_line = 0, True, seek, b""
    with open(path, "rb") as record:
        record.seek(seek)
        while True:
            line = record.readline()
            if not line.endswith(b"\n"):
                break  # the end, or a line still being written
            if deadline is not None and position > seek and time.monotonic() >= deadline:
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
                    if replay_words is not None:
                        replay_words.feed(found)
                    if replay_questions is not None:
                        replay_questions.feed(found)
            elif isinstance(found, dict) and line.strip():
                if not words.feed(found):
                    questions.feed(found)
            elif line.strip():
                unreadable += 1
            position += len(line)
            last_line = line
            if stored_end and position >= stored_end:
                finish_replay()
                stored_end = 0
                after.stored = (0, 0, "")
                after.replay = ""
                after.progress = 0
    if stored_end:
        after.replay = (
            "both"
            if replay_words is not None and replay_questions is not None
            else "words"
            if replay_words is not None
            else "questions"
        )
        after.progress = position
        after.words = replay_words.state() if replay_words is not None else start.words
        after.questions = (
            replay_questions.state() if replay_questions is not None else start.questions
        )
        after.stored = boundary
        after.offset, after.last_length, after.last_sha256 = (
            start.offset,
            start.last_length,
            start.last_sha256,
        )
    else:
        after.offset = position
        if last_line:
            after.last_length, after.last_sha256 = (
                len(last_line),
                hashlib.sha256(last_line).hexdigest(),
            )
        after.words = words.state()
        after.questions = questions.state()
    return SessionRead(
        extraction.messages,
        log.questions,
        unreadable,
        start.offset,
        after,
        reached_end,
        max(0, size - after.offset),
    )
