"""A history that the client writes into the record again, wholly or in part: an offer is answered
by the message that answered it and by none later. Invented records only."""

import json
import random
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from test_extract_claude_code import assistant_tool_use, user

from symphron.extraction import Cursor, UnknownFormat, read_claude_code

START = datetime(2031, 1, 2, 3, 0, tzinfo=UTC)
HUMAN = {"origin": {"kind": "human"}}


def at(record, minute):
    stamp = (START + timedelta(minutes=minute)).isoformat(timespec="milliseconds")
    return record | {"timestamp": stamp.replace("+00:00", "Z")}


def offer(call, question, minute):
    asks = {"ask": question, "actions": [{"label": "Yes"}, {"label": "No"}]}
    return at(assistant_tool_use("mcp__ccd_turn__wrap_up", call, asks), minute)


def refusal(call, minute):
    error = "Input validation error: Invalid arguments"
    block = {"type": "tool_result", "tool_use_id": call, "content": error, "is_error": True}
    return at(user([block], f"r-{call}"), minute)


def form(call, minute):
    """A question form and the answer to it, which withdraw the buttons offered before."""
    question = f"Which of {call}?"
    asks = {"questions": [{"question": question}]}
    block = {"type": "tool_result", "tool_use_id": call, "content": "answered"}
    told = user([block], f"a-{call}", toolUseResult={"answers": {question: "Yes"}})
    return [at(assistant_tool_use("AskUserQuestion", call, asks), minute), at(told, minute)]


def said(text, ident, minute):
    return at(user(text, ident, **HUMAN), minute)


DELETE = offer("t-1", "Delete the old branches? [A:D-1 v2]", 1)
REFUSED = said("No", "n-1", 2)
LATER = said("Yes", "n-9", 9)


class Reads:
    """The reads of one session's record as it grows, each from the cursor that the one before left
    as it is kept on disk, and what is stored of them."""

    def __init__(self, folder):
        self.path, self.cursor, self.stored = Path(folder) / "session.jsonl", None, {}
        self.path.write_text("", encoding="utf-8")

    def read(self, *records):
        with self.path.open("a", encoding="utf-8") as log:
            log.writelines(json.dumps(record) + "\n" for record in records)
        found = read_claude_code(self.path, self.cursor)
        for message in found.messages:
            said = (message.source, message.text, message.question)
            if self.stored.setdefault(message.message_id, said) != said:
                raise UnknownFormat(f"{message.message_id} is stored otherwise")
        self.cursor = Cursor.from_dict(json.loads(json.dumps(found.cursor.as_dict())))
        return self


