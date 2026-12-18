"""The judge sidecar call: after a Claude Code update, judge the latest message the person sent and
append a proposal, or an abstention, to `proposals.jsonl` beside the ledgers. A proposal is never
applied: the words, question and reading ledgers and the body stay as they were."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .. import reading
from ..extraction import Message, claude_code_previous_message, conventions
from ..record import (
    JudgeFault,
    RewrittenWords,
    answer_text,
    append,
    entries,
    redact_texts,
)
from ..record.config import judge as judge_settings

AGREEMENT = ("confirm", "reject", "no_change")
_KINDS = {
    "goal",
    "constraint",
    "decision",
    "task",
    "question",
    "correction",
    "unrelated",
    "ambiguous",
} | set(AGREEMENT)


@dataclass(frozen=True)
class Ledgers:
    """The words and question ledgers as an update's last store to each left them. A ledger this
    update did not finish a store to is None, and is read where it is needed."""

    words: tuple[dict, ...] | None = None
    questions: tuple[dict, ...] | None = None


def _held(ledgers: Path, name: str, stored: tuple[dict, ...] | None):
    """The entries of one ledger: as the update stored them, or read once when it did not."""
    if stored is not None:
        return stored
    path = ledgers / name
    return tuple(entries(path)) if path.exists() else ()


# The fields of a stored word the judge's message carries, in order.
MESSAGE_FIELDS = (
    "source",
    "text",
    "sha256",
    "agent",
    "session",
    "message_id",
    "timestamp",
    "evidence",
)


def message_from_word(word: dict) -> Message | None:
    """The stored word as the judge's message; None when it lacks a field the judge needs."""
    if not all(isinstance(word.get(name), str) for name in MESSAGE_FIELDS):
        return None
    return Message(
        *[word[name] for name in MESSAGE_FIELDS],
        sender=word.get("sender"),
        control=word.get("control"),
        question=word.get("question"),
        asked_in=word.get("asked_in"),
        index=word.get("index"),
    )


def proposal_key(entry: dict) -> tuple:
    index = (entry["index"],) if "index" in entry else ()
    return (
        "proposal",
        entry["agent"],
        entry["session"],
        entry["message_id"],
        entry["time"],
        entry.get("question"),
        *index,
    )


def abstain(reason: str) -> dict:
    return {
        "kind": "ambiguous",
        "target": None,
        "reading": None,
        "language": "unknown",
        "confidence": 0.0,
        "evidence_span": "",
        "abstain_reason": reason,
    }


