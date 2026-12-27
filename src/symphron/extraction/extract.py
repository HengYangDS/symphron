"""Sort the messages of an agent's session record by evidence of origin."""

from __future__ import annotations

from pathlib import Path

from . import primitives
from .claude_code import ClaudeCodeRecord
from .extract_codex import extract_codex
from .extract_hermes import extract_hermes
from .extraction import Extraction, Message, UnknownFormat
from .questions import QuestionLog

__all__ = [
    "Message",
    "UnknownFormat",
    "extract_claude_code",
    "extract_codex",
    "extract_hermes",
]


@primitives.stops_on_an_unexpected_shape
def extract_claude_code(path: Path) -> Extraction:
    result = Extraction()
    words = ClaudeCodeRecord(result, QuestionLog())
    for record in primitives.records(path, result):
        words.feed(record)
    return result
