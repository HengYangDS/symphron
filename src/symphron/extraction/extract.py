"""Sort the messages of an agent's session record by evidence of origin."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

from . import primitives
from .extract_codex import extract_codex
from .extract_hermes import extract_hermes
from .extraction import Extraction, Message, UnknownFormat

__all__ = [
    "Message",
    "UnknownFormat",
    "extract_claude_code",
    "extract_codex",
    "extract_hermes",
]


def _typed_text(content, reminder: re.Pattern) -> tuple[str, bool, int]:
    """Of a record's content: the text apart from blocks the client added, whether a tool result is
    among its blocks, and how many blocks are neither."""
    blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
    kinds = [block.get("type") for block in blocks]
    text = "".join(
        block["text"]
        for block in blocks
        if block.get("type") == "text" and not reminder.fullmatch(block["text"])
    )
    return (
        text,
        "tool_result" in kinds,
        sum(1 for kind in kinds if kind not in ("text", "tool_result")),
    )


def _origin_class(record: dict, criteria: dict) -> tuple[str | None, str, bool]:
    """A record's origin checked: its class (own, relayed, pending, other, or None when it states
    none), the evidence that says so, and whether promptSource contradicted the origin. An origin
    that is not an object, a kind the criteria do not know and a disagreeing promptSource stop
    the read."""
    origin = record.get("origin")
    if origin is not None and not isinstance(origin, dict):
        raise UnknownFormat(
            f"record {record.get('uuid')!r} states an origin that is not an object: {origin!r}"
        )
    if not isinstance(origin, dict):
        return None, "", False
    kind = origin.get("kind")
    if kind not in criteria["origin"]:
        raise UnknownFormat(f"origin.kind={kind!r} is not in the criteria for {criteria['agent']}")
    source, evidence = criteria["origin"][kind], f"origin.kind={kind}"
    stated = record.get("promptSource")
    if source == "own" and stated in criteria["prompt_source"]["contradicts_human"]:
        return "pending", f"origin.kind={kind} contradicts promptSource={stated}", True
    if (
        source == "own"
        and stated is not None
        and stated not in criteria["prompt_source"]["agrees_with_human"]
    ):
        raise UnknownFormat(
            f"promptSource={stated!r} beside origin.kind={kind} is not in the criteria for "
            f"{criteria['agent']}"
        )
    return source, evidence, False


def _typed_user_turn(record: dict, criteria: dict, reminder: re.Pattern) -> str | None:
    """The typed text of a user-role record that starts a turn, or None when it is not one: the
    person's own or pending text, the client's reminders taken out, no tool result, not a
    generated record and not a mark the client writes."""
    if record.get("turnOrigin") in set(criteria["generated_turn_origins"]):
        return None
    queued = record.get("attachment") if record.get("type") == "attachment" else None
    if isinstance(queued, dict) and queued.get("type") == criteria["queued_attachment"]:
        record = {**record, "origin": queued.get("origin"), "isMeta": False}
        content = queued.get("prompt")
    else:
        if record.get("type") != "user" or record.get("isMeta") or record.get("isCompactSummary"):
            return None
        message = record.get("message")
        content = message.get("content") if isinstance(message, dict) else None
    if not (
        isinstance(content, str)
        or isinstance(content, list)
        and all(isinstance(block, dict) for block in content)
    ):
        return None
    text, tool_result, _ = _typed_text(content, reminder)
    if tool_result or not text.strip():
        return None
    source, _, _ = _origin_class(record, criteria)
    if source in ("relayed", "other"):
        return None
    if text.lstrip().startswith(tuple(criteria["other_prefixes"])):
        return None
    if text.strip() in criteria["other_texts"]:
        return None
    return text


def _sent_before(stamp: object, offered: object) -> bool:
    """Whether a message was sent before the offer it follows was made. Times that cannot be
    compared show no order, and what is not shown to follow an offer does not answer it."""
    try:
        return datetime.fromisoformat(stamp) < datetime.fromisoformat(offered)
    except TypeError, ValueError:
        return True


class ClaudeCodeWords:
    """The words of a Claude Code session record, fed one record at a time. What crosses a record
    boundary is its state: the form calls asked and not yet answered, the buttons offered just
    before the next reply, and the marks of what was judged. A whole read feeds it every record; a
    read from a cursor feeds it the new ones with the state the previous read left."""

    def __init__(self, result: Extraction, state: dict | None = None):
        criteria = primitives.criteria("claude-code")
        tags = "|".join(re.escape(tag) for tag in criteria["reminder_tags"])
        self.criteria, self.result = criteria, result
        self.reminder = re.compile(rf"\s*<({tags})>.*</\1>\s*", re.S)
        self.controls = {c["tool"]: c for c in criteria["control"]}
        self.generated = set(criteria["generated_turn_origins"])
        self.prefixes = tuple(criteria["other_prefixes"])
        self.marks = criteria["other_texts"]
        self.carriers = criteria["user_role_records"]
        self.checked = set(criteria["checked_versions"])
        self.refused_markers = criteria["assistant"]["refused_before_shown"]
        self.unshown_flags = criteria["assistant"]["unshown_flags"]
        self.unshown_models = set(criteria["assistant"]["unshown_models"])
        state = state or {}
        self.asked: dict[str, str] = dict(state.get("asked") or {})  # form call id -> control
        self.asked_questions: dict[str, list[str]] = {
            call: list(questions)
            for call, questions in (state.get("asked_questions") or {}).items()
            if isinstance(questions, list)
        }
        # buttons shown just before the next reply, with the id and the time of the call;
        # labels are None when the options are not objects, which the call's result must explain
        kept = state.get("offered")
        self.offered: tuple[str, str, set[str] | None, str, str] | None = (
            (*kept[:2], None if kept[2] is None else set(kept[2]), *kept[3:]) if kept else None
        )
        # The client may write a part of the history into the record again. A question and a
        # user-role record are judged once, so an offer that was answered, withdrawn or never shown
        # does not open again.
        kept_seen = state.get("seen")
        self.seen: dict[str, str] = dict(kept_seen) if isinstance(kept_seen, dict) else {}

    def state(self) -> dict:
        """What the next record needs from the ones before it, as JSON values."""
        offered = self.offered
        return {
            "asked": dict(self.asked),
            "asked_questions": dict(self.asked_questions),
            "offered": [
                offered[0],
                offered[1],
                None if offered[2] is None else sorted(offered[2]),
                *offered[3:],
            ]
            if offered
            else None,
            "seen": dict(self.seen),
        }

    def _again(self, record: dict, held) -> bool:
        """Whether the record, known by its id, its time and what it held, was judged before; from
        now on it was. The id alone does not tell: one message may stand there at two times; and
        one id and time holding something else is not known, so the run stops on it."""
        key = hashlib.sha256(
            json.dumps([record.get("type"), record.get("uuid"), record.get("timestamp")]).encode(
                "utf-8"
            )
        ).hexdigest()[:16]
        told = json.dumps([record.get("uuid"), record.get("timestamp"), held], sort_keys=True)
        mark = hashlib.sha256(told.encode("utf-8")).hexdigest()[:16]
        known = self.seen.get(key)
        if known is not None:
            if known != mark:
                raise UnknownFormat(
                    f"record {record.get('uuid')!r} at {record.get('timestamp')!r} was read "
                    "with other content, so what it says is not known"
                )
            return True
        self.seen[key] = mark
        return False

    def keep(self, record: dict, source: str, text: str, evidence: str, **more) -> None:
        primitives.keep(
            self.result,
            self.criteria["agent"],
            record.get("sessionId", ""),
            record.get("uuid", ""),
            record.get("timestamp", ""),
            source,
            text,
            evidence,
            **more,
        )

    def feed(self, record: dict) -> bool | None:
        """Judge one record; True when it was judged before and is left out."""
        criteria, result, reminder = self.criteria, self.result, self.reminder
        controls, generated, prefixes = self.controls, self.generated, self.prefixes
        carriers, checked = self.carriers, self.checked
        if record.get("version") is not None and record["version"] not in checked:
            result.counts["unchecked_version"] += 1
        message = record.get("message") if isinstance(record.get("message"), dict) else {}
        content = message.get("content")

        if record.get("type") == "assistant":
            if any(record.get(flag) for flag in self.unshown_flags) or (
                message.get("model") in self.unshown_models
            ):
                return  # never shown to the person: no offer it makes reaches them
            calls = [
                (controls[block["name"]], block)
                for block in (content if isinstance(content, list) else [])
                if block.get("type") == "tool_use" and block.get("name") in controls
            ]
            if not calls:
                return
            if self._again(record, [block.get("id") for _, block in calls]):
                return True
            for control, block in calls:
                asks = block.get("input") or {}
                if control["shape"] == "form":
                    call_id = block.get("id")
                    if not isinstance(call_id, str) or not call_id:
                        raise UnknownFormat(
                            f"record {record.get('uuid')!r} calls {control['tool']} without "
                            "an id, so its answer could not be tied to it"
                        )
                    self.asked[call_id] = control["tool"]
                    asked = asks.get(control["questions"]) or []
                    self.asked_questions[call_id] = [
                        item.get(control["question"])
                        for item in asked
                        if isinstance(item, dict) and isinstance(item.get(control["question"]), str)
                    ]
                    self.offered = None  # a newer question withdraws buttons offered before it
                else:
                    options = asks.get(control["options"]) or []
                    labels = (
                        {
                            o[control["label"]]
                            for o in options
                            if isinstance(o.get(control["label"]), str)
                        }
                        if all(isinstance(o, dict) for o in options)
                        else None
                    )
                    self.offered = (
                        control["tool"],
                        asks.get(control["question"], ""),
                        labels,
                        block.get("id") or "",
                        record.get("timestamp") or "",
                    )
            return
        queued = record.get("attachment") if record.get("type") == "attachment" else None
        if isinstance(queued, dict) and queued.get("type") == criteria["queued_attachment"]:
            record = {**record, "origin": queued.get("origin"), "isMeta": False}
            content = queued.get("prompt")
        elif record.get("type") not in carriers["read"]:
            if message.get("role") == "user" and record.get("type") not in carriers["copies"]:
                raise UnknownFormat(
                    f"a user-role message sits in a record of type {record.get('type')!r}, "
                    f"which the criteria for {criteria['agent']} do not know"
                )
            return

        if (
            record.get("type") in carriers["read"]
            and record.get("type") == "user"
            and message.get("role") != "user"
        ):
            raise UnknownFormat(
                f"record {record.get('uuid')!r} is a user record whose message role is "
                f"{message.get('role')!r}, not the user's"
            )
        if not (
            isinstance(content, str)
            or isinstance(content, list)
            and all(isinstance(block, dict) for block in content)
        ):
            raise UnknownFormat(
                f"record {record.get('uuid')!r} holds content that is neither "
                "text nor a list of blocks"
            )
        text, tool_result, others = _typed_text(content, reminder)
        if tool_result and text.strip():
            raise UnknownFormat(
                f"record {record.get('uuid')!r} holds typed text beside a tool result"
            )
        answers = (
            (record.get("toolUseResult") or {}).get("answers")
            if isinstance(record.get("toolUseResult"), dict)
            else None
        )
        named_form = isinstance(content, list) and any(
            isinstance(block, dict)
            and block.get("type") == "tool_result"
            and block.get("tool_use_id") in self.asked
            for block in content
        )
        form = isinstance(content, list) and (isinstance(answers, dict) or named_form)
        source, evidence, contradict = _origin_class(record, criteria)
        if contradict:
            result.counts["contradictions"] += 1
        if form and source is not None and source != "own":
            raise UnknownFormat(
                f"record {record.get('uuid')!r} answers a form but states the origin "
                f"{record.get('origin')!r}, which is not the person's"
            )
        if tool_result and self.offered:
            if primitives.tool_results(record, self.refused_markers).get(self.offered[3]):
                self.offered = None  # refused before it ran: the buttons were never shown
        if tool_result and not form:
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    self.asked.pop(block.get("tool_use_id"), None)
            primitives.leave_out(
                result, "tool result"
            )  # part of the agent's own turn: an offer made in it stays open
            return
        if self._again(record, [content, answers] if answers is not None else content):
            primitives.leave_out(result, "written again")
            return True
        live, self.offered = (
            self.offered,
            None,
        )  # an offer is answered only by the user-role record that directly follows it
        if live and _sent_before(record.get("timestamp"), live[4]):
            live = None
        if form:
            if answers is None:
                answers = {}
            if not isinstance(answers, dict):
                raise UnknownFormat(
                    f"record {record.get('uuid')!r} answers a form with answers that are not an "
                    "object"
                )
            call = next(
                (
                    b.get("tool_use_id")
                    for b in content
                    if isinstance(b, dict) and b.get("tool_use_id") in self.asked
                ),
                None,
            )
            tool = self.asked.get(call) if call else None
            if call:
                self.asked.pop(call, None)
            known_questions = self.asked_questions.pop(call, None) if call else None
            # a multi-select answer is a list of the chosen texts
            answers = {
                question: "; ".join(item for item in answer if item.strip())
                if isinstance(answer, list) and all(isinstance(item, str) for item in answer)
                else answer
                for question, answer in answers.items()
            }
            for question, answer in answers.items():
                if not isinstance(answer, str):
                    raise UnknownFormat(
                        f"record {record.get('uuid')!r} answers {question!r} with "
                        f"{type(answer).__name__}, not text"
                    )
            answers = {question: answer for question, answer in answers.items() if answer.strip()}
            if known_questions is not None:
                answers = {
                    question: answer
                    for question, answer in answers.items()
                    if question in known_questions
                }
            if tool is None or not answers:
                primitives.leave_out(
                    result,
                    "form returned with no answer"
                    if tool
                    else "answers whose question is not in this record",
                )
            for index, (question, answer) in enumerate(answers.items() if tool else ()):
                self.keep(
                    record,
                    "control",
                    answer,
                    "toolUseResult.answers",
                    control=tool,
                    question=question,
                    asked_in=call,
                    index=index,
                )
            return
        if not text.strip():
            primitives.leave_out(result, "no typed text")
            return
        if source is None:
            if (
                record.get("isMeta")
                or record.get("isCompactSummary")
                or record.get("turnOrigin") in generated
            ):
                source, evidence = "other", "marked as generated"
            else:
                source, evidence = "pending", "no origin stated"
        elif queued and not contradict:
            evidence += "; sent while the agent worked"

        if source == "other" or text.lstrip().startswith(prefixes):
            primitives.leave_out(
                result, evidence if source == "other" else "starts with a prefix the client writes"
            )
            return
        if text.strip() in self.marks:
            primitives.leave_out(result, "a mark the client writes")
            return
        if others:
            evidence += f"; {others} content block(s) that are not text"
        if source == "relayed":
            sender = (record.get("origin") or {}).get("from")
            if not isinstance(sender, str) or not sender.strip():
                raise UnknownFormat(f"record {record.get('uuid')!r} is relayed but names no sender")
            self.keep(record, source, text, evidence, sender=sender)
        elif source == "own" and live and live[2] is None:
            raise UnknownFormat(
                f"{live[0]} offered options that are not objects, and its result does not say "
                "the call was refused before it was shown"
            )
        elif source == "own" and live and text in live[2]:
            self.keep(
                record,
                "control",
                text,
                evidence + "; equals an option offered just before",
                control=live[0],
                question=live[1],
                asked_in=live[3] or None,
            )
        else:
            self.keep(record, source, text, evidence)


@primitives.stops_on_an_unexpected_shape
def extract_claude_code(path: Path) -> Extraction:
    result = Extraction()
    words = ClaudeCodeWords(result)
    for record in primitives.records(path, result):
        words.feed(record)
    return result