def _moment(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def last_restated(
    ledgers: Path, session: str, message: Message, read: Ledgers = Ledgers()
) -> dict | None:
    """The last restatement shown in this session before the message, naming an entry and a
    version, and how many of the person's messages came between it and the message. `read` holds
    the ledgers the update stored to; the others are read here."""
    at = _moment(message.timestamp)
    restatement = None
    for entry in _held(ledgers, "questions.jsonl", read.questions):
        if entry.get("kind") != "restatement" or entry.get("agent") != "claude-code":
            continue
        if entry.get("session") != session or "entry" not in entry or "version" not in entry:
            continue
        when = _moment(entry.get("timestamp"))
        if when is None or at is None or when > at:
            continue
        restatement = entry
    if restatement is None:
        return None
    when = _moment(restatement.get("timestamp"))
    ago = 0
    if when is not None and at is not None:
        counted: set[tuple] = set()
        for word in _held(ledgers, "words.jsonl", read.words):
            if word.get("agent") != "claude-code" or word.get("session") != session:
                continue
            if word.get("source") not in ("own", "control"):
                continue
            moment = _moment(word.get("timestamp"))
            if moment is not None and when < moment < at:
                # a form answer is stored as one entry per sub-question of one message
                identity = (word.get("message_id"), word.get("timestamp"))
                if identity not in counted:
                    counted.add(identity)
                    ago += 1
    return {
        "entry": restatement["entry"],
        "version": restatement["version"],
        "messages_ago": ago,
    }


def rejudge_key(entry: dict) -> tuple:
    """A review's second attempt at a message, named by the time it was made, so that the hook's
    entry stays and each attempt is a line of its own; any other entry keeps the hook's key."""
    if entry.get("kind") != "rejudge":
        return proposal_key(entry)
    index = (entry["index"],) if "index" in entry else ()
    return (
        "rejudge",
        entry["agent"],
        entry["session"],
        entry["message_id"],
        entry["time"],
        entry.get("question"),
        *index,
        entry["at"],
    )


def _payload(
    record: dict,
    session: str,
    message: Message,
    transcript: Path | None,
    read: Ledgers = Ledgers(),
    deadline: float | None = None,
) -> dict:
    rules = conventions()
    previous = (
        claude_code_previous_message(
            transcript, message.message_id, rules["judge"]["context_limit"], deadline
        )
        if transcript is not None
        else None
    )
    context = {}
    if previous:
        scanned = redact_texts([previous], deadline)
        if scanned:
            context["previous_agent_message"] = scanned[0][0]
    if message.source == "control" and message.question:
        context["answered_question"] = message.question
    record_part: dict = {"items": []}
    restated = last_restated(record["ledgers"], session, message, read)
    if restated is not None:
        record_part["last_restated"] = restated
    agreement = rules["agreement"]
    return {
        "message": {
            "text": message.text,
            "text_sha256": message.sha256,
            "agent": message.agent,
            "session": message.session,
            "message_id": message.message_id,
            "record_id": record["name"],
            "time": message.timestamp,
            "origin_class": "own" if message.source == "own" else "control_reply",
            "control": message.control,
            "question": message.question,
            "evidence": message.evidence,
        },
        "context": context,
        "record": record_part,
        "conventions": {
            "marker": rules["marker"],
            "restatement_phrases": list(rules["restatement_phrases"]),
            "reading_limit": rules["projection"]["reading_limit"],
            "agreement": {
                "confirm": list(agreement["confirm_answers"]),
                "reject": list(agreement["reject_answers"]),
                "no_change": list(agreement["no_change_answers"]),
            },
        },
    }


def _answer_from(raw) -> dict:
    if not isinstance(raw, dict):
        return abstain("output is not a JSON object")
    kind = raw.get("kind")
    if not isinstance(kind, str) or kind not in _KINDS:
        return abstain(f"unknown kind {kind!r}")
    reply = {
        key: raw.get(key)
        for key in (
            "kind",
            "target",
            "reading",
            "language",
            "confidence",
            "evidence_span",
            "abstain_reason",
        )
    }
    if isinstance(raw.get("answers"), list):
        reply["answers"] = raw["answers"]
    if reply["kind"] == "ambiguous" and not reply["abstain_reason"]:
        reply["abstain_reason"] = "the sidecar could not tell"
    if reply["kind"] in conventions()["body"]["levels"] and not (
        isinstance(reply["reading"], str) and reply["reading"].strip()
    ):
        return abstain(f"a {reply['kind']} proposal without a reading")
    return reply


def _run(settings: dict, payload: dict, limit: float) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    argv = [str(settings["command"]), *settings["args"]]
    try:
        process = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
    except OSError as error:
        return abstain(
            f"command {settings['command']} cannot be run ({type(error).__name__}: {error})"
        )
    with process:
        try:
            stdout, _ = process.communicate(body, timeout=limit)
        except subprocess.TimeoutExpired:
            # the sidecar runs in its own session, so its group ends every process it started
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            return abstain("deadline reached; no proposal")
    if process.returncode != 0:
        return abstain(f"command exited with status {process.returncode}")
    try:
        raw = reading.loads(stdout.decode("utf-8"))
    except UnicodeDecodeError, ValueError:
        return abstain("output is not JSON")
    return _answer_from(raw)


def _checked(reply: dict, payload: dict) -> dict:
    """Keep an agreement answer only when the record's own agree list holds the whole message and
    a restatement is stored; a correction has no target because no items were sent."""
    kind = reply.get("kind")
    if kind == "correction":
        return abstain("correction needs a record item and no items were sent")
    if kind not in AGREEMENT:
        return reply
    restated = payload["record"].get("last_restated")
    if not restated:
        return abstain("agreement answer without a restatement recorded in this session")
    listed = payload["conventions"]["agreement"][kind]
    if answer_text(payload["message"]["text"]) not in {answer_text(w) for w in listed}:
        return abstain(f"{kind} answer is not on the record's agree list")
    # the restatement stored here is the only version the message can be answering, so it decides
    # the target whatever the sidecar named
    return reply | {"target": {"entry": restated["entry"], "version": restated["version"]}}


def judge_message(
    home: Path,
    record: dict,
    session: str,
    message: Message,
    transcript: Path | None,
    *,
    deadline: float | None = None,
    limit: float | None = None,
    read: Ledgers = Ledgers(),
) -> dict | None:
    """The judge's answer for one message, or None when no judge is configured. The sidecar may
    take `limit` seconds, or, without one, the configured time cut to what is left before
    `deadline`. `read` holds the ledgers the caller's update stored to. Every failure is an
    abstention naming its reason."""
    try:
        settings = judge_settings(home)
    except JudgeFault as fault:
        return abstain(f"judge configuration: {fault}")
    if settings is None:
        return None
    try:
        payload = _payload(record, session, message, transcript, read, deadline)
    except Exception as error:  # never let building the input block the caller
        return abstain(f"input cannot be built ({type(error).__name__}: {error})")
    if limit is None:
        configured = (
            settings["timeout_seconds"]
            if settings["timeout_seconds"] is not None
            else conventions()["judge"]["timeout_seconds"]
        )
        limit = configured if deadline is None else min(configured, deadline - time.monotonic())
    if limit <= 0:
        return abstain("deadline reached before the judge ran; no proposal")
    return _checked(_run(settings, payload, limit), payload)


def answer_entry(kind: str, record: dict, message: Message, now: str, answer: dict) -> dict:
    """A proposals ledger entry: the hook's `proposal`, or a review's `rejudge`."""
    return {
        "kind": kind,
        "record": record["name"],
        "agent": message.agent,
        "session": message.session,
        "message_id": message.message_id,
        "time": message.timestamp,
        **({"question": message.question} if message.question else {}),
        **({"index": message.index} if message.index is not None else {}),
        "sha256": message.sha256,
        "at": now,
        "answer": answer,
    }


def _already_proposed(ledgers: Path, key: tuple) -> bool:
    path = ledgers / "proposals.jsonl"
    if not path.exists():
        return False
    return any(
        entry.get("kind") == "proposal"
        and all(name in entry for name in ("agent", "session", "message_id", "time"))
        and proposal_key(entry) == key
        for entry in entries(path)
    )


def propose(
    home: Path,
    record: dict,
    session: str,
    transcript: Path,
    deadline: float,
    now: str,
    read: Ledgers = Ledgers(),
) -> str | None:
    """Judge the session's latest own or control message in the words ledger and append one entry
    to the record's proposals ledger. Without a configured judge nothing is written; every failure
    is an abstention entry with its reason. A message that already has its proposal entry keeps it
    and the sidecar is not run again. `read` holds the ledgers the update stored to. Returns None
    when nothing failed, else the error that stopped the entry."""
    # the ledger holds the redacted words; for a form answer store_words wrote one entry per
    # sub-question, so the last one of the session's own or control entries is its latest message
    ledger = record["ledgers"]
    latest = next(
        (
            word
            for word in reversed(_held(ledger, "words.jsonl", read.words))
            if isinstance(word, dict)
            and word.get("agent") == "claude-code"
            and word.get("session") == session
            and word.get("source") in ("own", "control")
        ),
        None,
    )
    if latest is None:
        return None
    message = message_from_word(latest)
    if message is None:
        missing = [name for name in MESSAGE_FIELDS if not isinstance(latest.get(name), str)]
        return f"the latest stored word of session {session} lacks {', '.join(missing)}"[:300]
    key = proposal_key(answer_entry("proposal", record, message, now, {}))
    if _already_proposed(ledger, key):
        return None
    answer = judge_message(
        home,
        record,
        session,
        message,
        transcript,
        deadline=deadline,
        read=read,
    )
    if answer is None:
        return None
    try:
        append(
            ledger / "proposals.jsonl",
            [answer_entry("proposal", record, message, now, answer)],
            key=proposal_key,
        )
    except RewrittenWords:
        return None  # the message already has its entry, which stays
    except Exception as error:
        # never blocks the turn; the caller records the failure in the session status, which the
        # next projection states
        return f"{type(error).__name__}: {error}"[:300]
    return None
