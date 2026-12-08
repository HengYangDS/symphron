"""The agreement state of each version of a reading (record format 3.1), computed only from three
ledgers: the person's words, the question log, and the readings. Nothing here is stored as state;
a state side file would only be a cache of `compute`'s result. Any entry the computation cannot
read safely stops it with StateFault; nothing is guessed."""

from __future__ import annotations

import hashlib
import re
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from importlib import resources
from pathlib import Path

from symphron.record import append, entries


class StateFault(Exception):
    """A ledger entry the agreement state cannot be computed from."""


@dataclass(frozen=True)
class Reading:
    entry: str
    version: int
    text: str
    written_at: str
    quotes: tuple[str, ...] = ()
    action: str | None = None  # a hard-to-undo action this version authorizes, if any


@dataclass
class State:
    entry: str
    version: int
    sha256: str
    # not restated | awaiting answer | not contradicted | confirmed | corrected | void
    state: str = "not restated"
    evidence: dict = field(default_factory=dict)
    approval: str | None = None  # None (no action) | "not granted" | "granted"
    approval_evidence: dict = field(default_factory=dict)
    to_verify: list[str] = field(default_factory=list)


FINAL = ("confirmed", "corrected", "void")


def _conventions() -> dict:
    return tomllib.loads(
        (resources.files("symphron") / "conventions.toml").read_text(encoding="utf-8")
    )


def reading_key(entry: dict) -> tuple:
    return ("reading", entry["entry"], entry["version"])


def store_readings(path: Path, readings: Iterable[Reading]) -> tuple[int, int]:
    """Store each version of a reading once; a stored version never changes."""
    batch = []
    for reading in readings:
        if not (isinstance(reading.version, int) and reading.version > 0 and reading.text.strip()):
            raise ValueError(
                f"reading {reading.entry} v{reading.version} needs a positive version and a text"
            )
        batch.append(
            {
                "kind": "reading",
                "entry": reading.entry,
                "version": reading.version,
                "text": reading.text,
                "sha256": hashlib.sha256(reading.text.encode("utf-8")).hexdigest(),
                "written_at": reading.written_at,
                "quotes": list(reading.quotes),
                **({"action": reading.action} if reading.action else {}),
            }
        )
    return append(path, batch, key=reading_key)


def _collapse(text: str) -> str:
    """The text with every run of whitespace as one space, so a wrapped restatement still holds
    it."""
    return re.sub(r"\s+", " ", text).strip()


def _moment(value, where: str) -> datetime:
    if not isinstance(value, str):
        raise StateFault(f"{where} has no time")
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise StateFault(f"{where} has a time that is not a time: {value!r}") from None
    if moment.tzinfo is None:
        raise StateFault(f"{where} has a time without a zone: {value!r}")
    return moment


def _checked(rows: list[dict], kind: str, required: dict[str, type]) -> list[dict]:
    """Rows with their required fields of the right type and their hash matching their text;
    times parsed."""
    out = []
    for number, row in enumerate(rows, start=1):
        where = f"{kind} entry {number} ({row.get('message_id') or row.get('entry')!r})"
        for name, expected in required.items():
            if not isinstance(row.get(name), expected) or (expected is str and not row[name]):
                raise StateFault(f"{where} lacks a valid {name}")
        for name in ("entry",):
            if name in row and not (isinstance(row[name], str) and row[name]):
                raise StateFault(f"{where} has an entry that is not an identifier")
        if "version" in row and not (
            isinstance(row["version"], int)
            and not isinstance(row["version"], bool)
            and row["version"] > 0
        ):
            raise StateFault(f"{where} has a version that is not a positive number")
        if hashlib.sha256(row["text"].encode("utf-8")).hexdigest() != row["sha256"]:
            raise StateFault(f"{where} carries a hash that is not the hash of its text")
        out.append(row | {"_at": _moment(row.get("timestamp", row.get("written_at")), where)})
    return out


