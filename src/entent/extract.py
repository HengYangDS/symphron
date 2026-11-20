"""Sort the messages of an agent's session record by evidence of origin."""

from __future__ import annotations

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
    unreadable_lines: int = 0


def _criteria(name: str) -> dict:
    source = resources.files("entent") / "criteria" / f"{name}.toml"
    return tomllib.loads(source.read_text(encoding="utf-8"))


def _records(path: Path, result: Extraction):
    """The JSON records of a session file; a line that cannot be read is counted, not guessed."""
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            result.unreadable_lines += 1
            continue
        if isinstance(record, dict):
            yield record


def _keep(result: Extraction, agent: str, session: str, message_id: str, timestamp: str, source: str, text: str, evidence: str, **more) -> None:
    result.counts[source] += 1
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    result.messages.append(Message(source, text, digest, agent, session, message_id, timestamp, evidence, **more))


def _typed_text(content, reminder: re.Pattern) -> str | None:
    """The text of a record, without blocks the client added; None when it holds no text."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list) or any(b.get("type") == "tool_result" for b in content if isinstance(b, dict)):
        return None
    texts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
    return "".join(t for t in texts if not reminder.fullmatch(t)) or None


def extract_claude_code(path: Path) -> Extraction:
    criteria = _criteria("claude_code")
    tags = "|".join(re.escape(tag) for tag in criteria["reminder_tags"])
    reminder = re.compile(rf"\s*(?:<({tags})>.*?</\1>\s*)+", re.S)
    controls = {c["tool"]: c for c in criteria["control"]}
    generated = set(criteria["generated_turn_origins"])
    prefixes = tuple(criteria["other_prefixes"])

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
                else:
                    labels = {o.get(control["label"]) for o in asks.get(control["options"]) or []}
                    offered = (control["tool"], asks.get(control["question"], ""), labels)
            continue
        queued = record.get("attachment") if record.get("type") == "attachment" else None
        if isinstance(queued, dict) and queued.get("type") == criteria["queued_attachment"]:
            record = {**record, "origin": queued.get("origin"), "isMeta": False}
            content = queued.get("prompt")
        elif record.get("type") != "user":
            continue

        answers = (record.get("toolUseResult") or {}).get("answers") if isinstance(record.get("toolUseResult"), dict) else None
        if isinstance(answers, dict) and isinstance(content, list):
            tool = next((asked[b.get("tool_use_id")] for b in content if b.get("tool_use_id") in asked), None)
            for question, answer in answers.items() if tool else ():
                keep(record, "control", str(answer), "toolUseResult.answers", control=tool, question=question)
            continue

        text = _typed_text(content, reminder)
        if text is None:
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
            result.counts["other"] += 1
        elif source == "relayed":
            keep(record, source, text, evidence, sender=origin.get("from"))
        elif source == "own" and offered and text in offered[2]:
            keep(record, "control", text, evidence + "; equals an offered option", control=offered[0], question=offered[1])
            offered = None
        else:
            keep(record, source, text, evidence)
            offered = None if source == "own" else offered
    return result


def _joined_text(parts) -> str:
    return "".join(part.get("text") or "" for part in parts or [] if isinstance(part, dict))


def _codex_thread_source(source, criteria: dict) -> tuple[str, bool]:
    """The name of a thread's source, and whether the thread's messages are left out whole."""
    tagged = criteria["tagged_thread_source"]
    if isinstance(source, str) and source in criteria["thread_sources"]:
        return source, False
    names = sorted(source) if isinstance(source, dict) else source
    if isinstance(source, dict) and len(names) == 1 and names[0] in tagged["left_out"]:
        return names[0], True
    if isinstance(source, dict) and len(names) == 1 and names[0] in tagged["named"]:
        return names[0], False
    raise UnknownFormat(f"thread source {names!r} is not in the criteria for {criteria['agent']}")


def extract_codex(path: Path) -> Extraction:
    """No record of a Codex log shows who sent a message, so every message is returned as origin
    pending with what the log states as clues. A message is read from two records that must agree:
    the one the client handed to the model, marked as the user's text, and the item reported when it
    completed. A message with no completed item (its turn was cut short) is still returned."""
    criteria = _criteria("codex")
    user_text = [[kind] for kind in criteria["user_text_kinds"]]
    result = Extraction()
    thread, source_name, left_out = None, None, False
    triggers: dict[str, str] = {}  # turn id -> the trigger its client declared
    stated: dict[str, list[dict]] = {}  # turn id -> messages handed to the model as the user's text
    completed: dict[str, list[dict]] = {}  # turn id -> user messages reported as completed items

    for record in _records(path, result):
        payload = record.get("payload") if isinstance(record.get("payload"), dict) else {}
        if record.get("type") == "session_meta":
            if thread is None:
                thread = payload.get("id", "")
                source_name, left_out = _codex_thread_source(payload.get("source"), criteria)
            elif not left_out:  # a sub-agent's log repeats the header of the thread its history was copied from
                raise UnknownFormat(f"second session header in the log of a {source_name} thread")
        elif payload.get("type") == "task_started":
            turn, trigger = payload.get("turn_id"), (payload.get("turn_attribution") or {}).get("turn_trigger")
            if triggers.setdefault(turn, trigger) != trigger:
                raise UnknownFormat(f"turn {turn} starts twice with different triggers")
        elif record.get("type") == "response_item" and payload.get("type") == "message" and payload.get("role") == "user":
            passed = payload.get("internal_chat_message_metadata_passthrough") or {}
            if passed.get("content_item_kinds") not in user_text:
                continue
            if left_out or (record.get("metadata") or {}).get(criteria["copied_record_flag"]):
                result.counts["other"] += 1
                continue
            found = {"id": payload.get("id", ""), "text": _joined_text(payload.get("content")), "timestamp": record.get("timestamp", "")}
            stated.setdefault(passed.get("turn_id"), []).append(found)
        elif payload.get("type") == "item_completed" and (payload.get("item") or {}).get("type") == "UserMessage" and not left_out:
            item = payload["item"]
            found = {"id": item.get("id", ""), "text": _joined_text(item.get("content")), "timestamp": record.get("timestamp", "")}
            completed.setdefault(payload.get("turn_id"), []).append(found)

    if thread is None and (stated or completed):
        raise UnknownFormat("no session header before the messages of this log")
    for turn in dict.fromkeys([*stated, *completed]):
        given, done = stated.get(turn, []), completed.get(turn, [])
        if done and len(done) != len(given):
            ids = ", ".join(m["id"] for m in done)
            raise UnknownFormat(f"turn {turn}: {len(done)} completed user message(s) ({ids}) against {len(given)} marked as user text")
        for position, message in enumerate(given):
            final = done[position] if done else None
            if final and final["text"] != message["text"]:
                raise UnknownFormat(f"turn {turn}: completed user message {final['id']} differs from the text handed to the model")
            trigger = triggers.get(turn)
            clues = [f"turn_trigger={trigger}" if trigger else "no turn trigger stated", f"thread source={source_name}"]
            if position:
                clues.append("not the first message of its turn")
            if final is None:
                clues.append("no completed item for this message")
            kept = final or message
            _keep(result, criteria["agent"], thread, kept["id"], kept["timestamp"], "pending", kept["text"], "; ".join(clues))
    return result


def _columns(db: sqlite3.Connection, table: str, wanted: list[str], agent: str) -> None:
    present = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
    missing = [column for column in wanted if column not in present]
    if missing:
        raise UnknownFormat(f"table {table} has no column {', '.join(missing)}; not a store the criteria for {agent} know")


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
        rows = db.execute(
            "SELECT m.*, s.source AS session_source, s.model_config AS session_config FROM messages m "
            "JOIN sessions s ON s.id = m.session_id WHERE m.role = 'user' ORDER BY m.id"
        ).fetchall()
    finally:
        db.close()

    said: dict[tuple[str, str], list[sqlite3.Row]] = {}  # (session, message uid) -> the stored copies of one message
    for row in rows:
        source, kind = row["session_source"], row["display_kind"]
        if source not in sources:
            raise UnknownFormat(f"session source {source!r} is not in the criteria for {agent}")
        if kind is not None and kind not in generated:
            raise UnknownFormat(f"display kind {kind!r} is not in the criteria for {agent}")
        try:
            delegated = criteria["delegate_marker"] in json.loads(row["session_config"] or "{}")
        except (json.JSONDecodeError, TypeError):
            delegated = False
        if delegated or kind in generated or row["_compressed_summary"] or row["observed"]:
            result.counts["other"] += 1
            continue
        said.setdefault((row["session_id"], row["message_uid"] or str(row["id"])), []).append(row)

    for (session, message_id), copies in said.items():
        standing = [copy for copy in copies if copy["active"] or copy["compacted"]]
        row = (standing or copies)[-1]
        content = row["content"] or ""
        if content.startswith(prefix):
            parts = json.loads(content[len(prefix):])
            content = _joined_text([part for part in parts if isinstance(part, dict) and part.get("type") == "text"]) if isinstance(parts, list) else str(parts)
        evidence = f"session source={row['session_source']}"
        if not standing:
            evidence += "; taken back (rewind, edit or retry)"
        stamp = datetime.fromtimestamp(row["timestamp"], UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        _keep(result, agent, session, message_id, stamp, "pending", content, evidence)
    return result
