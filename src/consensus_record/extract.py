"""Sort the messages of an agent's session record by evidence of origin."""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from collections import Counter
from dataclasses import dataclass, field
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
    source = resources.files("consensus_record") / "criteria" / f"{name}.toml"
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


def extract_codex(path: Path) -> Extraction:
    criteria = _criteria("codex")
    own_triggers = set(criteria["own_turn_triggers"])
    result = Extraction()
    thread, kind, source_name = "", None, None
    triggers: dict[str, str] = {}  # turn id -> the trigger its client declared

    for record in _records(path, result):
        payload = record.get("payload") if isinstance(record.get("payload"), dict) else {}
        if record.get("type") == "session_meta":
            thread, stated = payload.get("id", ""), payload.get("source")
            if isinstance(stated, dict):
                kind = "sub-agent"
            elif stated in criteria["thread_source"]:
                kind, source_name = criteria["thread_source"][stated], stated
            else:
                raise UnknownFormat(f"thread source {stated!r} is not in the criteria for {criteria['agent']}")
        elif payload.get("type") == "task_started":
            triggers[payload.get("turn_id")] = (payload.get("turn_attribution") or {}).get("turn_trigger")
        elif payload.get("type") == "item_completed" and (payload.get("item") or {}).get("type") == "UserMessage":
            item = payload["item"]
            if kind == "sub-agent":
                result.counts["other"] += 1
                continue
            text = "".join(part.get("text") or "" for part in item.get("content") or [] if isinstance(part, dict))
            trigger = triggers.get(payload.get("turn_id"))
            if kind == "interactive" and trigger in own_triggers:
                source, evidence = "own", f"turn_trigger={trigger} (declared by the client)"
            else:
                source, evidence = "pending", f"turn_trigger={trigger}" if trigger else "no turn trigger stated"
                if kind == "scripted":
                    evidence += f"; thread source={source_name}"
            _keep(result, criteria["agent"], thread, item.get("id", ""), record.get("timestamp", ""), source, text, evidence)
    return result
