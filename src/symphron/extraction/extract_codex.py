"""Read a Codex session log by the clues its client declares."""

from __future__ import annotations

import hashlib
import time
from collections import deque
from pathlib import Path

from symphron import reading

from . import companion, primitives
from .extraction import Extraction, Message, Read, UnknownFormat

_UNDERSTOOD = {
    "session_meta",
    "event_msg",
    "response_item",
}  # the record types this reads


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
    if not stripped.startswith(opened):
        return None  # a mention inside other text is the person's own text
    if not stripped.endswith(closed):
        raise UnknownFormat("a message holds the question-control wrapper in another form")
    try:
        items = reading.loads(stripped[len(opened) : -len(closed)])
    except ValueError as error:
        raise UnknownFormat(f"a question-control reply holds no JSON array ({error})") from error
    if not isinstance(items, list):
        raise UnknownFormat("a question-control reply holds no JSON array")
    call_field, question_field, answer_field = (
        rule["call_field"],
        rule["question_field"],
        rule["answer_field"],
    )
    replies = []
    for item in items:
        if not isinstance(item, dict) or any(
            not isinstance(item.get(name), str)
            for name in (call_field, question_field, answer_field)
        ):
            raise UnknownFormat(
                "a question-control reply holds an item that is not "
                f"{{{call_field!r}: text, {question_field!r}: text, {answer_field!r}: text}}"
            )
        try:
            call = reading.loads(item[call_field])
        except ValueError as error:
            raise UnknownFormat(
                f"a question-control reply names a call that is no JSON array ({error})"
            ) from error
        position = rule["tool_position"]
        tool = call[position] if isinstance(call, list) and len(call) > position else None
        if not isinstance(tool, str) or not tool:
            raise UnknownFormat("a question-control reply names no tool")
        replies.append(
            {
                "control": tool,
                "question": item[question_field],
                "answer": item[answer_field],
            }
        )
    return replies


def _fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _completed_items(completed: dict) -> dict:
    """Completed items reduced to what a place keeps: their id, time and a fingerprint of their
    text, never the text. An item of an older place that holds its text keeps its fingerprint."""
    kept = {}
    for turn, items in completed.items():
        reduced = []
        for item in items:
            sha = item.get("sha256")
            if not isinstance(sha, str):
                text = item.get("text")
                sha = _fingerprint(text) if isinstance(text, str) else None
            if isinstance(sha, str):
                reduced.append(
                    {
                        "id": item.get("id"),
                        "timestamp": item.get("timestamp"),
                        "sha256": sha,
                    }
                )
        if reduced:
            kept[turn] = reduced
    return kept


