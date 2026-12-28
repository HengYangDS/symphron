"""Record core edge cases the fourth audit found."""

import hashlib
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.delivery import destination_section
from symphron.extraction import QuestionLog
from symphron.record import (
    ItemFault,
    LedgerFault,
    Ledgers,
    Reading,
    StateFault,
    adopt,
    append,
    destination_command,
    destinations,
    item_write,
    latest_texts,
    question_key,
    reading_key,
    rows,
    set_destination,
    store_questions,
    word_key,
)
from symphron.record import items as record_items

AGENT, SESSION = "claude-code", "sess-invented"


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def at(minute):
    return f"2031-01-02T03:{minute:02d}:00.000Z"


def said(text, minute, record, *, with_sha=True):
    entry = {
        "kind": "words",
        "agent": AGENT,
        "session": SESSION,
        "message_id": record,
        "timestamp": at(minute),
        "source": "own",
        "text": text,
        "evidence": "invented",
        "redacted": 0,
    }
    return entry | ({"sha256": sha(text)} if with_sha else {})


def restated(text, minute, record, position=0):
    return {
        "kind": "restatement",
        "agent": AGENT,
        "session": SESSION,
        "message_id": record,
        "timestamp": at(minute),
        "position": position,
        "text": text,
        "sha256": sha(text),
    }