class OfferRepeats(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def told(self, *reads):
        session = Reads(self.folder)
        for records in reads:
            session.read(*records)
        return {
            ident: (source, question) for ident, (source, _, question) in session.stored.items()
        }

    def test_a_refused_approval_is_not_granted_by_a_later_yes(self):
        asked = DELETE["message"]["content"][0]["input"]["ask"]
        first = [DELETE, REFUSED]
        for name, later in {
            "the history up to the offer": [[DELETE, LATER]],
            "the same, read in two parts": [[DELETE], [LATER]],
            "the whole history": [[DELETE, REFUSED, LATER]],
            "the whole history, parted at the answer": [[DELETE], [REFUSED, LATER]],
            "twice": [[DELETE, REFUSED], [DELETE, LATER]],
        }.items():
            with self.subTest(repeated=name):
                told = self.told(first, *later)
                self.assertEqual(told, {"n-1": ("control", asked), "n-9": ("own", None)})

    def test_an_offer_that_was_never_shown_or_was_withdrawn_stays_closed(self):
        newer = offer("t-2", "Rename it?", 3)
        for name, first in {
            "refused": [DELETE, refusal("t-1", 2), said("Go on.", "n-2", 4)],
            "withdrawn": [DELETE, newer, said("Go on.", "n-2", 4)],
        }.items():
            with self.subTest(offer=name):
                told = self.told(first, [DELETE, LATER])
                self.assertEqual(told["n-9"], ("own", None))

    def test_an_open_offer_is_answered_after_a_repeated_history(self):
        pending = offer("t-3", "Publish it?", 5)
        plain = said("Yes", "n-3", 4)  # typed when nothing was asked
        history = [DELETE, REFUSED, plain, pending]
        asked = form("f-1", 0)
        for name, repeated in {
            "whole": history,
            "a form alone": asked,
            "without the open offer": history[:3],
            "the open offer alone": [pending],
            "a typed message alone": [plain],
        }.items():
            with self.subTest(repeated=name):
                told = self.told([*asked, *history], [*repeated, LATER])
                self.assertEqual(told["n-3"], ("own", None))
                self.assertEqual(told["n-9"], ("control", "Publish it?"))

    def test_what_was_sent_before_the_offer_was_made_neither_answers_nor_closes_it(self):
        """A message sent while the agent works stands in the record after the offer that the agent
        made meanwhile, with the time at which it was sent."""
        for name, sent in {
            "the person's own": {"prompt": "Yes", "origin": {"kind": "human"}},
            "a notice": {"prompt": "A job ended.", "origin": {"kind": "task-notification"}},
        }.items():
            with self.subTest(sent=name):
                queued = {"type": "attachment", "uuid": "n-4", "sessionId": DELETE["sessionId"]}
                queued["attachment"] = {"type": "queued_command"} | sent
                told = self.told([DELETE, at(queued, 0), LATER])
                self.assertEqual(told.get("n-4", ("own", None)), ("own", None))
                self.assertEqual(told["n-9"][0], "control")

    def test_a_state_that_an_earlier_version_kept_is_read(self):
        session = Reads(self.folder)
        kept = {"asked": {}, "offered": ["mcp__ccd_turn__wrap_up", "Go?", ["Yes"], "t-7"]}
        session.cursor = Cursor(words=kept)
        session.read(LATER)
        self.assertEqual(session.stored["n-9"], ("control", "Yes", "Go?"))

    def history(self, chance):
        """An invented conversation: offers, refused or withdrawn ones among them, and messages."""
        records, minute = [], 0
        for number in range(chance.randint(4, 12)):
            minute += 1
            kind = chance.choice((*["offer"] * 3, "refused", "form", *["message"] * 4, "generated"))
            if kind in ("offer", "refused"):
                records.append(offer(f"c-{number}", f"Question {number}?", minute))
                if kind == "refused":
                    records.append(refusal(f"c-{number}", minute))
            elif kind == "form":
                records += form(f"f-{number}", minute)
            elif kind == "message":
                records.append(
                    said(chance.choice(("Yes", "Yes", "No", "More.")), f"m-{number}", minute)
                )
            else:
                records.append(at(user("[a job ended]", f"g-{number}", isMeta=True), minute))
        return records

    def test_random_histories_repeated_at_random_bind_no_message_to_another_question(self):
        chance, stopped, bound, reads_made = random.Random(20261224), 0, 0, 0
        for _ in range(1500):
            history = self.history(chance)
            truth = Reads(self.folder).read(*history).stored
            written, whole = [], chance.random() < 0.3
            for index, record in enumerate(history, 1):
                written.append([record])
                if chance.random() < 0.3:
                    begin = 0 if whole else chance.randrange(index)
                    end = index if whole else chance.randint(begin + 1, index)
                    written.append(history[begin:end])
            session, batch = Reads(self.folder), []
            try:
                for part in written:
                    parted = whole or chance.random() < 0.6
                    if parted and batch:
                        session.read(*batch)
                        batch, reads_made = [], reads_made + 1
                    batch += part
                session.read(*batch)
            except UnknownFormat:
                stopped += 1
                self.assertFalse(whole, "a whole repeat, read by itself, stops nothing")
                continue
            for ident, (source, text, question) in session.stored.items():
                if source == "control":
                    self.assertEqual((source, text, question), truth[ident])
                    bound += 1
            if whole:
                self.assertEqual(session.stored, truth)
        self.assertGreater(bound, 500)
        self.assertGreater(1500 - stopped, 700)


if __name__ == "__main__":
    unittest.main()
