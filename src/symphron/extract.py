"""Sort the messages of an agent's session record by evidence of origin."""

from __future__ import annotations

import functools
import hashlib
import json
import re
import sqlite3
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import resources
from pathlib import Path


class UnknownFormat(Exception):
    """A record states something the criteria do not know."""


@dataclass(frozen=True)
class Message:
    source: str  # "own", "relayed", "control" or "pending"
    text: str
    sha256: str
    agent: str
    session: str
    message_id: str
    timestamp: str
    evidence: str
    sender: str | None = None
    control: str | None = None
    question: str | None = None


@dataclass
class Extraction:
    messages: list[Message] = field(default_factory=list)
    counts: Counter = field(default_factory=Counter)
    left_out: Counter = field(default_factory=Counter)  # reason -> user-role records not returned
    unreadable_lines: int = 0
    returned: set = field(default_factory=set, repr=False)  # what identifies each returned message


def _stops_on_an_unexpected_shape(extract):
    """A record whose shape the code does not expect stops the run, like a value the criteria do not know."""

    @functools.wraps(extract)
    def run(path: Path) -> Extraction:
        try:
            return extract(path)
        except (AttributeError, IndexError, KeyError, RecursionError, TypeError, ValueError) as error:
            raise UnknownFormat(f"a record has a shape this extraction does not expect ({type(error).__name__}: {error})") from error

    return run


def _criteria(name: str) -> dict:
    source = resources.files("symphron") / "criteria" / f"{name}.toml"
    return tomllib.loads(source.read_text(encoding="utf-8"))


def _records(path: Path, result: Extraction):
    """The JSON records of a session file, one per line feed, in UTF-8. A line that is not UTF-8,
    not JSON, nested too deep to parse or not an object is counted, not guessed."""
    with open(path, "rb") as lines:
        for line in lines:
            if not line.strip():
                continue
            try:
                record = json.loads(line.decode("utf-8"))
            except (ValueError, RecursionError):
                record = None
            if isinstance(record, dict):
                yield record
            else:
                result.unreadable_lines += 1


def _keep(result: Extraction, agent: str, session: str, message_id: str, timestamp: str, source: str, text: str, evidence: str, *, unique=None, **more) -> None:
    """Return a message. `unique` is what identifies it where the record id alone does; otherwise the
    record id, its time and, for an answer of a form, its question do."""
    if not all(isinstance(value, str) and value for value in (session, message_id, timestamp)):
        raise UnknownFormat(f"{agent} message {message_id!r} lacks an id, a session or a time, so it cannot be cited")
    identity = unique or (session, message_id, timestamp, more.get("question"))
    if identity in result.returned:
        raise UnknownFormat(f"{agent} message {message_id!r} would be returned twice")
    result.returned.add(identity)
    result.counts[source] += 1
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    result.messages.append(Message(source, text, digest, agent, session, message_id, timestamp, evidence, **more))


def _leave_out(result: Extraction, reason: str) -> None:
    """Count a user-role record that is not returned, under its reason; `counts["other"]` is their total."""
    result.left_out[reason] += 1
    result.counts["other"] += 1


def _typed_text(content, reminder: re.Pattern) -> tuple[str, bool, int]:
    """Of a record's content: the text apart from blocks the client added, whether a tool result is
    among its blocks, and how many blocks are neither."""
    blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
    kinds = [block.get("type") for block in blocks]
    text = "".join(block["text"] for block in blocks if block.get("type") == "text" and not reminder.fullmatch(block["text"]))
    return text, "tool_result" in kinds, sum(1 for kind in kinds if kind not in ("text", "tool_result"))


