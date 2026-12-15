"""The judge sidecar call: after a Claude Code update, judge the latest message the person sent and
append a proposal, or an abstention, to `proposals.jsonl` beside the ledgers. A proposal is never
applied: the words, question and reading ledgers and the body stay as they were."""

from __future__ import annotations

import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

from ..extraction import Message, claude_code_previous_message, conventions
from ..record import JudgeFault, LedgerBusy, append, collapse, entries
from ..record.config import judge as judge_settings

KINDS = {
    "goal",
    "constraint",
    "decision",
    "task",
    "question",
    "correction",
    "unrelated",
    "ambiguous",
}
AGREEMENT = ("confirm", "reject", "no_change")
_KINDS = KINDS | set(AGREEMENT)
_TRAILING = re.compile(r"[\s。.！!？?，,；;：:]+$")


def _answer(text: str) -> str:
    """A message as it is matched against the agree lists: whitespace collapsed and trailing
    sentence punctuation dropped, the same rule the agreement state uses."""
    return _TRAILING.sub("", collapse(text or ""))


def proposal_key(entry: dict) -> tuple:
    return (
        "proposal",
        entry["agent"],
        entry["session"],
        entry["message_id"],
        entry["time"],
        entry.get("question"),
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


def last_restated(ledgers: Path, session: str, message: Message) -> dict | None:
    """The last restatement shown in this session before the message, naming an entry and a
    version, and how many of the person's messages came between it and the message."""
    questions = ledgers / "questions.jsonl"
    if not questions.exists():
        return None
    at = _moment(message.timestamp)
    restatement = None
    for entry in entries(questions):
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
    words = ledgers / "words.jsonl"
    if words.exists() and when is not None and at is not None:
        for word in entries(words):
            if word.get("agent") != "claude-code" or word.get("session") != session:
                continue
            if word.get("source") not in ("own", "control"):
                continue
            moment = _moment(word.get("timestamp"))
            if moment is not None and when < moment < at:
                ago += 1
    return {
        "entry": restatement["entry"],
        "version": restatement["version"],
        "messages_ago": ago,
    }


def _payload(record: dict, session: str, message: Message, transcript: Path) -> dict:
    rules = conventions()
    previous = claude_code_previous_message(
        transcript, message.message_id, rules["judge"]["context_limit"]
    )
    context = {}
    if previous:
        context["previous_agent_message"] = previous
    if message.source == "control" and message.question:
        context["answered_question"] = message.question
    record_part: dict = {"items": []}
    restated = last_restated(record["ledgers"], session, message)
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
    if kind not in _KINDS:
        return abstain(f"unknown kind {kind!r}")
    answer = {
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
        answer["answers"] = raw["answers"]
    if answer["kind"] == "ambiguous" and not answer["abstain_reason"]:
        answer["abstain_reason"] = "the sidecar could not tell"
    return answer


def _run(settings: dict, payload: dict, limit: float) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    argv = [str(settings["command"]), *settings["args"]]
    try:
        done = subprocess.run(argv, input=body, capture_output=True, timeout=limit)
    except subprocess.TimeoutExpired:
        return abstain("deadline reached; no proposal")
    except OSError as error:
        return abstain(
            f"command {settings['command']} cannot be run ({type(error).__name__}: {error})"
        )
    if done.returncode != 0:
        return abstain(f"command exited with status {done.returncode}")
    try:
        raw = json.loads(done.stdout.decode("utf-8"))
    except UnicodeDecodeError, ValueError:
        return abstain("output is not JSON")
    return _answer_from(raw)


def _checked(answer: dict, payload: dict) -> dict:
    """Keep an agreement answer only when the record's own agree list holds the whole message and
    a restatement is stored; a correction has no target because no items were sent."""
    kind = answer.get("kind")
    if kind == "correction":
        return abstain("correction needs a record item and no items were sent")
    if kind not in AGREEMENT:
        return answer
    restated = payload["record"].get("last_restated")
    if not restated:
        return abstain("agreement answer without a restatement recorded in this session")
    listed = payload["conventions"]["agreement"][kind]
    if _answer(payload["message"]["text"]) not in {_answer(word) for word in listed}:
        return abstain(f"{kind} answer is not on the record's agree list")
    if answer.get("target") is None:
        return answer | {"target": {"entry": restated["entry"], "version": restated["version"]}}
    return answer


def propose(
    home: Path,
    record: dict,
    session: str,
    messages: list[Message],
    transcript: Path,
    deadline: float,
    now: str,
) -> None:
    """Judge the latest own or control message stored in this update and append one entry to the
    record's proposals ledger. Without a configured judge nothing is written; every failure is an
    abstention entry with its reason."""
    if not messages:
        return
    message = messages[-1]
    try:
        settings = judge_settings(home)
    except JudgeFault as fault:
        answer = abstain(f"judge configuration: {fault}")
    else:
        if settings is None:
            return
        try:
            payload = _payload(record, session, message, transcript)
        except Exception as error:  # never let building the input block the turn
            answer = abstain(f"input cannot be built ({type(error).__name__}: {error})")
        else:
            rules = conventions()
            configured = (
                settings["timeout_seconds"]
                if settings["timeout_seconds"] is not None
                else rules["judge"]["timeout_seconds"]
            )
            left = deadline - time.monotonic()
            answer = (
                abstain("deadline reached before the judge ran; no proposal")
                if left <= 0
                else _checked(_run(settings, payload, min(configured, left)), payload)
            )
    entry = {
        "kind": "proposal",
        "record": record["name"],
        "agent": message.agent,
        "session": message.session,
        "message_id": message.message_id,
        "time": message.timestamp,
        **({"question": message.question} if message.question else {}),
        "sha256": message.sha256,
        "at": now,
        "answer": answer,
    }
    try:
        append(record["ledgers"] / "proposals.jsonl", [entry], key=proposal_key)
    except OSError, LedgerBusy:
        pass  # the ledgers folder is not writable or busy; nothing else can be done in the hook
