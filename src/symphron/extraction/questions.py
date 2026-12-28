"""The question log: each restatement and question an agent showed the person, with the entry
and version of the reading it names."""

from __future__ import annotations

import functools
import hashlib
import re
import tomllib
from collections import Counter
from dataclasses import asdict, dataclass, field
from importlib import resources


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
    `body.limited_by` are templates whose `{id}` and `{prefix}` placeholders are filled here, and
    `markers` is one pattern matching either marker without group names."""
    rules = tomllib.loads(
        (resources.files("symphron") / "conventions.toml").read_text(encoding="utf-8")
    )
    body = rules["body"]
    fill = {"id": body["item_id"], "prefix": re.escape(body["item_prefix"])}
    rules["marker"] = rules["marker"].format(**fill)
    rules["approval_marker"] = rules["approval_marker"].format(**fill)
    rules["markers"] = "|".join(
        f"(?:{_unnamed(rules[name])})" for name in ("marker", "approval_marker")
    )
    for name in ("heading", "serves", "limited_by"):
        body[name] = body[name].format(**fill)
    return rules


def _unnamed(source: str) -> str:
    """A marker pattern without group names, to combine several in one regex."""
    return re.sub(r"\(\?P<[^>]+>", "(?:", source)


def log_shown(
    log: QuestionLog, agent: str, marker: re.Pattern, phrases: tuple[str, ...], held: dict
) -> None:
    """Number and log a record's pieces, leaving out the questions of refused calls."""
    position = 0
    for call in dict.fromkeys(held["refused"]):
        if any(item.get("call_id") == call for item in held["items"]):
            log.counts["refused before shown"] += 1
    for item in held["items"]:
        if item.get("call_id") in held["refused"]:
            continue
        kind, text = item["kind"], item["text"]
        entry, version = _named(log, marker, phrases, kind, text)
        if entry is None and kind == "question":
            log.counts["unmarked questions"] += 1
        if entry is None and kind == "restatement":
            log.unmarked_restatements.append(Place(held["uuid"], position))
        log.questions.append(
            Shown(
                kind,
                agent,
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
        log.counts[kind] += 1
        position += 1


def _named(log, marker, phrases, kind: str, text: str) -> tuple[str | None, int | None]:
    """The one entry and version a text names; two or more different ones are ambiguous and
    name none. A restatement names only the markers right after its phrase or at its end; a
    marker elsewhere in it is the reading's own text."""
    source = _restatement_markers(marker, phrases, text) if kind == "restatement" else text
    found = {(m["entry"], int(m["version"])) for m in marker.finditer(source)}
    if len(found) > 1:
        log.counts["ambiguous markers"] += 1
    return next(iter(found)) if len(found) == 1 else (None, None)


def _restatement_markers(marker, phrases, text: str) -> str:
    body = text.lstrip()
    for phrase in phrases:
        if body.casefold().startswith(phrase.casefold()):
            body = body[len(phrase) :].lstrip(" \t:：")
            break
    found = []
    while (lead := marker.match(body)) is not None:
        found.append(lead.group(0))
        body = body[lead.end() :].lstrip()
    while True:
        tail = body.rstrip()
        matches = list(marker.finditer(tail))
        if not matches or matches[-1].end() != len(tail):
            break
        found.append(matches[-1].group(0))
        body = tail[: matches[-1].start()]
    return " ".join(found)
