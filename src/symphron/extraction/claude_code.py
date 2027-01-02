"""The Claude Code session record walker: one record-level rule over the words and questions
readers, under one duplicate-record rule and one state blob."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import primitives
from .claude_code_text import (
    origin_class,
    segments,
    sent_before,
    typed_text,
    typed_user_turn,
)
from .extraction import Extraction, UnknownFormat
from .questions import QuestionLog, conventions, log_shown


@dataclass(frozen=True)
class Offered:
    """Buttons a control call offered, kept open until the next user-role record answers them."""

    tool: str
    question: str
    labels: frozenset[str] | None
    call: str
    timestamp: str

    @classmethod
    def from_value(cls, kept: list) -> Offered:
        tool, question, labels, call, timestamp = kept
        return cls(
            tool,
            question,
            None if labels is None else frozenset(labels),
            call,
            timestamp,
        )

    def value(self) -> list:
        labels = None if self.labels is None else sorted(self.labels)
        return [self.tool, self.question, labels, self.call, self.timestamp]


class ClaudeCodeRecord:
    """A Claude Code session record walked once: the person's words and what the agent showed are
    judged together, each record under one duplicate-record rule and one state blob. State is
    what crosses a record boundary; the full read and the read from a cursor both feed it."""

    def __init__(self, result: Extraction, log: QuestionLog):
        criteria, rules = primitives.criteria("claude-code"), conventions()
        tags = "|".join(re.escape(tag) for tag in criteria["reminder_tags"])
        self.criteria, self.result, self.log = criteria, result, log
        self.reminder = re.compile(rf"\s*<({tags})>.*</\1>\s*", re.DOTALL)
        self.controls = {c["tool"]: c for c in criteria["control"]}
        self.generated = set(criteria["generated_turn_origins"])
        self.prefixes = tuple(criteria["other_prefixes"])
        self.marks = criteria["other_texts"]
        self.carriers = criteria["user_role_records"]
        self.checked = set(criteria["checked_versions"])
        assistant = criteria["assistant"]
        self.refused_markers = assistant["refused_before_shown"]
        self.unshown_flags = assistant["unshown_flags"]
        self.unshown_models = set(assistant["unshown_models"])
        self.shown = set(assistant["shown_blocks"])
        self.unshown = set(assistant["unshown_blocks"])
        self.marker = re.compile(rules["marker"])
        self.markers = re.compile(rules["markers"])
        self.marker_source = rules["markers"]
        self.phrases = tuple(rules["restatement_phrases"])
        self.asked: dict[str, str] = {}
        self.asked_questions: dict[str, list[str]] = {}
        self.offered: Offered | None = None
        self.held: list[dict] = []
        self.seen: dict[str, str] = {}

    @classmethod
    def from_state(
        cls, result: Extraction, log: QuestionLog, state: dict | None = None
    ) -> ClaudeCodeRecord:
        """A walker from the state a previous walk saved, in the current shape, in an older one
        without marks, or none."""
        walker = cls(result, log)
        state = state or {}
        walker.asked: dict[str, str] = dict(state.get("asked") or {})
        walker.asked_questions: dict[str, list[str]] = {
            call: list(questions)
            for call, questions in (state.get("asked_questions") or {}).items()
            if isinstance(questions, list)
        }
        # buttons shown just before the next reply, with the id and the time of the call;
        # labels are None when the options are not objects, which the call's result must explain
        kept = state.get("offered")
        walker.offered: Offered | None = Offered.from_value(kept) if kept else None
        # a call whose result has not arrived, with the pieces it showed; copied, so that feeding
        # never changes the state the caller passed in
        walker.held: list[dict] = copy.deepcopy(list(state.get("held") or []))
        # a record and a user-role record are judged once, so one the client wrote again does not
        # open an offer, a question or a word again
        kept_seen = state.get("seen")
        walker.seen: dict[str, str] = dict(kept_seen) if isinstance(kept_seen, dict) else {}
        return walker

    @staticmethod
    def kept_state(kept: dict) -> dict | None:
        """The walker state a cursor saved, or None for a cursor from a version that split its
        state into words and questions."""
        if "state" not in kept:
            return None
        return dict(kept["state"] or {})

    @staticmethod
    def has_marks(state: dict) -> bool:
        """Whether a saved state knows the records it judged; when not, they are walked again."""
        return "seen" in state

    def state(self) -> dict:
        """What the next record needs from the ones before it, as JSON values."""
        return {
            "asked": dict(self.asked),
            "asked_questions": dict(self.asked_questions),
            "offered": self.offered.value() if self.offered else None,
            "held": copy.deepcopy(self.held),
            "seen": dict(self.seen),
        }

    def _judged(self, record: dict, words, questions) -> bool:
        """Whether the record, known by its type, id and time, was judged before with the same
        contribution to both readers; from now on it was. A record there at another time is not
        the same one, and one there holding something else is not known, so the walk stops."""
        key = hashlib.sha256(
            json.dumps([record.get("type"), record.get("uuid"), record.get("timestamp")]).encode(
                "utf-8"
            )
        ).hexdigest()[:16]
        mark = hashlib.sha256(
            json.dumps(
                {"words": words, "questions": questions},
                sort_keys=True,
                ensure_ascii=False,
                default=str,
            ).encode("utf-8")
        ).hexdigest()
        known = self.seen.get(key)
        if known is not None:
            if known != mark:
                raise UnknownFormat(
                    f"record {record.get('uuid')!r} at {record.get('timestamp')!r} appears twice "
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
        """Judge one record through both readers; True when it was judged before and is left out."""
        if record.get("version") is not None and record["version"] not in self.checked:
            self.result.counts["unchecked_version"] += 1
        if record.get("type") == "assistant":
            return self._assistant(record)
        judged = self._words_other(record)
        if judged is True:
            return True
        self._results(record)
        if self.held and typed_user_turn(record, self.criteria, self.reminder) is not None:
            self.finish()  # a new turn: the calls still waiting were never answered
        return None

    def _assistant(self, record: dict) -> bool | None:
        message = record.get("message")
        if isinstance(message, dict) and message.get("role") == "user":
            raise UnknownFormat(f"a user-role record of type {record.get('type')!r} is not known")
        if not isinstance(message, dict) or not isinstance(message.get("content"), list):
            raise UnknownFormat(
                f"assistant record {record.get('uuid')!r} holds no list of content blocks"
            )
        blocks = message["content"]
        kinds = {block.get("type") for block in blocks}
        unknown = kinds - self.shown - self.unshown
        if unknown:
            raise UnknownFormat(
                f"assistant record {record.get('uuid')!r} holds block type(s) "
                f"{sorted(map(str, unknown))}, which the criteria for "
                f"{self.criteria['agent']} do not know"
            )
        if any(record.get(flag) for flag in self.unshown_flags) or (
            message.get("model") in self.unshown_models
        ):
            if self._judged(record, blocks, None):
                primitives.leave_out(self.result, "written again")
                return True
            self.log.counts["not shown"] += 1
            return None  # never shown to the person: no offer it makes reaches them
        calls = [
            (self.controls[block["name"]], block)
            for block in blocks
            if block.get("type") == "tool_use" and block.get("name") in self.controls
        ]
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
                for piece in segments(text, self.phrases, self.marker_source):
                    bare = self.markers.sub("", piece).strip()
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
        words = [block.get("text") for block in blocks if block.get("type") == "text"]
        words += [block.get("id") for _, block in calls]
        if self._judged(record, words or None, items):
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
            elif asks.get(control["question"]) is None:
                self.offered = None  # no question, no box: any earlier offer is gone too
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
                self.offered = Offered(
                    control["tool"],
                    asks.get(control["question"], ""),
                    None if labels is None else frozenset(labels),
                    block.get("id") or "",
                    record.get("timestamp") or "",
                )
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
            log_shown(self.log, self.criteria["agent"], self.marker, self.phrases, held)
        return None

    def _words_other(self, record: dict) -> bool | None:
        criteria, result = self.criteria, self.result
        message = record.get("message") if isinstance(record.get("message"), dict) else {}
        content = message.get("content")
        queued = record.get("attachment") if record.get("type") == "attachment" else None
        if isinstance(queued, dict) and queued.get("type") == criteria["queued_attachment"]:
            record = {**record, "origin": queued.get("origin"), "isMeta": False}
            content = queued.get("prompt")
        elif record.get("type") not in self.carriers["read"]:
            if message.get("role") == "user" and record.get("type") not in self.carriers["copies"]:
                raise UnknownFormat(
                    f"a user-role message sits in a record of type {record.get('type')!r}, "
                    f"which the criteria for {criteria['agent']} do not know"
                )
            return None
        if record.get("type") in self.carriers["read"] and message.get("role") != "user":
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
        answers = (
            (record.get("toolUseResult") or {}).get("answers")
            if isinstance(record.get("toolUseResult"), dict)
            else None
        )
        if self._judged(record, [content, answers] if answers is not None else content, None):
            primitives.leave_out(result, "written again")
            return True
        if any(record.get(flag) for flag in criteria["user_unshown_flags"]):
            self.offered = None  # an offer is answered only by the user-role record that follows it
            primitives.leave_out(result, "a sub-agent thread")
            return None
        text, tool_result, others = typed_text(content, self.reminder)
        if tool_result and text.strip():
            raise UnknownFormat(
                f"record {record.get('uuid')!r} holds typed text beside a tool result"
            )
        named_form = isinstance(content, list) and any(
            isinstance(block, dict)
            and block.get("type") == "tool_result"
            and block.get("tool_use_id") in self.asked
            for block in content
        )
        form = isinstance(content, list) and (isinstance(answers, dict) or named_form)
        source, evidence, contradict = origin_class(record, criteria)
        if contradict:
            result.counts["contradictions"] += 1
        if form and source is not None and source != "own":
            raise UnknownFormat(
                f"record {record.get('uuid')!r} answers a form but states the origin "
                f"{record.get('origin')!r}, which is not the person's"
            )
        if tool_result and self.offered:
            if primitives.tool_results(record, self.refused_markers).get(self.offered.call):
                self.offered = None  # refused before it ran: the buttons were never shown
        if tool_result and not form:
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    self.asked.pop(block.get("tool_use_id"), None)
            primitives.leave_out(
                result, "tool result"
            )  # part of the agent's own turn: an offer made in it stays open
            return None
        live, self.offered = (
            self.offered,
            None,
        )  # an offer is answered only by the user-role record that directly follows it
        if live and sent_before(record.get("timestamp"), live.timestamp):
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
            given = bool(answers)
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
                    if tool and not given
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
            return None
        if not text.strip():
            primitives.leave_out(result, "no typed text")
            return None
        if source is None:
            if (
                record.get("isMeta")
                or record.get("isCompactSummary")
                or record.get("turnOrigin") in self.generated
            ):
                source, evidence = "other", "marked as generated"
            else:
                source, evidence = "pending", "no origin stated"

        if source == "other" or text.lstrip().startswith(self.prefixes):
            primitives.leave_out(
                result,
                evidence if source == "other" else "starts with a prefix the client writes",
            )
            return None
        if text.strip() in self.marks:
            primitives.leave_out(result, "a mark the client writes")
            return None
        if others:
            evidence += f"; {others} content block(s) that are not text"
        if queued and not contradict and source is not None:
            evidence += "; sent while the agent worked"
        if source == "relayed":
            sender = (record.get("origin") or {}).get("from")
            if not isinstance(sender, str) or not sender.strip():
                raise UnknownFormat(f"record {record.get('uuid')!r} is relayed but names no sender")
            self.keep(record, source, text, evidence, sender=sender)
        elif source == "own" and live and live.labels is None:
            raise UnknownFormat(
                f"{live.tool} offered options that are not objects, and its result does not say "
                "the call was refused before it was shown"
            )
        elif source == "own" and live and text in live.labels:
            self.keep(
                record,
                "control",
                text,
                evidence + "; equals an option offered just before",
                control=live.tool,
                question=live.question,
                asked_in=live.call or None,
            )
        else:
            self.keep(record, source, text, evidence)
        return None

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
                log_shown(self.log, self.criteria["agent"], self.marker, self.phrases, held)
        self.held = waiting

    def finish(self) -> None:
        """At the end of a whole read, or at the person's next prompt, a call without a result was
        shown: log what it holds."""
        for held in self.held:
            log_shown(self.log, self.criteria["agent"], self.marker, self.phrases, held)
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
            # the tool takes actions without an ask and draws no box then: nothing was shown
            question = asks.get(control["question"])
            questions = [] if question is None else [question]
        if not all(isinstance(q, str) and q.strip() for q in questions):
            raise UnknownFormat(f"{control['tool']} was called with a question that is not text")
        return questions


@primitives.stops_on_an_unexpected_shape
def read_claude_code_questions(path: Path) -> QuestionLog:
    log, result = QuestionLog(), Extraction()
    walker = ClaudeCodeRecord(result, log)
    for record in primitives.records(path, log):
        walker.feed(record)
    walker.finish()
    return log