@_stops_on_an_unexpected_shape
def extract_claude_code(path: Path) -> Extraction:
    criteria = _criteria("claude_code")
    tags = "|".join(re.escape(tag) for tag in criteria["reminder_tags"])
    reminder = re.compile(rf"\s*(?:<({tags})>.*?</\1>\s*)+", re.S)
    controls = {c["tool"]: c for c in criteria["control"]}
    generated = set(criteria["generated_turn_origins"])
    prefixes = tuple(criteria["other_prefixes"])
    carriers = criteria["user_role_records"]

    result = Extraction()
    asked: dict[str, str] = {}  # tool_use id -> form control that asked
    offered: tuple[str, str, set[str]] | None = None  # buttons shown just before the next reply

    def keep(record: dict, source: str, text: str, evidence: str, **more) -> None:
        _keep(result, criteria["agent"], record.get("sessionId", ""), record.get("uuid", ""), record.get("timestamp", ""), source, text, evidence, **more)

    for record in _records(path, result):
        message = record.get("message") if isinstance(record.get("message"), dict) else {}
        content = message.get("content")

        if record.get("type") == "assistant":
            for block in content if isinstance(content, list) else []:
                control = controls.get(block.get("name")) if block.get("type") == "tool_use" else None
                if control is None:
                    continue
                asks = block.get("input") or {}
                if control["shape"] == "form":
                    asked[block.get("id")] = control["tool"]
                    offered = None  # a newer question withdraws buttons offered before it
                else:
                    labels = {o.get(control["label"]) for o in asks.get(control["options"]) or []}
                    offered = (control["tool"], asks.get(control["question"], ""), labels)
            continue
        queued = record.get("attachment") if record.get("type") == "attachment" else None
        if isinstance(queued, dict) and queued.get("type") == criteria["queued_attachment"]:
            record = {**record, "origin": queued.get("origin"), "isMeta": False}
            content = queued.get("prompt")
        elif record.get("type") not in carriers["read"]:
            if message.get("role") == "user" and record.get("type") not in carriers["copies"]:
                raise UnknownFormat(f"a user-role message sits in a record of type {record.get('type')!r}, which the criteria for {criteria['agent']} do not know")
            continue

        if not (isinstance(content, str) or isinstance(content, list) and all(isinstance(block, dict) for block in content)):
            raise UnknownFormat(f"record {record.get('uuid')!r} holds content that is neither text nor a list of blocks")
        text, tool_result, others = _typed_text(content, reminder)
        if tool_result and text.strip():
            raise UnknownFormat(f"record {record.get('uuid')!r} holds typed text beside a tool result")
        answers = (record.get("toolUseResult") or {}).get("answers") if isinstance(record.get("toolUseResult"), dict) else None
        form = isinstance(answers, dict) and isinstance(content, list)
        if tool_result and not form:
            _leave_out(result, "tool result")  # part of the agent's own turn: an offer made in it stays open
            continue
        live, offered = offered, None  # an offer is answered only by the user-role record that directly follows it
        if form:
            tool = next((asked[b.get("tool_use_id")] for b in content if isinstance(b, dict) and b.get("tool_use_id") in asked), None)
            answers = {question: str(answer) for question, answer in answers.items() if str(answer).strip()}
            if tool is None or not answers:
                _leave_out(result, "form returned with no answer" if tool else "answers whose question is not in this record")
            for question, answer in answers.items() if tool else ():
                keep(record, "control", answer, "toolUseResult.answers", control=tool, question=question)
            continue
        if not text.strip():
            _leave_out(result, "no typed text")
            continue
        origin = record.get("origin")
        if isinstance(origin, dict):
            kind = origin.get("kind")
            if kind not in criteria["origin"]:
                raise UnknownFormat(f"origin.kind={kind!r} is not in the criteria for {criteria['agent']}")
            source, evidence = criteria["origin"][kind], f"origin.kind={kind}" + ("; sent while the agent worked" if queued else "")
            stated = record.get("promptSource")
            if source == "own" and stated in criteria["prompt_source"]["contradicts_human"]:
                source, evidence = "pending", f"origin.kind={kind} contradicts promptSource={stated}"
                result.counts["contradictions"] += 1
            elif source == "own" and stated is not None and stated not in criteria["prompt_source"]["agrees_with_human"]:
                raise UnknownFormat(f"promptSource={stated!r} beside origin.kind={kind} is not in the criteria for {criteria['agent']}")
        elif record.get("isMeta") or record.get("isCompactSummary") or record.get("turnOrigin") in generated:
            source, evidence = "other", "marked as generated"
        else:
            source, evidence = "pending", "no origin stated"

        if source == "other" or text.lstrip().startswith(prefixes):
            _leave_out(result, evidence if source == "other" else "starts with a prefix the client writes")
            continue
        if others:
            evidence += f"; {others} content block(s) that are not text"
        if source == "relayed":
            keep(record, source, text, evidence, sender=origin.get("from"))
        elif source == "own" and live and text in live[2]:
            keep(record, "control", text, evidence + "; equals an option offered just before", control=live[0], question=live[1])
        else:
            keep(record, source, text, evidence)
    return result


def _joined_text(parts) -> str:
    return "".join(part.get("text") or "" for part in parts or [] if isinstance(part, dict))


def _codex_thread_source(source, criteria: dict) -> str:
    if isinstance(source, str) and source in criteria["thread_sources"]:
        return source
    if isinstance(source, dict) and len(source) == 1 and next(iter(source)) in criteria["tagged_thread_sources"]:
        return next(iter(source))
    shown = sorted(source) if isinstance(source, dict) else source
    raise UnknownFormat(f"thread source {shown!r} is not in the criteria for {criteria['agent']}")