def _collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _starts_with(text: str, phrases: list[str]) -> bool:
    """The text begins with a phrase that ends at a boundary: end, space or punctuation."""
    return any(
        re.match(rf"{re.escape(phrase)}(?=$|[\s，,。.!！:：;；])", text.strip())
        for phrase in phrases
    )


def compute(
    words_path: Path, questions_path: Path, readings_path: Path
) -> dict[tuple[str, int], State]:
    rules = _conventions()
    agreement = rules["agreement"]
    marker, approval_marker = re.compile(rules["marker"]), re.compile(rules["approval_marker"])
    words = sorted(
        _checked(
            list(entries(words_path)),
            "words",
            {
                "agent": str,
                "session": str,
                "message_id": str,
                "timestamp": str,
                "source": str,
                "text": str,
                "sha256": str,
            },
        ),
        key=lambda w: w["_at"],
    )
    shown = sorted(
        _checked(
            list(entries(questions_path)),
            "question-log",
            {
                "kind": str,
                "agent": str,
                "session": str,
                "message_id": str,
                "timestamp": str,
                "position": int,
                "text": str,
                "sha256": str,
            },
        ),
        key=lambda s: (s["_at"], s["position"]),
    )
    readings = _checked(
        list(entries(readings_path)),
        "readings",
        {"entry": str, "version": int, "text": str, "sha256": str, "written_at": str},
    )
    for number, row in enumerate(readings, start=1):
        if (row["entry"], row["version"]) in {
            (r["entry"], r["version"]) for r in readings[: number - 1]
        }:
            raise StateFault(
                f"readings entry {number} stores {row['entry']} v{row['version']} a second time; "
                "a stored version never changes"
            )
    for item in shown:
        named = {
            (m["entry"], int(m["version"]))
            for m in marker.finditer(approval_marker.sub("", item["text"]))
        }
        if "entry" in item and named and (item["entry"], item.get("version")) not in named:
            raise StateFault(
                f"question-log entry {item['message_id']!r} names {sorted(named)} in its text "
                f"but {item['entry']} v{item.get('version')} in its fields"
            )
    texts = {(r["entry"], r["version"]): r["text"] for r in readings}
    states = {
        (r["entry"], r["version"]): State(
            r["entry"],
            r["version"],
            r["sha256"],
            approval="not granted" if r.get("action") else None,
        )
        for r in readings
    }
    written = {(r["entry"], r["version"]): r["_at"] for r in readings}

    def bound(item: dict) -> tuple[str, int] | None:
        """The version a shown item names, if it exists and was written strictly before it was
        shown, and, for a restatement, only when its text holds that version's text."""
        if "entry" not in item or "version" not in item:
            return None
        key = (item["entry"], item["version"])
        if key not in states or written[key] >= item["_at"]:
            return None
        if item.get("kind") == "restatement" and _collapse(texts[key]) not in _collapse(
            item["text"]
        ):
            return None
        return key

    def turn_of(answer: dict) -> list[dict]:
        """What the agent showed in the answer's session after the person's previous message and
        before this answer."""
        before = [
            w["_at"]
            for w in words
            if w["session"] == answer["session"]
            and w["agent"] == answer["agent"]
            and w["_at"] < answer["_at"]
        ]
        start = max(before) if before else None
        return [
            s
            for s in shown
            if s["session"] == answer["session"]
            and s["agent"] == answer["agent"]
            and s["_at"] < answer["_at"]
            and (start is None or s["_at"] > start)
        ]

    latest: dict[tuple[str, int], dict] = {}
    for item in shown:
        key = bound(item)
        if key is not None and (key not in latest or item["_at"] > latest[key]["_at"]):
            latest[key] = item
    for key, item in latest.items():
        states[key].state = "awaiting answer"
        states[key].evidence = {
            "shown": item["message_id"],
            "shown_at": item["timestamp"],
            "_at": item["_at"],
            "_agent": item["agent"],
            "_session": item["session"],
        }

    # Control answers, bound through the question they name.
    for answer in words:
        if "control" not in answer or "question" not in answer or answer["source"] != "control":
            continue
        candidates = [
            s
            for s in shown
            if s["kind"] == "question"
            and s.get("control") == answer["control"]
            and s["text"] == answer["question"]
            and s["agent"] == answer["agent"]
            and s["session"] == answer["session"]
            and s["_at"] < answer["_at"]
        ]
        if answer.get("asked_in"):
            candidates = [s for s in candidates if s.get("call_id") == answer["asked_in"]]
        if len(candidates) != 1:
            for key in {bound(s) for s in candidates if bound(s)}:
                states[key].to_verify.append(answer["message_id"])
            continue
        asked = candidates[0]
        if asked["control"] != "AskUserQuestion" and any(
            s["kind"] == "question" and "control" not in s for s in turn_of(answer)
        ):
            for key in {bound(s) for s in turn_of(answer) if bound(s)}:
                states[key].to_verify.append(answer["message_id"])
            continue
        approvals = {
            (m["entry"], int(m["version"])) for m in approval_marker.finditer(asked["text"])
        }
        readings_named = {
            (m["entry"], int(m["version"]))
            for m in marker.finditer(approval_marker.sub("", asked["text"]))
        }
        if approvals:
            if len(approvals) == 1 and not readings_named - approvals:
                key = next(iter(approvals))
                if (
                    key in states
                    and states[key].approval
                    and written[key] < asked["_at"]
                    and answer["text"].strip() in agreement["approve_answers"]
                ):
                    states[key].approval = "granted"
                    states[key].approval_evidence = {
                        "answer": (answer["message_id"], answer["sha256"]),
                        "question": asked["message_id"],
                    }
            continue
        key = bound(asked)
        if (
            key is None
            or states[key].state in FINAL
            or answer["text"].strip() in agreement["no_change_answers"]
        ):
            continue
        text = answer["text"].strip()
        states[key].state = (
            "confirmed"
            if text in agreement["confirm_answers"]
            else "void"
            if text in agreement["reject_answers"]
            else "corrected"
        )
        states[key].evidence = {
            "answer": (answer["message_id"], answer["sha256"]),
            "question": asked["message_id"],
            "reading": states[key].sha256,
            "how": "control",
        }

    # Typed confirmation: the person's own words; what the agent showed since the person's previous
    # message restated exactly one version, every restatement in it named a stored version, and
    # nothing else was asked.
    for answer in words:
        if (
            answer["source"] != "own"
            or "control" in answer
            or not _starts_with(answer["text"], agreement["typed_confirm_phrases"])
        ):
            continue
        if any(
            w is not answer
            and w["source"] == "own"
            and w["session"] == answer["session"]
            and w["agent"] == answer["agent"]
            and w["_at"] == answer["_at"]
            for w in words
        ):
            continue  # another message at the same moment: which came first cannot be shown
        turn = turn_of(answer)
        restated = [s for s in turn if s["kind"] == "restatement"]
        named = {(s.get("entry"), s.get("version")) for s in restated}
        if (
            not restated
            or len(named) != 1
            or any(bound(s) is None for s in restated)
            or any(s["kind"] == "question" for s in turn)
        ):
            continue
        key = bound(restated[0])
        if states[key].state in FINAL:
            continue
        states[key].state = "confirmed"
        states[key].evidence = {
            "answer": (answer["message_id"], answer["sha256"]),
            "question": restated[-1]["message_id"],
            "reading": states[key].sha256,
            "how": "typed",
        }

    # Restated long ago and never answered: not contradicted.
    for state in states.values():
        if state.state == "awaiting answer":
            shown_at = state.evidence["_at"]
            since = [
                w
                for w in words
                if w["_at"] > shown_at
                and "control" not in w
                and w["source"] == "own"
                and w["agent"] == state.evidence.get("_agent")
                and w["session"] == state.evidence.get("_session")
            ]
            if len(since) >= agreement["not_contradicted_after"]:
                state.state = "not contradicted"
    for state in states.values():
        state.evidence.pop("_at", None)
        state.evidence.pop("_agent", None)
        state.evidence.pop("_session", None)
    return states
