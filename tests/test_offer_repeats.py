"""A history that the client writes into the record again, wholly or in part: what was read is not
read again, so an offer is answered once. Invented records only."""

import json
import random
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

from test_extract_claude_code import assistant_tool_use, user

from symphron.extraction import Cursor, read_claude_code

START = datetime(2031, 1, 2, 3, 0, tzinfo=UTC)
HUMAN = {"origin": {"kind": "human"}}


def at(record, minute):
    stamp = (START + timedelta(minutes=minute)).isoformat(timespec="milliseconds")
    return record | {"timestamp": stamp.replace("+00:00", "Z")}


def offer(call, question, minute):
    asks = {"ask": question, "actions": [{"label": "Yes"}, {"label": "No"}]}
    return at(assistant_tool_use("mcp__ccd_turn__wrap_up", call, asks), minute)


def result(call, minute, content="shown", **more):
    block = {"type": "tool_result", "tool_use_id": call, "content": content} | more
    return at(user([block], f"r-{call}"), minute)


def refusal(call, minute):
    return result(call, minute, "Input validation error: Invalid arguments", is_error=True)


def pair(first, second, minute):
    """One record that calls both, of which the first is refused."""
    record = offer(first, f"Question {first}?", minute)
    record["message"]["content"] += offer(second, f"Question {second}?", minute)["message"][
        "content"
    ]
    return [record, refusal(first, minute), result(second, minute)]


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
        self.path, self.cursor = Path(folder) / "session.jsonl", None
        self.stored, self.shown = {}, {}
        self.path.write_text("", encoding="utf-8")

    def read(self, *records, deadline=None):
        with self.path.open("a", encoding="utf-8") as log:
            log.writelines(json.dumps(record) + "\n" for record in records)
        found = read_claude_code(self.path, self.cursor, deadline=deadline)
        for message in found.messages:
            said = (message.source, message.text, message.question)
            if self.stored.setdefault(message.message_id, said) != said:
                raise AssertionError(f"{message.message_id} is stored otherwise")
        for question in found.questions:
            place = (question.message_id, question.position)
            if self.shown.setdefault(place, question.text) != question.text:
                raise AssertionError(f"{place} is logged otherwise")
        self.cursor = Cursor.from_dict(json.loads(json.dumps(found.cursor.as_dict())))
        return found

    def upgraded(self, offered=None):
        """The cursor as 0.10.0 left it: it knew the open offer and nothing of the ones before."""
        kept = self.cursor.as_dict()
        self.cursor = Cursor.from_dict(
            {
                "offset": kept["offset"],
                "last_length": kept["last_length"],
                "last_sha256": kept["last_sha256"],
                "words": {"asked": kept["state"]["asked"], "offered": offered},
                "questions": {"held": kept["state"]["held"]},
                "stored": [0, 0, ""],
                "replay": "",
                "progress": 0,
            }
        )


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

    def test_an_offer_written_again_otherwise_stays_closed(self):
        """The call is the same, whatever else the client writes of it."""
        block = DELETE["message"]["content"][0]
        turned = block["input"] | {"actions": block["input"]["actions"][::-1]}
        for name, written in {
            "one more field": block | {"caller": {"type": "direct"}},
            "the labels turned": block | {"input": turned},
        }.items():
            with self.subTest(written=name):
                message = DELETE["message"] | {"content": [written]}
                told = self.told([DELETE, REFUSED], [DELETE | {"message": message}, LATER])
                self.assertEqual(told["n-9"], ("own", None))

    def test_a_question_refused_before_it_was_shown_is_not_logged_by_a_repeat(self):
        told, two = said("Go on.", "n-2", 3), pair("t-1", "t-2", 1)
        before = said("Hello.", "n-0", 0)
        for name, reads in {
            "without its refusal": [[DELETE, refusal("t-1", 2), told], [DELETE, LATER]],
            "a prompt before its refusal": [[before, DELETE, before, refusal("t-1", 2), told]],
            "beside one that was shown": [[*two, told], [two[0], LATER]],
        }.items():
            with self.subTest(repeated=name):
                session = Reads(self.folder)
                for records in reads:
                    session.read(*records)
                shown = ["Question t-2?"] if name.startswith("beside") else []
                self.assertEqual([*session.shown.values()], shown)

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

    def test_a_message_sent_before_the_offer_does_not_answer_it_and_closes_it(self):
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
                self.assertEqual(told["n-9"], ("own", None))

    def test_times_are_compared_as_times(self):
        for stamp, source in {
            "2031-01-02T03:01:00Z": "own",
            "2031-01-02T03:01:00.001Z": "control",
            "2031-01-01T19:02:00.000-08:00": "control",
            "2031-01-02T11:00:30.000+08:00": "own",
            "2031-01-02T03:00:59Z": "own",
            "some time": "own",
        }.items():
            with self.subTest(sent=stamp):
                told = self.told([DELETE, LATER | {"timestamp": stamp}])
                self.assertEqual(told["n-9"][0], source)

    def test_a_cursor_of_an_earlier_version_learns_what_was_read_before_it(self):
        asked = DELETE["message"]["content"][0]["input"]["ask"]
        open_offer = ["mcp__ccd_turn__wrap_up", asked, ["No", "Yes"], "t-1"]
        for name, first, offered, later, expected in (
            ("a refused approval", [DELETE, REFUSED], None, [DELETE, LATER], ("own", None)),
            ("the whole", [DELETE, REFUSED], None, [DELETE, REFUSED, LATER], ("own", None)),
            ("an offer left open wrongly", [DELETE, REFUSED], open_offer, [LATER], ("own", None)),
            ("an open offer", [DELETE], open_offer, [LATER], ("control", asked)),
        ):
            with self.subTest(case=name):
                session = Reads(self.folder)
                session.read(*first)
                session.upgraded(offered)
                found = session.read(*later)
                self.assertEqual([m.message_id for m in found.messages], ["n-9"])
                source, _, question = session.stored["n-9"]
                self.assertEqual((source, question), expected)

    def test_a_question_that_waits_during_the_upgrade_is_logged(self):
        session = Reads(self.folder)
        self.assertEqual(session.read(DELETE).questions, [])  # its call has no result yet
        session.upgraded()
        asked = DELETE["message"]["content"][0]["input"]["ask"]
        self.assertEqual([q.text for q in session.read(LATER).questions], [asked])

    def test_a_long_record_is_learned_over_several_reads(self):
        session = Reads(self.folder)
        session.read(DELETE, REFUSED)
        end = session.cursor.offset
        session.upgraded()
        with mock.patch("symphron.extraction.incremental.time.monotonic", return_value=2.0):
            found = session.read(DELETE, LATER, deadline=1.0)
            self.assertEqual((found.messages, found.reached_end), ([], False))
            self.assertEqual(session.cursor.offset, end)
            self.assertLess(session.cursor.progress, end)
            self.assertEqual(session.read(deadline=1.0).messages, [])
        self.assertEqual([m.message_id for m in session.read().messages], ["n-9"])
        self.assertEqual(session.stored["n-9"], ("own", "Yes", None))

    def test_a_record_replaced_while_it_is_learned_is_read_from_its_start(self):
        for name, kept in {
            "cut": [],
            "replaced": [said("More.", f"n-{n}", 3) for n in "5678"],
        }.items():
            with self.subTest(record=name):
                session = Reads(self.folder)
                session.read(DELETE, REFUSED, said("Go on.", "n-2", 3))
                session.upgraded()
                with mock.patch("symphron.extraction.incremental.time.monotonic", return_value=2.0):
                    session.read(deadline=1.0)
                first = session.path.read_text(encoding="utf-8").splitlines(keepends=True)[0]
                session.path.write_text(first, encoding="utf-8")
                session.read(*kept, LATER)
                self.assertEqual(
                    {"n-1", "n-2", "n-9", *(m["uuid"] for m in kept)}, {*session.stored}
                )

    def history(self, chance):
        """An invented conversation: offers, refused or withdrawn ones among them, and messages."""
        records, minute = [], 0
        for number in range(chance.randint(4, 12)):
            minute += 1
            kinds = (*["offer"] * 3, "refused", "pair", "form", *["message"] * 4, "generated")
            kind = chance.choice(kinds)
            if kind in ("offer", "refused"):
                records.append(offer(f"c-{number}", f"Question {number}?", minute))
                told = refusal if kind == "refused" else result
                records.append(told(f"c-{number}", minute))
            elif kind == "pair":
                records += pair(f"c-{number}", f"d-{number}", minute)
            elif kind == "form":
                records += form(f"f-{number}", minute)
            elif kind == "message":
                records.append(
                    said(chance.choice(("Yes", "Yes", "No", "More.")), f"m-{number}", minute)
                )
            else:
                records.append(at(user("[a job ended]", f"g-{number}", isMeta=True), minute))
        return records

    def test_a_history_repeated_at_random_gives_what_it_gives_once(self):
        chance, bound = random.Random(20261224), 0
        for _ in range(300):
            history = self.history(chance)
            once = Reads(self.folder)
            once.read(*history)
            session = Reads(self.folder)
            for index, record in enumerate(history, 1):
                batch = [record]
                if chance.random() < 0.3:
                    begin = chance.randrange(index)
                    batch += history[begin : chance.randint(begin + 1, index)]
                while batch:
                    size = chance.randint(1, len(batch))
                    session.read(*batch[:size])
                    batch = batch[size:]
                    if chance.random() < 0.05:
                        session.upgraded()
            self.assertEqual((session.stored, session.shown), (once.stored, once.shown))
            bound += sum(source == "control" for source, _, _ in once.stored.values())
        self.assertGreater(bound, 100)


if __name__ == "__main__":
    unittest.main()
