"""The question log: each restatement and question an agent showed the person, with the entry
and version of the reading it names. Read from the agent's own session record; never written by
the agent."""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from collections import Counter
from dataclasses import asdict, dataclass, field
from importlib import resources
from pathlib import Path

from symphron.extract import (
    Extraction,
    UnknownFormat,
    _criteria,
    _records,
    _stops_on_an_unexpected_shape,
)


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
    call_id: str | None = None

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
    return tomllib.loads(
        (resources.files("symphron") / "conventions.toml").read_text(encoding="utf-8")
    )


def question_key(entry: dict) -> tuple:
    return (
        "shown",
        entry["agent"],
        entry["session"],
        entry["message_id"],
        entry["timestamp"],
        entry["position"],
        entry["kind"],
    )


def _refused_calls(path: Path, markers: list[str]) -> set[str]:
    """Ids of tool calls whose result is an error that marks a refusal before the tool ran."""
    refused, ignored = set(), Extraction()
    for record in _records(path, ignored):
        content = (
            (record.get("message") or {}).get("content")
            if isinstance(record.get("message"), dict)
            else None
        )
        for block in content if record.get("type") == "user" and isinstance(content, list) else []:
            if (
                isinstance(block, dict)
                and block.get("type") == "tool_result"
                and block.get("is_error")
            ):
                said = block.get("content")
                said = said if isinstance(said, str) else json.dumps(said, ensure_ascii=False)
                if any(marker in said for marker in markers):
                    refused.add(block.get("tool_use_id"))
    return refused


def _segments(text: str, phrases: tuple[str, ...], marker_source: str) -> list[str]:
    """A reply text cut into the pieces that can each be a restatement or a question: lines,
    then a cut before each restatement phrase, then a cut after each question mark and the
    marker that follows it."""
    starts = "|".join(re.escape(phrase) for phrase in phrases)
    sentence = re.compile(rf"[^?？]*[?？](?:\s*(?:{marker_source}))?|[^?？]+")
    pieces = []
    for line in text.split("\n"):
        for part in re.split(rf"(?=(?:{starts}))", line) if starts else [line]:
            pieces.extend(found.group(0).strip() for found in sentence.finditer(part))
    return [piece for piece in pieces if piece]


@_stops_on_an_unexpected_shape
def read_claude_code_questions(path: Path) -> QuestionLog:
    criteria, rules = _criteria("claude-code"), conventions()
    seen_rules = criteria["assistant"]
    shown, unshown = set(seen_rules["shown_blocks"]), set(seen_rules["unshown_blocks"])
    flags, models = seen_rules["unshown_flags"], set(seen_rules["unshown_models"])
    controls = {c["tool"]: c for c in criteria["control"]}
    marker = re.compile(rules["marker"])
    phrases = tuple(rules["restatement_phrases"])
    refused = _refused_calls(path, seen_rules["refused_before_shown"])
    log = QuestionLog()
    read: set[tuple] = (
        set()
    )  # each assistant record once; a repeat is not in the records this was checked on

    def named(text: str) -> tuple[str | None, int | None]:
        """The one entry and version a text names; two or more different ones are ambiguous and
        name none."""
        found = {(m["entry"], int(m["version"])) for m in marker.finditer(text)}
        if len(found) > 1:
            log.counts["ambiguous markers"] += 1
        return next(iter(found)) if len(found) == 1 else (None, None)

    def add(
        record: dict, kind: str, position: int, text: str, *, control=None, call_id=None
    ) -> None:
        session, message_id, timestamp = (
            record.get("sessionId"),
            record.get("uuid"),
            record.get("timestamp"),
        )
        if not all(isinstance(value, str) and value for value in (session, message_id, timestamp)):
            raise UnknownFormat(
                f"assistant record {message_id!r} lacks an id, a session or a time, "
                "so what it showed cannot be cited"
            )
        entry, version = named(text)
        if entry is None and kind == "question":
            log.counts["unmarked questions"] += 1
        if entry is None and kind == "restatement":
            log.unmarked_restatements.append(Place(message_id, position))
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        log.questions.append(
            Shown(
                kind,
                criteria["agent"],
                session,
                message_id,
                timestamp,
                position,
                text,
                digest,
                entry,
                version,
                control,
                call_id,
            )
        )
        log.counts[kind] += 1

    def control_questions(control: dict, asks) -> list[str]:
        if not isinstance(asks, dict):
            raise UnknownFormat(f"{control['tool']} was called without an input object")
        if control["shape"] == "form":
            listed = asks.get(control["questions"])
            if not isinstance(listed, list) or not all(isinstance(q, dict) for q in listed):
                raise UnknownFormat(
                    f"{control['tool']} was called with questions that are not a list of objects"
                )
            questions = [q.get(control["question"]) for q in listed]
        else:
            questions = (
                [] if asks.get(control["question"]) is None else [asks.get(control["question"])]
            )
        if not all(isinstance(q, str) and q.strip() for q in questions):
            raise UnknownFormat(f"{control['tool']} was called with a question that is not text")
        return questions

    for record in _records(path, log):
        if record.get("type") != "assistant":
            continue
        message = record.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), list):
            raise UnknownFormat(
                f"assistant record {record.get('uuid')!r} holds no list of content blocks"
            )
        blocks = message["content"]
        kinds = {block.get("type") for block in blocks}
        if kinds - shown - unshown:
            raise UnknownFormat(
                f"assistant record {record.get('uuid')!r} holds block type(s) "
                f"{sorted(kinds - shown - unshown)}, which the criteria for "
                f"{criteria['agent']} do not know"
            )
        if any(record.get(flag) for flag in flags) or message.get("model") in models:
            log.counts["not shown"] += 1
            continue
        identity = (record.get("sessionId"), record.get("uuid"), record.get("timestamp"))
        if identity in read:
            raise UnknownFormat(
                f"assistant record {record.get('uuid')!r} appears twice, "
                "so what it showed would be logged twice"
            )
        read.add(identity)
        position = 0
        for block in blocks:
            if block.get("type") == "text":
                text = block.get("text")
                if not isinstance(text, str):
                    raise UnknownFormat(
                        f"assistant record {record.get('uuid')!r} holds a text block without text"
                    )
                for piece in _segments(text, phrases, rules["marker"]):
                    bare = marker.sub("", piece).strip()
                    if any(phrase in piece for phrase in phrases) or (
                        marker.search(piece) and not bare.endswith(("?", "？"))
                    ):
                        add(record, "restatement", position, piece)
                    elif bare.endswith(("?", "？")):
                        add(record, "question", position, piece)
                    else:
                        continue
                    position += 1
            elif block.get("type") == "tool_use" and block.get("name") in controls:
                control = controls[block["name"]]
                questions = control_questions(control, block.get("input"))
                if questions and block.get("id") in refused:
                    log.counts["refused before shown"] += 1
                    continue
                for question in questions:
                    add(
                        record,
                        "question",
                        position,
                        question,
                        control=control["tool"],
                        call_id=block.get("id"),
                    )
                    position += 1
    return log


def store_questions(
    path: Path, log: QuestionLog, *, deadline: float | None = None
) -> tuple[int, int]:
    from symphron.record import append, redact_texts

    entries = [shown.entry_for_ledger() for shown in log.questions]
    if entries:
        scanned = redact_texts([entry["text"] for entry in entries], deadline)
        for entry, (text, places) in zip(entries, scanned, strict=False):
            if text != entry["text"]:
                entry["text"] = text
                entry["sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
                entry["redacted"] = places
    return append(path, entries, key=question_key)