BODY = """### G-1 · goal · active

- Words: 「keep my words」.
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.home = self.root / "symphron"
        self.home.mkdir()
        self.body = self.root / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        self.ledgers = Ledgers(self.home / "records" / "invented")
        adopt(self.ledgers, self.body, at(0))
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.root}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )

    def run_cli(self, *arguments):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(out),
        ):
            code = main(list(arguments))
        return code, out.getvalue()


class TwoRestatementsOneMessage(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.ledgers = Ledgers(Path(self.folder.name))
        append(self.ledgers.words, [said("Keep the old name.", 0, "rec-w1")], key=word_key)
        from symphron.record import store_readings

        store_readings(self.ledgers.readings, [Reading("D-1", 1, "Keep the old name.", at(1))])

    def test_a_typed_rejection_after_two_restatements_of_one_message_blocks_promotion(self):
        append(
            self.ledgers.questions,
            [
                restated("我这样理解：Keep the old name.", 2, "rec-a1", 0),
                restated("我这样理解：Keep the old name.", 2, "rec-a1", 1),
            ],
            key=question_key,
        )
        append(
            self.ledgers.words,
            [
                said("不认可", 4, "rec-w2"),
                *[said(f"another thing {n}", 5 + n, f"rec-x{n}") for n in range(5)],
            ],
            key=word_key,
        )
        self.assertEqual(self.ledgers.agreement()[("D-1", 1)].state, "awaiting answer")


class DestinationErrors(Base):
    def test_an_unwritable_ledger_folder_is_a_refusal(self):
        append(self.ledgers.words, [said("please do it", 1, "m-1")], key=word_key)
        os.chmod(self.ledgers.folder, 0o500)
        self.addCleanup(os.chmod, self.ledgers.folder, 0o700)
        out = io.StringIO()
        code = destination_command(
            [
                "set",
                "--record",
                "invented",
                "--message",
                "m-1",
                "--item",
                "G-1",
                "--agent",
                "a",
                "--session",
                "s",
            ],
            self.home,
            False,
            out=out,
        )
        self.assertEqual(code, 1, out.getvalue())
        self.assertTrue(out.getvalue().startswith("symphron destination set: refused"))

    def test_a_message_without_its_text_hash_is_a_destination_fault(self):
        append(self.ledgers.words, [said("no hash here", 1, "m-1", with_sha=False)])
        with self.assertRaises(destinations.DestinationFault):
            set_destination(
                self.ledgers,
                self.body,
                message="m-1",
                item="G-1",
                none=None,
                agent="a",
                session="s",
                now=at(2),
            )

    def test_a_destination_without_to_does_not_decide_the_message(self):
        entry = said("please do it", 1, "m-1")
        append(self.ledgers.words, [entry], key=word_key)
        append(
            self.ledgers.destinations,
            [
                {
                    "kind": "destination",
                    "message_id": "m-1",
                    "sha256": entry["sha256"],
                    "by": {"agent": "a", "session": "s"},
                    "at": at(2),
                }
            ],
        )
        self.assertEqual(destinations.latest([]), {})
        self.assertEqual(
            [word["message_id"] for _, word in destinations.undestined(self.ledgers)], ["m-1"]
        )

    def test_when_more_messages_wait_than_one_listing_shows_the_rest_come_next(self):
        destinations.mark(self.ledgers)
        append(
            self.ledgers.words,
            [said(f"please do thing {n}", 1 + n, f"m-{n}") for n in range(7)],
            key=word_key,
        )
        first, known = destination_section.section(
            self.ledgers, "invented", agent=AGENT, session=SESSION
        )
        bullets = [line for line in first if line.startswith("- ")]
        self.assertEqual(len(bullets), 5)
        self.assertTrue(any("2 more messages have none" in line for line in first), first)
        second, known = destination_section.section(
            self.ledgers, "invented", agent=AGENT, session=SESSION, told=known
        )
        bullets = [line for line in second if line.startswith("- ")]
        self.assertEqual(len(bullets), 2)
        self.assertEqual(len(known), 7)


class Patterns(Base):
    def test_a_pattern_with_a_nul_is_an_item_fault(self):
        self.assertIn("NUL", record_items.pattern_problem("src\x00bad"))
        with self.assertRaises(ItemFault):
            record_items.normalize_pattern("src\x00bad", self.root)

    def test_a_pattern_refuses_every_line_break_splitlines_breaks_at(self):
        separators = [
            "\n",
            "\r",
            "\x0b",
            "\x0c",
            "\x1c",
            "\x1d",
            "\x1e",
            "\x85",
            "\u2028",
            "\u2029",
        ]
        for ch in separators:
            with self.subTest(ch=hex(ord(ch))):
                self.assertIn("line break", record_items.pattern_problem(f"src{ch}bad"))


class CommittedRows(Base):
    def test_a_words_row_without_its_identity_is_a_ledger_fault(self):
        append(self.ledgers.words, [{"kind": "words", "message_id": "m-bad"}])
        with self.assertRaises(LedgerFault):
            append(self.ledgers.words, [said("hi", 1, "m-2")], key=word_key)

    def test_a_question_key_skips_an_entry_of_another_kind(self):
        self.assertIsNone(question_key({"kind": "words", "agent": "a"}))

    def test_an_unhashable_key_value_in_a_committed_row_is_a_ledger_fault(self):
        append(
            self.ledgers.words,
            [
                {
                    "kind": "words",
                    "agent": "a",
                    "session": ["s"],
                    "message_id": "m",
                    "timestamp": "t",
                    "text": "x",
                }
            ],
        )
        with self.assertRaises(LedgerFault):
            append(self.ledgers.words, [said("hi", 1, "m-2")], key=word_key)


class Readings(Base):
    def test_a_reading_row_without_its_text_is_an_item_fault(self):
        append(
            self.ledgers.readings,
            [{"kind": "reading", "entry": "G-1", "version": 1, "text": 5}],
        )
        with self.assertRaises(ItemFault):
            latest_texts(self.ledgers)

    def test_a_reading_row_without_a_kind_is_refused_by_both_readers(self):
        row = {
            "entry": "G-1",
            "version": 1,
            "text": "a reading",
            "sha256": sha("a reading"),
            "written_at": at(1),
            "quotes": [],
        }
        append(self.ledgers.readings, [row])
        with self.assertRaises(ItemFault):
            latest_texts(self.ledgers)
        with self.assertRaises(StateFault):
            self.ledgers.agreement()
        self.assertIsNone(reading_key(row))

    def test_add_with_a_reading_names_the_item_it_kept(self):
        real = append

        def flaky(path, *args, **kwargs):
            if Path(path).name == "readings.jsonl":
                raise ItemFault("the readings ledger cannot be written")
            return real(path, *args, **kwargs)

        with mock.patch("symphron.record.item_write.transaction.append", side_effect=flaky):
            code, out = self.run_cli(
                "item",
                "add",
                "--record",
                "invented",
                "--id",
                "G-2",
                "--level",
                "goal",
                "--field",
                "Carrier=notes.md",
                "--field",
                "Plan=none",
                "--reading",
                "a reading",
            )
        self.assertEqual(code, 1, out)
        self.assertIn("the item was changed; its reading was not recorded", out)
        self.assertIn("G-2", self.body.read_text(encoding="utf-8"))

    def test_a_failed_roll_forward_points_at_record_render(self):
        from symphron import reading as reading_module

        real = append
        real_replace = reading_module.replace_file

        def flaky(path, *args, **kwargs):
            if Path(path).name == "readings.jsonl":
                raise ItemFault("the readings ledger cannot be written")
            return real(path, *args, **kwargs)

        def failing(path, data, *args, **kwargs):
            if Path(path).resolve() == self.body.resolve():
                raise OSError("no room")
            return real_replace(path, data, *args, **kwargs)

        with (
            mock.patch("symphron.record.item_write.transaction.append", side_effect=flaky),
            mock.patch.object(reading_module, "replace_file", side_effect=failing),
        ):
            code, out = self.run_cli(
                "item",
                "add",
                "--record",
                "invented",
                "--id",
                "G-2",
                "--level",
                "goal",
                "--field",
                "Carrier=notes.md",
                "--field",
                "Plan=none",
                "--reading",
                "a reading",
            )
        self.assertEqual(code, 1, out)
        self.assertIn("the item was changed; its reading was not recorded", out)
        self.assertIn("record render --record", out)


class Separators(Base):
    def test_line_and_paragraph_separators_are_refused_as_line_breaks(self):
        with self.assertRaises(ItemFault):
            item_write.parse_fields(["Carrier=a\u2028b"])
        with self.assertRaises(ItemFault):
            item_write.validate._reading_text("a\u2029b")


class RowChecks(Base):
    def test_a_boolean_is_not_a_whole_number(self):
        row = {
            "kind": "question",
            "agent": "a",
            "session": "s",
            "message_id": "m",
            "timestamp": at(0),
            "position": True,
            "text": "x",
            "sha256": sha("x"),
        }
        with self.assertRaises(StateFault):
            rows.check_row(row, "a row", rows.QUESTION_ROW, StateFault)


class EmptyStore(unittest.TestCase):
    def test_a_store_with_nothing_to_add_does_not_walk_its_committed_rows(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        ledgers = Ledgers(Path(folder.name))

        class Counting(list):
            iterations = 0

            def __iter__(self):
                Counting.iterations += 1
                return super().__iter__()

        committed = Counting()
        with mock.patch("symphron.record.record.committed_entries", return_value=(committed, 0)):
            store_questions(ledgers.questions, QuestionLog())
        self.assertEqual(Counting.iterations, 0)


if __name__ == "__main__":
    unittest.main()