@_stops_on_an_unexpected_shape
def extract_codex(path: Path) -> Extraction:
    """No record of a Codex log shows who sent a message, so every message is returned as origin
    pending, in the order the client handed them to the model, with what the log states as clues.
    A message of the user's text is read from two records that must agree: the one handed to the
    model and the item reported when it completed; a message with no completed item says so.
    A record the criteria cannot place stops the run."""
    criteria = _criteria("codex")
    agent, flag = criteria["agent"], criteria["copied_record_flag"]
    paired, unpaired, injected = (set(criteria[name]) for name in ("user_text_kinds", "unpaired_user_kinds", "injected_kinds"))
    result = Extraction()
    thread = source = parent = None
    parent_header_seen = False
    triggers: dict[str, str | None] = {}  # turn id -> the trigger its client declared
    said: list[dict] = []  # user messages, in the order they were handed to the model
    completed: dict[str, list[dict]] = {}  # turn id -> user messages reported as completed items
    message_ids: set[str] = set()
    item_ids: set[str] = set()

    for record in _records(path, result):
        payload = record.get("payload") if isinstance(record.get("payload"), dict) else {}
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
                raise UnknownFormat("second session header that is not the thread this one was forked from")
            continue
        if copied and not parent:
            raise UnknownFormat("record marked as copied in a log whose header names no parent")
        if copied and said:
            raise UnknownFormat(f"user message {said[-1]['id']} sits before a record copied from the forked thread, so whose it is cannot be told")
        started = payload.get("type") == "task_started"
        message = record.get("type") == "response_item" and payload.get("type") == "message" and payload.get("role") == "user"
        item = payload.get("item") if payload.get("type") == "item_completed" and isinstance(payload.get("item"), dict) else {}
        if payload.get("role") == "user" and not message:
            raise UnknownFormat(f"a user-role payload sits in a record of type {record.get('type')!r}, which the criteria for {agent} do not know")
        if not (started or message or item.get("type") == "UserMessage"):
            continue
        if thread is None:
            raise UnknownFormat("record before the session header")

        if started:
            turn, trigger = payload.get("turn_id"), (payload.get("turn_attribution") or {}).get("turn_trigger")
            if triggers.setdefault(turn, trigger) != trigger:
                raise UnknownFormat(f"turn {turn} starts twice with different triggers")
        elif message:
            passed = payload.get("internal_chat_message_metadata_passthrough") or {}
            kinds, found, turn = passed.get("content_item_kinds"), payload.get("id"), passed.get("turn_id")
            if payload.get("thread_id", thread) != thread:
                raise UnknownFormat(f"user message {found!r} names another thread")
            if not found or found in message_ids:
                raise UnknownFormat(f"user message {found!r} has no id or repeats one")
            message_ids.add(found)
            if isinstance(kinds, list) and kinds and set(kinds) <= injected:
                _leave_out(result, "injected content")
                continue
            if not (isinstance(kinds, list) and len(kinds) == 1 and kinds[0] in paired | unpaired):
                raise UnknownFormat(f"user message {found!r} states content kinds {kinds!r}, which the criteria for {agent} do not know")
            parts = payload.get("content")
            problems = {"names no turn": not turn, "holds no list of content parts": not isinstance(parts, list)}
            for problem in (problem for problem, holds in problems.items() if holds):
                raise UnknownFormat(f"user message {found!r} {problem}")
            if copied:
                _leave_out(result, "copied from the forked thread")
                continue
            not_text = sum(1 for part in parts if not isinstance(part, dict) or not isinstance(part.get("text"), str))
            said.append({"id": found, "turn": turn, "kind": kinds[0], "text": _joined_text(parts), "timestamp": record.get("timestamp", ""), "not_text": not_text})
        else:
            found, parts = item.get("id"), item.get("content")
            problems = {
                "sits in another envelope": record.get("type") != "event_msg",
                "is marked as copied": copied,
                "does not name this thread": payload.get("thread_id") != thread,
                "has no id or repeats one": not found or found in item_ids,
                "holds a content part that is not an object": not isinstance(parts, list) or not all(isinstance(part, dict) for part in parts),
            }
            for problem in (problem for problem, holds in problems.items() if holds):
                raise UnknownFormat(f"completed user message {found!r} {problem}")
            item_ids.add(found)
            completed.setdefault(payload.get("turn_id"), []).append({"id": found, "text": _joined_text(parts), "timestamp": record.get("timestamp", "")})

    seen, matched = Counter(), Counter()  # per turn: messages of the user's text so far, completed items matched so far
    for message in said:
        turn, final = message["turn"], None
        if message["kind"] in paired:
            trigger, done = triggers.get(turn), completed.get(turn, [])
            clues = [f"turn_trigger={trigger} (declared by the client)" if trigger else "no turn trigger stated", f"thread source={source}"]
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
        if not kept["text"].strip():
            _leave_out(result, "no text")
            continue
        _keep(result, agent, thread, kept["id"], kept["timestamp"], "pending", kept["text"], "; ".join(clues), unique=kept["id"])
    for turn, done in completed.items():
        if matched[turn] < len(done):
            raise UnknownFormat(f"turn {turn}: completed user message {done[matched[turn]]['id']} matches no message handed to the model as the user's text")
    return result


