"""The question log: each restatement and question an agent showed the person, with the entry
and version of the reading it names. Read from the agent's own session record; never written by
the agent."""

from __future__ import annotations

import copy
import functools
import hashlib
import json
import re
import tomllib
from collections import Counter
from dataclasses import asdict, dataclass, field
from importlib import resources
from pathlib import Path

from . import primitives
from .extract import _typed_user_turn
from .extraction import UnknownFormat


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


@functools.cache
def conventions() -> dict:
    """The packaged conventions, read once per process: they change only with an install, which
    starts new processes. Every module of the package reads them here. The identifier form is
    kept once in `body.item_id`; `marker`, `approval_marker`, `body.heading`, `body.serves` and
    `body.limited_by` are templates whose `{id}` and `{prefix}` placeholders are filled here."""
    rules = tomllib.loads(
        (resources.files("symphron") / "conventions.toml").read_text(encoding="utf-8")
    )
    body = rules["body"]
    fill = {"id": body["item_id"], "prefix": re.escape(body["item_prefix"])}
    rules["marker"] = rules["marker"].format(**fill)
    rules["approval_marker"] = rules["approval_marker"].format(**fill)
    for name in ("heading", "serves", "limited_by"):
        body[name] = body[name].format(**fill)
    return rules


def _segments(text: str, phrases: tuple[str, ...], marker_source: str) -> list[str]:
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


def record_key(uuid, timestamp) -> str:
    """The key a record that showed something is remembered by: its id and its time."""
    told = json.dumps([uuid, timestamp], ensure_ascii=False, default=str)
    return hashlib.sha256(told.encode("utf-8")).hexdigest()[:16]


class ClaudeCodeQuestions:
    """The question log of a Claude Code session record, fed one record at a time. An assistant
    record whose control calls have no result yet is held, and its pieces are numbered and logged
    once every call has a result; a call refused before it was shown adds nothing and takes no
    position, so the positions are the ones a whole read gives. The held records are the only
    state a record boundary carries; a record that the client wrote again is left out within one
    read, and by the store across reads."""

    def __init__(self, log: QuestionLog, state: dict | None = None):
        criteria, rules = primitives.criteria("claude-code"), conventions()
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
        # what each record judged so far showed, by a hash of its identity; a record written
        # again shows the same and is left out, one that shows something else stops the read
        self.seen: dict[str, str] = dict((state or {}).get("seen") or {})
        tags = "|".join(re.escape(tag) for tag in criteria["reminder_tags"])
        self.reminder = re.compile(rf"\s*<({tags})>.*</\1>\s*", re.S)
        # copied, so that feeding never changes the state the caller passed in
        self.held: list[dict] = copy.deepcopy(list((state or {}).get("held") or []))

    def state(self) -> dict:
        """What the next record needs from the ones before it, as JSON values."""
        return {"held": self.held, "seen": self.seen}

    def _named(self, kind: str, text: str) -> tuple[str | None, int | None]:
        """The one entry and version a text names; two or more different ones are ambiguous and
        name none. A restatement names only the markers right after its phrase or at its end; a
        marker elsewhere in it is the reading's own text."""
        source = self._restatement_markers(text) if kind == "restatement" else text
        found = {(m["entry"], int(m["version"])) for m in self.marker.finditer(source)}
        if len(found) > 1:
            self.log.counts["ambiguous markers"] += 1
        return next(iter(found)) if len(found) == 1 else (None, None)

    def _restatement_markers(self, text: str) -> str:
        body = text.lstrip()
        for phrase in self.phrases:
            if body.casefold().startswith(phrase.casefold()):
                body = body[len(phrase) :].lstrip(" \t:：")
                break
        found = []
        while (lead := self.marker.match(body)) is not None:
            found.append(lead.group(0))
            body = body[lead.end() :].lstrip()
        while True:
            tail = body.rstrip()
            matches = list(self.marker.finditer(tail))
            if not matches or matches[-1].end() != len(tail):
                break
            found.append(matches[-1].group(0))
            body = tail[: matches[-1].start()]
        return " ".join(found)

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
            entry, version = self._named(kind, text)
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
        """At the end of a whole read, or at the person's next prompt, a call without a result was
        shown: log what it holds."""
        for held in self.held:
            self._log(held)
        self.held = []

    def _results(self, record: dict) -> None:
        for call, refused in primitives.tool_results(record, self.refused_markers).items():
            self._result(call, refused)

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
            if self.held and _typed_user_turn(record, self.criteria, self.reminder) is not None:
                self.finish()  # a new turn: the calls still waiting were never answered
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
        session, uuid, timestamp = (
            record.get("sessionId"),
            record.get("uuid"),
            record.get("timestamp"),
        )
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
                    if any(phrase.casefold() in piece.casefold() for phrase in self.phrases) or (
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
        if items and not all(
            isinstance(value, str) and value for value in (session, uuid, timestamp)
        ):
            raise UnknownFormat(
                f"assistant record {record.get('uuid')!r} lacks an id, a session or a time, "
                "so what it showed cannot be cited"
            )
        key = record_key(uuid, timestamp)
        mark = hashlib.sha256(
            json.dumps(items, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        ).hexdigest()
        known = self.seen.get(key)
        if known is not None:
            if known == mark:
                return  # the client wrote it again
            raise UnknownFormat(
                f"assistant record {record.get('uuid')!r} appears twice and shows something "
                "else, so what it showed is not known"
            )
        self.seen[key] = mark
        held = {
            "session": session,
            "uuid": uuid,
            "timestamp": timestamp,
            "items": items,
            "awaits": awaits,
            "refused": [],
        }
        if awaits:
            self.held.append(held)
        else:
            self._log(held)


@primitives.stops_on_an_unexpected_shape
def read_claude_code_questions(path: Path) -> QuestionLog:
    from .extract import ClaudeCodeWords
    from .extraction import Extraction

    log, result = QuestionLog(), Extraction()
    words, questions = ClaudeCodeWords(result), ClaudeCodeQuestions(log)
    for record in primitives.records(path, log):
        if not words.feed(record):
            questions.feed(record)
    questions.finish()
    return log
