"""Sort the messages of an agent's session record by evidence of origin."""

from __future__ import annotations

import re
from pathlib import Path

from .extract_codex import extract_codex
from .extract_hermes import extract_hermes
from .extraction import (
    Extraction,
    Message,
    UnknownFormat,
    _criteria,
    _keep,
    _leave_out,
    _records,
    _stops_on_an_unexpected_shape,
    _tool_results,
)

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


def _offer(kept: list | None) -> tuple | None:
    """An offer as a cursor keeps it; one kept by an earlier version has no time."""
    if not kept:
        return None
    tool, question, labels, call, *stamp = kept
    return tool, question, None if labels is None else set(labels), call, (stamp or [""])[0]


class ClaudeCodeWords:
    """The words of a Claude Code session record, fed one record at a time. What crosses a record
    boundary is its state: the form calls asked and not yet answered, and the buttons offered just
    before the next reply. A whole read feeds it every record; a read from a cursor feeds it the
    new ones with the state the previous read left."""

    def __init__(self, result: Extraction, state: dict | None = None):
        criteria = _criteria("claude-code")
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
        state = state or {}
        self.asked: dict[str, str] = dict(state.get("asked") or {})  # form call id -> control
        # buttons shown just before the next reply: control, question, labels, call id, time; the
        # labels are None when the options are not objects, which the call's result must explain
        self.offered = _offer(state.get("offered"))
        # A client may write a history into the record again. By the id of its call, each offer that
        # is no longer open, with the id of the message that closed it, or "" when it was withdrawn
        # or never shown: an offer opens once, and a repeat of it is answered by that message alone.
        self.closed: dict[str, str] = dict(state.get("closed") or {})
        self.again = _offer(state.get("again"))

    def state(self) -> dict:
        """What the next record needs from the ones before it, as JSON values."""
        kept = {
            name: offer and [*offer[:2], offer[2] and sorted(offer[2]), *offer[3:]]
            for name, offer in (("offered", self.offered), ("again", self.again))
        }
        return {"asked": dict(self.asked), "closed": dict(self.closed), **kept}

    def _older(self, record: dict) -> bool:
        """Whether the record is older than the offer that is open. It was written again, or sent
        before the offer was made, and neither answers nor withdraws it."""
        stamp = record.get("timestamp")
        return bool(self.offered and isinstance(stamp, str) and stamp < self.offered[4])

    def _withdraw(self) -> None:
        if self.offered and self.offered[3]:
            self.closed.setdefault(self.offered[3], "")
        self.offered = None

    def _open(self, offer: tuple, record: dict) -> None:
        by = self.closed.get(offer[3])
        if by:
            self.again = offer
        elif by is None and not self._older(record):
            self._withdraw()
            self.offered = offer

    def _answered(self, record: dict) -> tuple | None:
        """The offer this message answers, if its text does. An offer is answered only by the
        user-role record that directly follows it."""
        ident = record.get("uuid") or ""
        if self.again and ident and self.closed.get(self.again[3]) == ident:
            return self.again
        if self._older(record):
            return None
        live, self.offered = self.offered, None
        if live and live[3]:
            self.closed[live[3]] = ident
        return live

    def keep(self, record: dict, source: str, text: str, evidence: str, **more) -> None:
        _keep(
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

    def feed(self, record: dict) -> None:
        criteria, result, reminder = self.criteria, self.result, self.reminder
        controls, generated, prefixes = self.controls, self.generated, self.prefixes
        carriers, checked = self.carriers, self.checked
        if record.get("type") == "system" and record.get("version") not in checked:
            result.counts["unchecked_version"] += 1
        message = record.get("message") if isinstance(record.get("message"), dict) else {}
        content = message.get("content")

        if record.get("type") == "assistant":
            for block in content if isinstance(content, list) else []:
                control = (
                    controls.get(block.get("name")) if block.get("type") == "tool_use" else None
                )
                if control is None:
                    continue
                asks = block.get("input") or {}
                if control["shape"] == "form":
                    call_id = block.get("id")
                    if not isinstance(call_id, str) or not call_id:
                        raise UnknownFormat(
                            f"record {record.get('uuid')!r} calls {control['tool']} without "
                            "an id, so its answer could not be tied to it"
                        )
                    self.asked[call_id] = control["tool"]
                    if not self._older(record):
                        self._withdraw()  # a newer question withdraws buttons offered before it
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
                    question, call_id = asks.get(control["question"], ""), block.get("id") or ""
                    stamp = record.get("timestamp") or ""
                    self._open((control["tool"], question, labels, call_id, stamp), record)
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
        form = isinstance(answers, dict) and isinstance(content, list)
        if tool_result and self.offered:
            if _tool_results(record, self.refused_markers).get(self.offered[3]):
                self._withdraw()  # refused before it ran: the buttons were never shown
        if tool_result and not form:
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    self.asked.pop(block.get("tool_use_id"), None)
            _leave_out(
                result, "tool result"
            )  # part of the agent's own turn: an offer made in it stays open
            return
        live = self._answered(record)
        if form:
            stated = record.get("origin")
            if stated is not None and not (
                isinstance(stated, dict) and criteria["origin"].get(stated.get("kind")) == "own"
            ):
                raise UnknownFormat(
                    f"record {record.get('uuid')!r} answers a form but states the origin "
                    f"{stated!r}, which is not the person's"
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
            if tool is None or not answers:
                _leave_out(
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
            _leave_out(result, "no typed text")
            return
        origin = record.get("origin")
        if isinstance(origin, dict):
            kind = origin.get("kind")
            if kind not in criteria["origin"]:
                raise UnknownFormat(
                    f"origin.kind={kind!r} is not in the criteria for {criteria['agent']}"
                )
            source, evidence = (
                criteria["origin"][kind],
                f"origin.kind={kind}" + ("; sent while the agent worked" if queued else ""),
            )
            stated = record.get("promptSource")
            if source == "own" and stated in criteria["prompt_source"]["contradicts_human"]:
                source, evidence = (
                    "pending",
                    f"origin.kind={kind} contradicts promptSource={stated}",
                )
                result.counts["contradictions"] += 1
            elif (
                source == "own"
                and stated is not None
                and stated not in criteria["prompt_source"]["agrees_with_human"]
            ):
                raise UnknownFormat(
                    f"promptSource={stated!r} beside origin.kind={kind} is not in the "
                    f"criteria for {criteria['agent']}"
                )
        elif (
            record.get("isMeta")
            or record.get("isCompactSummary")
            or record.get("turnOrigin") in generated
        ):
            source, evidence = "other", "marked as generated"
        else:
            source, evidence = "pending", "no origin stated"

        if source == "other" or text.lstrip().startswith(prefixes):
            _leave_out(
                result, evidence if source == "other" else "starts with a prefix the client writes"
            )
            return
        if text.strip() in self.marks:
            _leave_out(result, "a mark the client writes")
            return
        if others:
            evidence += f"; {others} content block(s) that are not text"
        if source == "relayed":
            self.keep(record, source, text, evidence, sender=origin.get("from"))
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


@_stops_on_an_unexpected_shape
def extract_claude_code(path: Path) -> Extraction:
    result = Extraction()
    words = ClaudeCodeWords(result)
    for record in _records(path, result):
        words.feed(record)
    return result