def _columns(db: sqlite3.Connection, table: str, wanted: list[str], agent: str) -> None:
    present = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
    missing = [column for column in wanted if column not in present]
    if missing:
        raise UnknownFormat(f"table {table} has no column {', '.join(missing)}; not a store the criteria for {agent} know")


@_stops_on_an_unexpected_shape
def extract_hermes(path: Path) -> Extraction:
    """Every user message of a Hermes session store, read-only. The store states no author for a
    message, so each one is returned as origin pending with the source of its session as a clue.
    The store may hold several copies of one message (a rewritten transcript keeps the old rows);
    rows that share a session and a message uid are one message."""
    criteria = _criteria("hermes")
    agent, prefix = criteria["agent"], criteria["content_json_prefix"]
    generated, sources = set(criteria["generated_display_kinds"]), set(criteria["session_sources"])
    result = Extraction()

    db = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        _columns(db, "messages", criteria["message_columns"], agent)
        _columns(db, "sessions", criteria["session_columns"], agent)
        sessions: dict[str, sqlite3.Row] = {}
        for session in db.execute("SELECT id, source, model_config FROM sessions"):
            if sessions.setdefault(session["id"], session) is not session:
                raise UnknownFormat(f"two session rows share the id {session['id']!r}")
        for (role,) in db.execute("SELECT DISTINCT role FROM messages"):
            if role != criteria["user_role"] and role not in criteria["other_roles"]:
                raise UnknownFormat(f"message role {role!r} is not in the criteria for {agent}")
        rows = db.execute("SELECT * FROM messages WHERE role = ? ORDER BY id", (criteria["user_role"],)).fetchall()
    finally:
        db.close()

    said: dict[tuple[str, str], list[sqlite3.Row]] = {}  # (session, message uid) -> the stored copies of one message
    for row in rows:
        session, kind = sessions.get(row["session_id"]), row["display_kind"]
        if session is None:
            raise UnknownFormat(f"message row {row['id']} names session {row['session_id']!r}, which is not in the store")
        source = session["source"]
        if source not in sources:
            raise UnknownFormat(f"session source {source!r} is not in the criteria for {agent}")
        if kind is not None and kind not in generated:
            raise UnknownFormat(f"display kind {kind!r} is not in the criteria for {agent}")
        try:
            delegated = criteria["delegate_marker"] in json.loads(session["model_config"] or "{}")
        except (json.JSONDecodeError, TypeError):
            delegated = False
        reasons = {"delegate session": delegated, f"display kind {kind}": kind in generated, "compaction summary": row["_compressed_summary"], "observed only": row["observed"]}
        if any(reasons.values()):
            _leave_out(result, next(reason for reason, holds in reasons.items() if holds))
            continue
        if not isinstance(row["message_uid"], str) or not row["message_uid"]:
            raise UnknownFormat(f"message row {row['id']} has no message uid")
        said.setdefault((row["session_id"], row["message_uid"]), []).append(row)

    for (session, message_id), copies in said.items():
        if len({(copy["content"] or "").strip() for copy in copies}) > 1:
            raise UnknownFormat(f"rows that share the message uid {message_id!r} hold different texts")
        for _ in copies[1:]:
            _leave_out(result, "another stored copy of the same message")
        standing = [copy for copy in copies if copy["active"] or copy["compacted"]]
        row = (standing or copies)[-1]
        content, not_text = row["content"] or "", 0
        if content.startswith(prefix):
            try:
                parts = json.loads(content[len(prefix):])
            except (json.JSONDecodeError, RecursionError):
                parts = None
            if not isinstance(parts, list):
                raise UnknownFormat(f"message {message_id!r} holds structured content that is not a list of parts")
            texts = [part for part in parts if isinstance(part, dict) and part.get("type") == "text"]
            content, not_text = _joined_text(texts), len(parts) - len(texts)
        if not content.strip():
            _leave_out(result, "no text")
            continue
        evidence = f"session source={sessions[session]['source']}"
        if not_text:
            evidence += f"; {not_text} content part(s) that are not text"
        if not standing:
            evidence += "; taken back (rewind, edit or retry)"
        try:
            stamp = datetime.fromtimestamp(row["timestamp"], UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        except (OverflowError, OSError, TypeError, ValueError) as error:
            raise UnknownFormat(f"message {message_id!r} has a timestamp that is not a time") from error
        _keep(result, agent, session, message_id, stamp, "pending", content, evidence)
    return result