class _CodexWalk:
    """What a log's reading carries from one line to the next: the thread it names, the turns and
    their triggers, the messages said and the completed items not matched yet, and the ids already
    seen. A read of the whole log and a read from a place both feed it one line at a time."""

    def __init__(self, result: Extraction, state: dict | None = None, history: dict | None = None):
        criteria, kept = primitives.criteria("codex"), state or {}
        self.result, self.criteria = result, criteria
        self.agent = criteria["agent"]
        self.paired = set(criteria["user_text_kinds"])
        self.unpaired = set(criteria["unpaired_user_kinds"])
        self.injected = set(criteria["injected_kinds"])
        self.checked = set(criteria["checked_versions"])
        self.version_field = criteria["client_version_field"]
        self.thread = kept.get("thread")
        self.source = kept.get("source")
        self.parent = kept.get("parent")
        self.parent_header_seen = bool(kept.get("parent_header_seen"))
        held = history if history is not None else kept
        self.triggers = dict(held.get("triggers") or {})
        self.message_ids = set(held.get("message_ids") or ())
        self.item_ids = set(held.get("item_ids") or ())
        # a place written before this rule holds message text; it is reduced to its fingerprint
        self.completed = _completed_items(dict(kept.get("completed") or {}))
        self.awaiting = {
            turn: deque(hashes) for turn, hashes in (kept.get("awaiting") or {}).items() if hashes
        }
        self.last_said = kept.get("last_said")
        self.seen = dict(kept.get("seen") or {})
        self.said: list[dict] = []
        self.unmatched: list[tuple[object, str]] = []

    def state(self) -> dict:
        """What a later read needs to continue this one."""
        return {
            "thread": self.thread,
            "source": self.source,
            "parent": self.parent,
            "parent_header_seen": self.parent_header_seen,
            "triggers": self.triggers,
            "message_ids": sorted(self.message_ids),
            "item_ids": sorted(self.item_ids),
            "completed": _completed_items(self.completed),
            "awaiting": {turn: list(hashes) for turn, hashes in self.awaiting.items() if hashes},
            "last_said": self.last_said,
            "seen": self.seen,
        }

    def feed(self, record: dict) -> None:
        """Take one record: hold what the later lines need, and collect what it states."""
        criteria, agent = self.criteria, self.agent
        held = record.get("payload")
        if record.get("type") in _UNDERSTOOD and not isinstance(held, dict):
            raise UnknownFormat(
                f"a record of type {record.get('type')!r} holds a payload that is not an object"
            )
        payload = held if isinstance(held, dict) else {}
        copied = isinstance(record.get("metadata"), dict) and bool(
            record["metadata"].get(criteria["copied_record_flag"])
        )
        if record.get("type") == "session_meta":
            version = payload.get(self.version_field)
            if version is not None and version not in self.checked:
                self.result.counts["unchecked_version"] += 1
            if self.thread is None:
                self.thread, self.parent = (
                    payload.get("id"),
                    payload.get(criteria["fork_parent_field"]),
                )
                if not isinstance(self.thread, str) or not self.thread:
                    raise UnknownFormat("session header without a thread id")
                if self.parent is not None and not (isinstance(self.parent, str) and self.parent):
                    raise UnknownFormat("session header with a fork parent that is not a thread id")
                self.source = _codex_thread_source(payload.get("source"), criteria)
            elif self.parent and not self.parent_header_seen and payload.get("id") == self.parent:
                self.parent_header_seen = True
            else:
                raise UnknownFormat(
                    "second session header that is not the thread this one was forked from"
                )
            return
        if copied and not self.parent:
            raise UnknownFormat("record marked as copied in a log whose header names no parent")
        if copied and (self.said or self.last_said):
            said_id = self.said[-1]["id"] if self.said else self.last_said
            raise UnknownFormat(
                f"user message {said_id} sits before a record copied from the forked "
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
            return
        if self.thread is None:
            raise UnknownFormat("record before the session header")

        if started:
            turn, trigger = (
                payload.get("turn_id"),
                (payload.get("turn_attribution") or {}).get("turn_trigger"),
            )
            if not (isinstance(turn, str) and turn):
                raise UnknownFormat(f"a task_started record names turn {turn!r}, not a text")
            if self.triggers.setdefault(turn, trigger) != trigger:
                raise UnknownFormat(f"turn {turn} starts twice with different triggers")
        elif message:
            passed = payload.get("internal_chat_message_metadata_passthrough") or {}
            kinds, found, turn = (
                passed.get("content_item_kinds"),
                payload.get("id"),
                passed.get("turn_id"),
            )
            if not (isinstance(found, str) and found) or found in self.message_ids:
                raise UnknownFormat(f"user message {found!r} has no id or repeats one")
            if found in self.item_ids:
                raise UnknownFormat(f"user message {found!r} has the id of a completed item")
            self.message_ids.add(found)
            parts = payload.get("content")
            problems = {
                "names no turn": not turn,
                "has a turn id that is not a text": not (isinstance(turn, str) and turn),
                "holds no list of content parts": not isinstance(parts, list),
            }
            for problem in (problem for problem, holds in problems.items() if holds):
                raise UnknownFormat(f"user message {found!r} {problem}")
            unknown_kinds = not (
                isinstance(kinds, list)
                and (
                    (kinds and set(kinds) <= self.injected)
                    or (len(kinds) == 1 and kinds[0] in self.paired | self.unpaired)
                )
            )
            if unknown_kinds:
                raise UnknownFormat(
                    f"user message {found!r} states content kinds {kinds!r}, "
                    f"which the criteria for {agent} do not know"
                )
            if copied:
                primitives.leave_out(self.result, "copied from the forked thread")
                return
            if payload.get("thread_id", self.thread) != self.thread:
                raise UnknownFormat(f"user message {found!r} names another thread")
            if set(kinds) <= self.injected:
                self.last_said = found
                primitives.leave_out(self.result, "injected content")
                return
            not_text = sum(
                1
                for part in parts
                if not isinstance(part, dict) or not isinstance(part.get("text"), str)
            )
            self.last_said = found
            self.said.append(
                {
                    "id": found,
                    "turn": turn,
                    "kind": kinds[0],
                    "text": primitives.joined_text(parts),
                    "timestamp": record.get("timestamp", ""),
                    "not_text": not_text,
                }
            )
        else:
            found, parts, turn = item.get("id"), item.get("content"), payload.get("turn_id")
            problems = {
                "sits in another envelope": record.get("type") != "event_msg",
                "is marked as copied": copied,
                "does not name this thread": payload.get("thread_id") != self.thread,
                "has no id or repeats one": not (isinstance(found, str) and found)
                or found in self.item_ids,
                "has the id of a user message": found in self.message_ids,
                "has a turn id that is not a text": not (isinstance(turn, str) and turn),
                "holds a content part that is not an object": not isinstance(parts, list)
                or not all(isinstance(part, dict) for part in parts),
            }
            for problem in (problem for problem, holds in problems.items() if holds):
                raise UnknownFormat(f"completed user message {found!r} {problem}")
            self.item_ids.add(found)
            text = primitives.joined_text(parts)
            sha = _fingerprint(text)
            waiting = self.awaiting.get(turn)
            if waiting and sha in waiting:
                waiting.remove(sha)
                if not waiting:
                    del self.awaiting[turn]
            else:
                self.completed.setdefault(turn, []).append(
                    {
                        "id": found,
                        "text": text,
                        "timestamp": record.get("timestamp", ""),
                        "sha256": sha,
                    }
                )
                if waiting:
                    self.unmatched.append((turn, found))

    def finish(self, *, whole: bool) -> list[Message]:
        """Return the messages of the lines this read took in, pairing each message of the user's
        text with its completed item. An item that arrives before its message waits in the state
        for a later read; a whole read stops on one that never matches, because the message it
        belonged to was already returned and is never rewritten."""
        agent, parent = self.agent, self.parent
        by_sha: dict[object, dict[str, list[int]]] = {}
        for message in self.said:
            turn, final = message["turn"], None
            first = not self.seen.get(turn)
            self.seen[turn] = self.seen.get(turn, 0) + 1
            if message["kind"] in self.paired:
                trigger, done = self.triggers.get(turn), self.completed.get(turn, [])
                clues = [
                    f"turn_trigger={trigger} (declared by the client)"
                    if trigger
                    else "no turn trigger stated",
                    f"thread source={self.source}",
                ]
                if not first:
                    clues.append("not the first message of its turn")
                sha = _fingerprint(message["text"])
                positions = by_sha.get(turn)
                if positions is None:
                    positions = {}
                    for number in range(len(done) - 1, -1, -1):
                        if done[number]:
                            positions.setdefault(done[number].get("sha256"), []).append(number)
                    by_sha[turn] = positions
                found_positions = positions.get(sha)
                if found_positions:
                    index = found_positions.pop()
                    final = {**done[index], "text": message["text"]}
                    done[index] = None
                else:
                    clues.append("no completed item for this message")
                    self.awaiting.setdefault(turn, deque()).append(sha)
            else:
                trigger = self.triggers.get(turn)
                clues = [
                    f"content kind={message['kind']}",
                    f"turn_trigger={trigger} (declared by the client)"
                    if trigger
                    else "no turn trigger stated",
                    f"thread source={self.source}",
                ]
                if not first:
                    clues.append("not the first message of its turn")
            if message["not_text"]:
                clues.append(f"{message['not_text']} content part(s) that are not text")
            if parent:
                clues.append("in the log of a forked thread, not marked as copied from its parent")
            kept = message
            replies = _question_replies(kept["text"], self.criteria)
            if replies is not None:
                answered = [reply for reply in replies if reply["answer"].strip()]
                if not answered:
                    primitives.leave_out(self.result, "no answer")
                for index, reply in enumerate(answered):
                    primitives.keep(
                        self.result,
                        agent,
                        self.thread,
                        kept["id"],
                        kept["timestamp"],
                        "control",
                        reply["answer"],
                        "; ".join([f"question control={reply['control']}", *clues]),
                        control=reply["control"],
                        question=reply["question"],
                        index=index,
                        completed_id=final["id"] if final else None,
                    )
                continue
            if not kept["text"].strip():
                primitives.leave_out(self.result, "no text")
                continue
            primitives.keep(
                self.result,
                agent,
                self.thread,
                kept["id"],
                kept["timestamp"],
                "pending",
                kept["text"],
                "; ".join(clues),
                unique=kept["id"],
                completed_id=final["id"] if final else None,
            )
        self.said = []
        self.completed = {
            turn: kept
            for turn, items in self.completed.items()
            if (kept := [item for item in items if item])
        }
        self.awaiting = {turn: waits for turn, waits in self.awaiting.items() if waits}
        if whole:
            for turn, done in self.completed.items():
                raise UnknownFormat(
                    f"turn {turn}: completed user message {done[0]['id']} matches no "
                    "message handed to the model as the user's text"
                )
        for turn, found in self.unmatched:
            left = self.completed.get(turn, [])
            if any(item["id"] == found for item in left):
                raise UnknownFormat(
                    f"turn {turn}: completed user message {found} matches no message "
                    "handed to the model as the user's text"
                )
        self.unmatched = []
        return self.result.messages


@primitives.stops_on_an_unexpected_shape
def extract_codex(path: Path) -> Extraction:
    """No record of a Codex log shows who sent a message, so every message is returned as origin
    pending, in the order the client handed them to the model, with what the log states as clues.
    A message of the user's text is read from two records that must agree: the one handed to the
    model and the item reported when it completed; a message with no completed item says so.
    A record the criteria cannot place stops the run."""
    result = Extraction()
    walk = _CodexWalk(result)
    for record in primitives.records(path, result):
        walk.feed(record)
    walk.finish(whole=True)
    return result


@primitives.stops_on_an_unexpected_shape
def read_codex(
    path: Path,
    place: dict | None = None,
    *,
    deadline: float | None = None,
    history_path: Path | None = None,
) -> Read:
    """Read a Codex log from where `place` stopped, or from its start when the log was rewritten or
    replaced since, until its end or `deadline` (a `time.monotonic()` value), at least one line
    when one is there. A line without its line feed is still being written and is left. What the
    reading carries across lines is kept in the returned place. A shape the criteria do not know
    stops the read."""
    size = path.stat().st_size
    offset = int(place["offset"]) if place is not None else 0
    last_length = int(place["last_length"]) if place is not None else 0
    last_sha256 = str(place["last_sha256"]) if place is not None else ""
    if place is not None and not primitives.still_there(
        path, offset, last_length, last_sha256, size
    ):
        # the log was rewritten or replaced: it is read from its start, and what is stored twice is
        # kept once by the words store
        offset, last_length, last_sha256, place = 0, 0, "", None
    sets, known = (
        companion.codex_merged(history_path, place) if history_path is not None else (None, None)
    )
    if place is not None and offset == size:
        kept = dict(place)
        if "completed" in kept:
            kept["completed"] = _completed_items(kept["completed"] or {})
        added: list[list[str]] = []
        if sets is not None:
            for key in companion.HISTORY_KEYS:
                kept.pop(key, None)
            kept["history"] = True
            added = companion.codex_added(sets, known)
        return Read([], 0, kept, True, 0, added)
    result, began, reached_end = Extraction(), offset, True
    walk = _CodexWalk(result, place, sets)
    with open(path, "rb") as log:
        log.seek(began)
        while True:
            line = log.readline()
            if not line.endswith(b"\n"):
                break  # the end, or a line still being written
            if deadline is not None and offset > began and time.monotonic() >= deadline:
                log.seek(offset)
                reached_end = False
                break
            if line.strip():
                try:
                    found = reading.loads(line.decode("utf-8"))
                except ValueError, RecursionError:
                    found = None
                if isinstance(found, dict):
                    walk.feed(found)
                else:
                    result.unreadable_lines += 1
            offset += len(line)
            last_length, last_sha256 = len(line), hashlib.sha256(line).hexdigest()
    messages = walk.finish(whole=False)
    kept = {
        "offset": offset,
        "last_length": last_length,
        "last_sha256": last_sha256,
    } | walk.state()
    added = []
    if sets is not None:
        for key in companion.HISTORY_KEYS:
            kept.pop(key, None)
        kept["history"] = True
        added = companion.codex_added(
            {"message_ids": walk.message_ids, "item_ids": walk.item_ids, "triggers": walk.triggers},
            known,
        )
    return Read(messages, result.unreadable_lines, kept, reached_end, max(0, size - offset), added)
