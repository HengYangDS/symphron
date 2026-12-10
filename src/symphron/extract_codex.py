"""Read a Codex session log by the clues its client declares."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from symphron import reading
from symphron.extraction import (
    Extraction,
    UnknownFormat,
    _criteria,
    _joined_text,
    _keep,
    _leave_out,
    _records,
    _stops_on_an_unexpected_shape,
)


def _codex_thread_source(source, criteria: dict) -> str:
    if isinstance(source, str) and source in criteria["thread_sources"]:
        return source
    if (
        isinstance(source, dict)
        and len(source) == 1
        and next(iter(source)) in criteria["tagged_thread_sources"]
    ):
        return next(iter(source))
    shown = sorted(source) if isinstance(source, dict) else source
    raise UnknownFormat(f"thread source {shown!r} is not in the criteria for {criteria['agent']}")


def _question_replies(text: str, criteria: dict) -> list[dict] | None:
    """The questions answered through the client's question control, in the order the client wrote
    them, or None when the text is not such a reply. The wrapper in any other form stops the run."""
    rule = criteria["question_reply"]
    opened, closed = rule["open"], rule["close"]
    stripped = text.strip()
    if opened not in stripped:
        return None
    if not (stripped.startswith(opened) and stripped.endswith(closed)):
        raise UnknownFormat("a message holds the question-control wrapper in another form")
    try:
        items = reading.loads(stripped[len(opened) : -len(closed)])
    except ValueError as error:
        raise UnknownFormat(f"a question-control reply holds no JSON array ({error})") from error
    if not isinstance(items, list):
        raise UnknownFormat("a question-control reply holds no JSON array")
    replies = []
    for item in items:
        if not isinstance(item, dict) or any(
            not isinstance(item.get(name), str) for name in rule["item_fields"]
        ):
            raise UnknownFormat(
                f"a question-control reply holds an item that is not {rule['item_fields']}"
            )
        try:
            call = reading.loads(item["questionItemId"])
        except ValueError as error:
            raise UnknownFormat(
                f"a question-control reply names a call that is no JSON array ({error})"
            ) from error
        position = rule["tool_position"]
        tool = call[position] if isinstance(call, list) and len(call) > position else None
        if not isinstance(tool, str) or not tool:
            raise UnknownFormat("a question-control reply names no tool")
        replies.append({"control": tool, "question": item["question"], "answer": item["answer"]})
    return replies


@_stops_on_an_unexpected_shape
def extract_codex(path: Path) -> Extraction:
    """No record of a Codex log shows who sent a message, so every message is returned as origin
    pending, in the order the client handed them to the model, with what the log states as clues.
    A message of the user's text is read from two records that must agree: the one handed to the
    model and the item reported when it completed; a message with no completed item says so.
    A record the criteria cannot place stops the run."""
    criteria = _criteria("codex")
    agent, flag = criteria["agent"], criteria["copied_record_flag"]
    paired, unpaired, injected = (
        set(criteria[name]) for name in ("user_text_kinds", "unpaired_user_kinds", "injected_kinds")
    )
    result = Extraction()
    thread = source = parent = None
    parent_header_seen = False
    triggers: dict[str, str | None] = {}  # turn id -> the trigger its client declared
    said: list[dict] = []  # user messages, in the order they were handed to the model
    completed: dict[str, list[dict]] = {}  # turn id -> user messages reported as completed items
    message_ids: set[str] = set()
    item_ids: set[str] = set()

    understood = {"session_meta", "event_msg", "response_item"}  # the record types this reads
    for record in _records(path, result):
        held = record.get("payload")
        if record.get("type") in understood and not isinstance(held, dict):
            raise UnknownFormat(
                f"a record of type {record.get('type')!r} holds a payload that is not an object"
            )
        payload = held if isinstance(held, dict) else {}
        copied = isinstance(record.get("metadata"), dict) and bool(record["metadata"].get(flag))
        if record.get("type") == "session_meta":
            if thread is None:
                thread, parent = payload.get("id"), payload.get(criteria["fork_parent_field"])
                if not isinstance(thread, str) or not thread:
                    raise UnknownFormat("session header without a thread id")
                source = _codex_thread_source(payload.get("source"), criteria)
            elif parent and not parent_header_seen and payload.get("id") == parent:
                parent_header_seen = True
            else:
                raise UnknownFormat(
                    "second session header that is not the thread this one was forked from"
                )
            continue
        if copied and not parent:
            raise UnknownFormat("record marked as copied in a log whose header names no parent")
        if copied and said:
            raise UnknownFormat(
                f"user message {said[-1]['id']} sits before a record copied from the forked "
                "thread, so whose it is cannot be told"
            )
        started = payload.get("type") == "task_started"
        message = (
            record.get("type") == "response_item"
            and payload.get("type") == "message"
            and payload.get("role") == "user"
        )
        item = {}
        if payload.get("type") == "item_completed":
            item = payload.get("item")
            if not isinstance(item, dict):
                raise UnknownFormat(
                    f"an item_completed record holds an item that is not an object: {item!r}"
                )
        if payload.get("role") == "user" and not message:
            raise UnknownFormat(
                f"a user-role payload of type {payload.get('type')!r} sits in a record of type "
                f"{record.get('type')!r}, which the criteria for {agent} do not know"
            )
        if not (started or message or item.get("type") == "UserMessage"):
            continue
        if thread is None:
            raise UnknownFormat("record before the session header")

        if started:
            turn, trigger = (
                payload.get("turn_id"),
                (payload.get("turn_attribution") or {}).get("turn_trigger"),
            )
            if triggers.setdefault(turn, trigger) != trigger:
                raise UnknownFormat(f"turn {turn} starts twice with different triggers")
        elif message:
            passed = payload.get("internal_chat_message_metadata_passthrough") or {}
            kinds, found, turn = (
                passed.get("content_item_kinds"),
                payload.get("id"),
                passed.get("turn_id"),
            )
            if not found or found in message_ids:
                raise UnknownFormat(f"user message {found!r} has no id or repeats one")
            message_ids.add(found)
            if copied:
                _leave_out(result, "copied from the forked thread")
                continue
            if payload.get("thread_id", thread) != thread:
                raise UnknownFormat(f"user message {found!r} names another thread")
            if isinstance(kinds, list) and kinds and set(kinds) <= injected:
                _leave_out(result, "injected content")
                continue
            if not (isinstance(kinds, list) and len(kinds) == 1 and kinds[0] in paired | unpaired):
                raise UnknownFormat(
                    f"user message {found!r} states content kinds {kinds!r}, "
                    f"which the criteria for {agent} do not know"
                )
            parts = payload.get("content")
            problems = {
                "names no turn": not turn,
                "holds no list of content parts": not isinstance(parts, list),
            }
            for problem in (problem for problem, holds in problems.items() if holds):
                raise UnknownFormat(f"user message {found!r} {problem}")
            not_text = sum(
                1
                for part in parts
                if not isinstance(part, dict) or not isinstance(part.get("text"), str)
            )
            said.append(
                {
                    "id": found,
                    "turn": turn,
                    "kind": kinds[0],
                    "text": _joined_text(parts),
                    "timestamp": record.get("timestamp", ""),
                    "not_text": not_text,
                }
            )
        else:
            found, parts = item.get("id"), item.get("content")
            problems = {
                "sits in another envelope": record.get("type") != "event_msg",
                "is marked as copied": copied,
                "does not name this thread": payload.get("thread_id") != thread,
                "has no id or repeats one": not found or found in item_ids,
                "holds a content part that is not an object": not isinstance(parts, list)
                or not all(isinstance(part, dict) for part in parts),
            }
            for problem in (problem for problem, holds in problems.items() if holds):
                raise UnknownFormat(f"completed user message {found!r} {problem}")
            item_ids.add(found)
            completed.setdefault(payload.get("turn_id"), []).append(
                {"id": found, "text": _joined_text(parts), "timestamp": record.get("timestamp", "")}
            )

    seen, matched = (
        Counter(),
        Counter(),
    )  # per turn: messages of the user's text so far, completed items matched so far
    for message in said:
        turn, final = message["turn"], None
        if message["kind"] in paired:
            trigger, done = triggers.get(turn), completed.get(turn, [])
            clues = [
                f"turn_trigger={trigger} (declared by the client)"
                if trigger
                else "no turn trigger stated",
                f"thread source={source}",
            ]
            if seen[turn]:
                clues.append("not the first message of its turn")
            seen[turn] += 1
            if matched[turn] < len(done) and done[matched[turn]]["text"] == message["text"]:
                final = done[matched[turn]]
                matched[turn] += 1
            else:
                clues.append("no completed item for this message")
        else:
            clues = [f"content kind={message['kind']}", f"thread source={source}"]
        if message["not_text"]:
            clues.append(f"{message['not_text']} content part(s) that are not text")
        if parent:
            clues.append("in the log of a forked thread, not marked as copied from its parent")
        kept = final or message
        replies = _question_replies(kept["text"], criteria)
        if replies is not None:
            answered = [reply for reply in replies if reply["answer"].strip()]
            if not answered:
                _leave_out(result, "no answer")
            for reply in answered:
                _keep(
                    result,
                    agent,
                    thread,
                    kept["id"],
                    kept["timestamp"],
                    "control",
                    reply["answer"],
                    "; ".join([f"question control={reply['control']}", *clues]),
                    control=reply["control"],
                    question=reply["question"],
                )
            continue
        if not kept["text"].strip():
            _leave_out(result, "no text")
            continue
        _keep(
            result,
            agent,
            thread,
            kept["id"],
            kept["timestamp"],
            "pending",
            kept["text"],
            "; ".join(clues),
            unique=kept["id"],
        )
    for turn, done in completed.items():
        if matched[turn] < len(done):
            raise UnknownFormat(
                f"turn {turn}: completed user message {done[matched[turn]]['id']} matches no "
                "message handed to the model as the user's text"
            )
    return result
