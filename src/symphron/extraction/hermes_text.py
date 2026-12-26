"""Reading the stored text of a Hermes message: its structured parts and its steer wrapper."""

from __future__ import annotations

import json

from symphron import reading

from . import primitives
from .extraction import UnknownFormat


def _text(content: str, prefix: str, message_id: str) -> tuple[str, int]:
    """The text a stored content field holds, and how many of its parts are not text."""
    if not content.startswith(prefix):
        return content, 0
    try:
        parts = reading.loads(content[len(prefix) :])
    except json.JSONDecodeError, RecursionError:
        parts = None
    if not isinstance(parts, list):
        msg = f"message {message_id!r} holds structured content that is not a list of parts"
        raise UnknownFormat(msg)
    texts = [
        part
        for part in parts
        if isinstance(part, dict)
        and part.get("type") == "text"
        and isinstance(part.get("text"), str)
    ]
    return primitives.joined_text(texts), len(parts) - len(texts)


def _steered(content: str, message_id: str, opening: str, closing: str) -> str:
    """The person's text inside the client's out-of-band wrapper; any other form stops the run."""
    head, tail = opening + "\n", "\n" + closing
    if not (content.startswith(head) and content.endswith(tail)):
        msg = (
            f"message {message_id!r} is marked as a mid-turn steer but does not hold the "
            "client's wrapper exactly"
        )
        raise UnknownFormat(msg)
    return content[len(head) : -len(tail)]


def _is_steer(copy: dict, criteria: dict) -> bool:
    """Whether a copy holds a mid-turn steer: its display kind says so, or it is an archived copy
    that kept the wrapper though its kind is gone."""
    if copy["steer"]:
        return True
    opening, closing = criteria["steer_open"] + "\n", "\n" + criteria["steer_close"]
    content = copy["content"]
    return content.startswith(opening) and content.endswith(closing)


def _copy_text(copy: dict, criteria: dict) -> str:
    """The text a copy shows the reader."""
    if copy["source"] == "control":
        return copy["text"]
    if _is_steer(copy, criteria):
        return _steered(
            copy["content"], copy["uid"], criteria["steer_open"], criteria["steer_close"]
        )
    return _text(copy["content"], criteria["content_json_prefix"], copy["uid"])[0]
