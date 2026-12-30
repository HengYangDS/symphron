"""Reading and classifying Claude Code record text: what a record's content says apart from
what the client added, whose words it is, and how a reply is cut into pieces."""

from __future__ import annotations

import re
from datetime import datetime

from .extraction import UnknownFormat


def typed_text(content, reminder: re.Pattern) -> tuple[str, bool, int]:
    """Of a record's content: the text apart from blocks the client added, whether a tool result is
    among its blocks, and how many blocks are neither."""
    blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
    kinds = [block.get("type") for block in blocks]
    text = "".join(
        block["text"]
        for block in blocks
        if block.get("type") == "text" and not reminder.fullmatch(block["text"])
    )
    return (
        text,
        "tool_result" in kinds,
        sum(1 for kind in kinds if kind not in ("text", "tool_result")),
    )


def origin_class(record: dict, criteria: dict) -> tuple[str | None, str, bool]:
    """A record's origin checked: its class (own, relayed, pending, other, or None when it states
    none), the evidence that says so, and whether promptSource contradicted the origin. An origin
    that is not an object, a kind the criteria do not know and a disagreeing promptSource stop
    the read."""
    origin = record.get("origin")
    if origin is not None and not isinstance(origin, dict):
        raise UnknownFormat(
            f"record {record.get('uuid')!r} states an origin that is not an object: {origin!r}"
        )
    if not isinstance(origin, dict):
        return None, "", False
    kind = origin.get("kind")
    if kind not in criteria["origin"]:
        raise UnknownFormat(f"origin.kind={kind!r} is not in the criteria for {criteria['agent']}")
    source, evidence = criteria["origin"][kind], f"origin.kind={kind}"
    stated = record.get("promptSource")
    if source == "own" and stated in criteria["prompt_source"]["contradicts_human"]:
        return "pending", f"origin.kind={kind} contradicts promptSource={stated}", True
    if (
        source == "own"
        and stated is not None
        and stated not in criteria["prompt_source"]["agrees_with_human"]
    ):
        raise UnknownFormat(
            f"promptSource={stated!r} beside origin.kind={kind} is not in the criteria for "
            f"{criteria['agent']}"
        )
    return source, evidence, False


def typed_user_turn(record: dict, criteria: dict, reminder: re.Pattern) -> str | None:
    """The typed text of a user-role record that starts a turn, or None when it is not one: the
    person's own or pending text, the client's reminders taken out, no tool result, not a
    generated record and not a mark the client writes."""
    if any(record.get(flag) for flag in criteria["user_unshown_flags"]) or record.get(
        "turnOrigin"
    ) in set(criteria["generated_turn_origins"]):
        return None
    queued = record.get("attachment") if record.get("type") == "attachment" else None
    if isinstance(queued, dict) and queued.get("type") == criteria["queued_attachment"]:
        record = {**record, "origin": queued.get("origin"), "isMeta": False}
        content = queued.get("prompt")
    else:
        if record.get("type") != "user" or record.get("isMeta") or record.get("isCompactSummary"):
            return None
        message = record.get("message")
        content = message.get("content") if isinstance(message, dict) else None
    if not (
        isinstance(content, str)
        or isinstance(content, list)
        and all(isinstance(block, dict) for block in content)
    ):
        return None
    text, tool_result, _ = typed_text(content, reminder)
    if tool_result or not text.strip():
        return None
    source, _, _ = origin_class(record, criteria)
    if source in ("relayed", "other"):
        return None
    if text.lstrip().startswith(tuple(criteria["other_prefixes"])):
        return None
    if text.strip() in criteria["other_texts"]:
        return None
    return text


def sent_before(stamp: object, offered: object) -> bool:
    """Whether a message was sent before the offer it follows was made. Times that cannot be
    compared show no order, and what is not shown to follow an offer does not answer it."""
    try:
        return datetime.fromisoformat(stamp) <= datetime.fromisoformat(offered)
    except TypeError, ValueError:
        return True


def segments(text: str, phrases: tuple[str, ...], marker_source: str) -> list[str]:
    """A reply text cut into the pieces that can each be a restatement or a question: lines; a
    line holding a restatement phrase is cut before its first phrase, whose text runs to the end
    of the line; the text before that phrase, and a line without one, is cut after each question
    mark and the marker that follows it."""
    starts = "|".join(re.escape(phrase) for phrase in phrases)
    phrase = re.compile(starts, re.IGNORECASE) if starts else None
    sentence = re.compile(rf"[^?？]*[?？]+(?:\s*(?:{marker_source}))?|[^?？]+")
    pieces = []
    for line in text.split("\n"):
        found = phrase.search(line) if phrase else None
        before = line[: found.start()] if found else line
        pieces.extend(m.group(0).strip() for m in sentence.finditer(before))
        if found:
            pieces.append(line[found.start() :].strip())
    return [piece for piece in pieces if piece]
