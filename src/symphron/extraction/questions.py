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

from .extract import (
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


class ClaudeCodeQuestions:
    """The question log of a Claude Code session record, fed one record at a time. An assistant
    record whose control calls have no result yet is held, and its pieces are numbered and logged
    once every call has a result; a call refused before it was shown adds nothing and takes no
    position, so the positions are the ones a whole read gives. The held records are the only
    state a record boundary carries; the check that no assistant record is read twice holds within
    one read."""

    def __init__(self, log: QuestionLog, state: dict | None = None):
        criteria, rules = _criteria("claude-code"), conventions()
        seen_rules = criteria["assistant"]
        self.criteria, self.log = criteria, log
        self.shown, self.unshown = (
            set(seen_rules["shown_blocks"]),
            set(seen_rules["unshown_blocks"]),
        )
        self.flags, self.models = seen_rules["unshown_flags"], set(seen_rules["unshown_models"])
        self.refused_markers = seen_rules["refused_before_shown"]
        self.controls = {c["tool"]: c for c in criteria["control"]}
        self.marker, self.marker_source = re.compile(rules["marker"]), rules["marker"]
        self.phrases = tuple(rules["restatement_phrases"])
        self.read: set[tuple] = set()
        self.held: list[dict] = list((state or {}).get("held") or [])

    def state(self) -> dict:
        """What the next record needs from the ones before it, as JSON values."""
        return {"held": self.held}

    def _named(self, text: str) -> tuple[str | None, int | None]:
        """The one entry and version a text names; two or more different ones are ambiguous and
        name none."""
        found = {(m["entry"], int(m["version"])) for m in self.marker.finditer(text)}
        if len(found) > 1:
            self.log.counts["ambiguous markers"] += 1
        return next(iter(found)) if len(found) == 1 else (None, None)

    def _log(self, held: dict) -> None:
        """Number and log a record's pieces, leaving out the questions of refused calls."""
        position = 0
        for call in dict.fromkeys(held["refused"]):
            if any(item.get("call_id") == call for item in held["items"]):
                self.log.counts["refused before shown"] += 1
        for item in held["items"]:
            if item.get("call_id") in held["refused"]:
                continue
            kind, text = item["kind"], item["text"]
            entry, version = self._named(text)
            if entry is None and kind == "question":
                self.log.counts["unmarked questions"] += 1
            if entry is None and kind == "restatement":
                self.log.unmarked_restatements.append(Place(held["uuid"], position))
            self.log.questions.append(
                Shown(
                    kind,
                    self.criteria["agent"],
                    held["session"],
                    held["uuid"],
                    held["timestamp"],
                    position,
                    text,
                    hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    entry,
                    version,
                    item.get("control"),
                    item.get("call_id"),
                )
            )
            self.log.counts[kind] += 1
            position += 1

    def _result(self, call: str, refused: bool) -> None:
        """A call's result: the record holding the call waits for one call fewer."""
        waiting = []
        for held in self.held:
            if call in held["awaits"]:
                held["awaits"].remove(call)
                if refused:
                    held["refused"].append(call)
            if held["awaits"]:
                waiting.append(held)
            else:
                self._log(held)
        self.held = waiting

    def finish(self) -> None:
        """At the end of a whole read, a call without a result was shown: log what it holds."""
        for held in self.held:
            self._log(held)
        self.held = []

    def _results(self, record: dict) -> None:
        content = (
            (record.get("message") or {}).get("content")
            if isinstance(record.get("message"), dict)
            else None
        )
        if record.get("type") != "user" or not isinstance(content, list):
            return
        for block in content:
            if not (
                isinstance(block, dict)
                and block.get("type") == "tool_result"
                and block.get("tool_use_id")
            ):
                continue
            refused = False
            if block.get("is_error"):
                said = block.get("content")
                said = said if isinstance(said, str) else json.dumps(said, ensure_ascii=False)
                refused = any(marker in said for marker in self.refused_markers)
            self._result(block.get("tool_use_id"), refused)

    def _control_questions(self, control: dict, asks) -> list[str]:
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

    def feed(self, record: dict) -> None:
        if record.get("type") != "assistant":
            self._results(record)
            return
        message = record.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), list):
            raise UnknownFormat(
                f"assistant record {record.get('uuid')!r} holds no list of content blocks"
            )
        blocks = message["content"]
        kinds = {block.get("type") for block in blocks}
        if kinds - self.shown - self.unshown:
            raise UnknownFormat(
                f"assistant record {record.get('uuid')!r} holds block type(s) "
                f"{sorted(kinds - self.shown - self.unshown)}, which the criteria for "
                f"{self.criteria['agent']} do not know"
            )
        if any(record.get(flag) for flag in self.flags) or message.get("model") in self.models:
            self.log.counts["not shown"] += 1
            return
        identity = (record.get("sessionId"), record.get("uuid"), record.get("timestamp"))
        if identity in self.read:
            raise UnknownFormat(
                f"assistant record {record.get('uuid')!r} appears twice, "
                "so what it showed would be logged twice"
            )
        self.read.add(identity)
        items, awaits = [], []
        for block in blocks:
            if block.get("type") == "text":
                text = block.get("text")
                if not isinstance(text, str):
                    raise UnknownFormat(
                        f"assistant record {record.get('uuid')!r} holds a text block without text"
                    )
                for piece in _segments(text, self.phrases, self.marker_source):
                    bare = self.marker.sub("", piece).strip()
                    if any(phrase in piece for phrase in self.phrases) or (
                        self.marker.search(piece) and not bare.endswith(("?", "？"))
                    ):
                        items.append({"kind": "restatement", "text": piece})
                    elif bare.endswith(("?", "？")):
                        items.append({"kind": "question", "text": piece})
            elif block.get("type") == "tool_use" and block.get("name") in self.controls:
                control = self.controls[block["name"]]
                questions = self._control_questions(control, block.get("input"))
                if questions:
                    awaits.append(block.get("id"))
                items.extend(
                    {
                        "kind": "question",
                        "text": question,
                        "control": control["tool"],
                        "call_id": block.get("id"),
                    }
                    for question in questions
                )
        if items and not all(isinstance(value, str) and value for value in identity):
            raise UnknownFormat(
                f"assistant record {record.get('uuid')!r} lacks an id, a session or a time, "
                "so what it showed cannot be cited"
            )
        held = {
            "session": identity[0],
            "uuid": identity[1],
            "timestamp": identity[2],
            "items": items,
            "awaits": awaits,
            "refused": [],
        }
        if awaits:
            self.held.append(held)
        else:
            self._log(held)


@_stops_on_an_unexpected_shape
def read_claude_code_questions(path: Path) -> QuestionLog:
    log = QuestionLog()
    questions = ClaudeCodeQuestions(log)
    for record in _records(path, log):
        questions.feed(record)
    questions.finish()
    return log


def store_questions(
    path: Path, log: QuestionLog, *, deadline: float | None = None
) -> tuple[int, int]:
    """Store the logged questions once each, with secrets redacted. With a deadline (a
    `time.monotonic()` value), the questions scanned by then are stored and Unfinished is raised;
    a question is never stored unscanned."""
    from symphron.record import Unfinished, append, redact_texts

    entries = [shown.entry_for_ledger() for shown in log.questions]
    scanned = redact_texts([entry["text"] for entry in entries], deadline) if entries else []
    for entry, (text, places) in zip(entries, scanned, strict=False):
        if text != entry["text"]:
            entry["text"] = text
            entry["sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
            entry["redacted"] = places
    added, already = append(path, entries[: len(scanned)], key=question_key)
    if len(scanned) < len(entries):
        raise Unfinished(added, len(entries) - len(scanned))
    return added, already
