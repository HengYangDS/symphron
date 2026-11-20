"""The question log: each restatement and question an agent showed the person, with the entry and the
version of the reading it names. Read from the agent's own session record; never written by the agent."""

from __future__ import annotations

import hashlib
import re
import tomllib
from collections import Counter
from dataclasses import asdict, dataclass, field
from importlib import resources
from pathlib import Path

from symphron.extract import UnknownFormat, _criteria, _records, _stops_on_an_unexpected_shape


@dataclass(frozen=True)
class Shown:
    kind: str  # "restatement" or "question"
    agent: str
    session: str
    message_id: str
    timestamp: str
    position: int
    text: str
    sha256: str
    entry: str | None = None
    version: int | None = None
    control: str | None = None

    def entry_for_ledger(self) -> dict:
        return {name: value for name, value in asdict(self).items() if value is not None}


@dataclass(frozen=True)
class Place:
    message_id: str
    position: int


@dataclass
class QuestionLog:
    questions: list[Shown] = field(default_factory=list)
    unmarked_restatements: list[Place] = field(default_factory=list)
    counts: Counter = field(default_factory=Counter)
    unreadable_lines: int = 0


def conventions() -> dict:
    return tomllib.loads((resources.files("symphron") / "conventions.toml").read_text(encoding="utf-8"))


def question_key(entry: dict) -> tuple:
    return ("shown", entry["agent"], entry["session"], entry["message_id"], entry["timestamp"], entry["position"], entry["kind"])


@_stops_on_an_unexpected_shape
def read_claude_code_questions(path: Path) -> QuestionLog:
    criteria, rules = _criteria("claude_code"), conventions()
    shown, unshown = set(criteria["assistant"]["shown_blocks"]), set(criteria["assistant"]["unshown_blocks"])
    flags, models = criteria["assistant"]["unshown_flags"], set(criteria["assistant"]["unshown_models"])
    controls = {c["tool"]: c for c in criteria["control"]}
    marker = re.compile(rules["marker"])
    phrases = tuple(rules["restatement_phrases"])
    log = QuestionLog()
    read: set[tuple] = set()  # each assistant record once; a repeat is not in the records this was checked on

    def add(record: dict, kind: str, position: int, text: str, *, entry=None, version=None, control=None) -> None:
        session, message_id, timestamp = record.get("sessionId"), record.get("uuid"), record.get("timestamp")
        if not all(isinstance(value, str) and value for value in (session, message_id, timestamp)):
            raise UnknownFormat(f"assistant record {message_id!r} lacks an id, a session or a time, so what it showed cannot be cited")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        log.questions.append(Shown(kind, criteria["agent"], session, message_id, timestamp, position, text, digest, entry, version, control))
        log.counts[kind] += 1

    def marked(text: str) -> list[tuple[str, int]]:
        return [(found["entry"], int(found["version"])) for found in marker.finditer(text)]

    for record in _records(path, log):
        if record.get("type") != "assistant":
            continue
        message = record.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), list):
            raise UnknownFormat(f"assistant record {record.get('uuid')!r} holds no list of content blocks")
        blocks = message["content"]
        kinds = {block.get("type") for block in blocks}
        if kinds - shown - unshown:
            raise UnknownFormat(f"assistant record {record.get('uuid')!r} holds block type(s) {sorted(kinds - shown - unshown)}, which the criteria for {criteria['agent']} do not know")
        if any(record.get(flag) for flag in flags) or message.get("model") in models:
            log.counts["not shown"] += 1
            continue
        identity = (record.get("sessionId"), record.get("uuid"), record.get("timestamp"))
        if identity in read:
            raise UnknownFormat(f"assistant record {record.get('uuid')!r} appears twice, so what it showed would be logged twice")
        read.add(identity)
        position = 0
        for block in blocks:
            if block.get("type") == "text":
                text = block.get("text")
                if not isinstance(text, str):
                    raise UnknownFormat(f"assistant record {record.get('uuid')!r} holds a text block without text")
                found = marked(text)
                for entry, version in found:
                    add(record, "restatement", position, text, entry=entry, version=version)
                    position += 1
                if not found and any(phrase in text for phrase in phrases):
                    add(record, "restatement", position, text)
                    log.unmarked_restatements.append(Place(record["uuid"], position))
                    position += 1
            elif block.get("type") == "tool_use" and block.get("name") in controls:
                control, asks = controls[block["name"]], block.get("input") or {}
                if control["shape"] == "form":
                    questions = [q.get(control["question"]) for q in asks.get(control["questions"]) or []]
                else:
                    questions = [asks.get(control["question"])] if asks.get(control["question"]) else []
                for question in questions:
                    if not isinstance(question, str) or not question:
                        raise UnknownFormat(f"assistant record {record.get('uuid')!r} asks through {control['tool']} without question text")
                    found = marked(question)
                    entry, version = found[0] if found else (None, None)
                    if not found:
                        log.counts["unmarked questions"] += 1
                    add(record, "question", position, question, entry=entry, version=version, control=control["tool"])
                    position += 1
    return log


def store_questions(path: Path, log: QuestionLog) -> tuple[int, int]:
    from symphron.record import append

    return append(path, [shown.entry_for_ledger() for shown in log.questions], key=question_key)
