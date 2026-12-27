"""Withdrawing a stored ledger entry: the withdrawals ledger, the `symphron entry withdraw`
command, and every reader that ignores a withdrawn entry; on invented records and ledgers only."""

import hashlib
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.extraction import Message
from symphron.record import (
    DestinationFault,
    Item,
    LedgerFault,
    Reading,
    append,
    entries,
    listing,
    question_key,
    set_destination,
    store_readings,
    store_words,
    undestined,
    verify,
    word_key,
)
from symphron.record import Ledgers as RecordLedgers

BODY = "### G-1 · goal · active\n\n- Words: 「keep it」.\n"
AGENT, SESSION = "claude-code", "sess-invented"


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def at(minute):
    return f"2031-01-02T03:{minute:02d}:00.000Z"


def said(text, minute, record, *, source="own", control=None, question=None):
    entry = {
        "kind": "words",
        "agent": AGENT,
        "session": SESSION,
        "message_id": record,
        "timestamp": at(minute),
        "source": source,
        "text": text,
        "sha256": sha(text),
        "evidence": "invented",
        "redacted": 0,
    }
    return entry | ({"control": control, "question": question} if control else {})


def shown(
    text, minute, record, *, kind="question", entry=None, version=None, control=None, position=0
):
    row = {
        "kind": kind,
        "agent": AGENT,
        "session": SESSION,
        "message_id": record,
        "timestamp": at(minute),
        "position": position,
        "text": text,
        "sha256": sha(text),
    }
    return row | {
        k: v
        for k, v in (("entry", entry), ("version", version), ("control", control))
        if v is not None
    }


def reading(entry="D-1", version=1, text="Keep the old name.", minute=1):
    return Reading(
        entry=entry, version=version, text=text, written_at=at(minute), quotes=("rec-w1",)
    )


class Ledgers(RecordLedgers):
    def add(self, words=(), questions=(), readings=()):
        if words:
            append(self.words, list(words), key=word_key)
        if questions:
            append(self.questions, list(questions), key=question_key)
        if readings:
            store_readings(self.readings, list(readings))

    def state(self):
        return self.agreement()


class LedgerCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.ledgers = Ledgers(self.folder.name)
        self.question = "Keep the old name? [D-1 v1]"
        self.ledgers.add(
            words=[
                said("Keep the old name.", 0, "rec-w1"),
                said(
                    "认可这一版",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=self.question,
                ),
            ],
            questions=[
                shown(self.question, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")
            ],
            readings=[reading()],
        )

    def withdraw(self, ledger, message):
        from symphron.record import withdraw_entry

        return withdraw_entry(self.ledgers, ledger, message, by={"person": True}, now=at(9))


class WithdrawLedger(LedgerCase):
    def test_a_withdrawn_question_and_answer_no_longer_decide_the_reading(self):
        self.assertEqual(self.ledgers.state()[("D-1", 1)].state, "confirmed")
        self.withdraw("questions", "rec-q1")
        self.withdraw("words", "rec-a1")
        self.assertEqual(self.ledgers.state()[("D-1", 1)].state, "not restated")

    def test_only_the_answer_withdrawn_leaves_the_version_awaiting(self):
        self.withdraw("words", "rec-a1")
        self.assertEqual(self.ledgers.state()[("D-1", 1)].state, "awaiting answer")

    def test_withdrawing_keeps_the_words_and_question_ledgers_as_they_were(self):
        before = (self.ledgers.words.read_bytes(), self.ledgers.questions.read_bytes())
        self.withdraw("words", "rec-a1")
        self.assertEqual(
            (self.ledgers.words.read_bytes(), self.ledgers.questions.read_bytes()), before
        )
        rows = list(entries(self.ledgers.withdrawals))
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            {k: rows[0][k] for k in ("kind", "ledger", "message_id", "at", "by")},
            {
                "kind": "withdrawal",
                "ledger": "words",
                "message_id": "rec-a1",
                "at": at(9),
                "by": {"person": True},
            },
        )
        self.assertEqual(verify(self.ledgers.withdrawals), 1)

    def test_a_message_the_ledger_does_not_hold_is_refused(self):
        from symphron.record import EntryFault

        with self.assertRaises(EntryFault) as raised:
            self.withdraw("words", "rec-q1")
        self.assertIn("words", str(raised.exception))
        self.assertIn("rec-q1", str(raised.exception))
        self.assertFalse(self.ledgers.withdrawals.exists())

    def test_an_entry_withdrawn_twice_is_refused(self):
        from symphron.record import EntryFault

        self.withdraw("words", "rec-a1")
        with self.assertRaises(EntryFault):
            self.withdraw("words", "rec-a1")
        self.assertEqual(len(list(entries(self.ledgers.withdrawals))), 1)

    def test_a_withdrawn_word_is_not_quote_evidence(self):
        item = Item("D-1", "decision", "active", 1, quotes=["Keep the old name."])
        self.assertEqual(
            self.ledgers.verify_quotes([item]), {("D-1", "Keep the old name."): ("rec-w1", None)}
        )
        self.withdraw("words", "rec-w1")
        self.assertIsNone(self.ledgers.verify_quotes([item])[("D-1", "Keep the old name.")])

    def test_a_withdrawn_own_word_needs_no_destination(self):
        now = at(10)
        self.assertIn("rec-w1", [w["message_id"] for _, w in undestined(self.ledgers)])
        self.withdraw("words", "rec-w1")
        self.assertNotIn("rec-w1", [w["message_id"] for _, w in undestined(self.ledgers)])
        self.assertNotIn("rec-w1", [w["message_id"] for w in listing(self.ledgers, now)])
        with self.assertRaises(DestinationFault):
            set_destination(
                self.ledgers,
                Path(self.folder.name) / "body.md",
                message="rec-w1",
                item=None,
                none="acknowledgement",
                agent="claude-code",
                session="sess-invented",
                now=now,
            )

    def test_a_withdrawn_message_extracted_again_stays_withdrawn(self):
        self.withdraw("words", "rec-w1")
        message = Message(
            source="own",
            text="Keep the old name.",
            sha256=said("Keep the old name.", 0, "rec-w1")["sha256"],
            agent="claude-code",
            session="sess-invented",
            message_id="rec-w1",
            timestamp=at(0),
            evidence="invented",
        )
        self.assertEqual(store_words(self.ledgers.words, [message]), (0, 1))
        self.assertNotIn("rec-w1", [w["message_id"] for _, w in undestined(self.ledgers)])

    def test_the_withdrawals_ledger_is_chained(self):
        self.withdraw("words", "rec-a1")
        lines = self.ledgers.withdrawals.read_text(encoding="utf-8").splitlines(keepends=True)
        edited = lines[0].replace("rec-a1", "rec-a2")
        self.ledgers.withdrawals.write_text(edited, encoding="utf-8")
        with self.assertRaises(LedgerFault):
            verify(self.ledgers.withdrawals)


class LiveView(LedgerCase):
    def test_one_live_reads_withdrawals_once_for_both_ledgers(self):
        from symphron.record import withdrawals

        self.ledgers.add(words=[said("Another one.", 4, "rec-w2")])
        self.withdraw("questions", "rec-q1")
        self.withdraw("words", "rec-a1")
        live = self.ledgers.live()
        with mock.patch.object(withdrawals, "withdrawn", wraps=withdrawals.withdrawn) as read:
            words = live.rows("words")
            questions = live.rows("questions")
        self.assertEqual(read.call_count, 1)
        self.assertEqual([w["message_id"] for w in words], ["rec-w1", "rec-w2"])
        self.assertEqual(questions, [])

    def test_awaiting_uses_ledger_positions_of_indexed_rows_after_a_withdrawal(self):
        from symphron.record import destinations

        destinations.mark(self.ledgers)
        self.withdraw("words", "rec-w1")
        self.ledgers.add(words=[said("Another one.", 4, "rec-w2")])
        indexed = self.ledgers.live().indexed("words")
        fresh, older = destinations.awaiting(self.ledgers, indexed=indexed)
        self.assertEqual([word["message_id"] for word in fresh], ["rec-w2"])
        self.assertEqual(older, 0)

    def test_awaiting_without_a_mark_counts_every_word_older_after_a_withdrawal(self):
        from symphron.record import destinations

        self.withdraw("words", "rec-w1")
        self.ledgers.add(words=[said("Another one.", 4, "rec-w2")])
        indexed = self.ledgers.live().indexed("words")
        self.assertEqual(destinations.awaiting(self.ledgers, indexed=indexed), ([], 1))

    def test_indexed_refuses_a_ledger_that_cannot_be_withdrawn(self):
        with self.assertRaises(ValueError):
            self.ledgers.live().indexed("readings")

    def test_agreement_reads_withdrawals_once_for_a_given_live(self):
        from symphron.record import withdrawals

        live = self.ledgers.live()
        with mock.patch.object(withdrawals, "withdrawn", wraps=withdrawals.withdrawn) as read:
            self.ledgers.agreement(live=live)
        self.assertEqual(read.call_count, 1)

    def test_verify_quotes_reads_withdrawals_once_for_a_given_live(self):
        from symphron.record import withdrawals

        item = Item("D-1", "decision", "active", 1, quotes=["Keep the old name."])
        live = self.ledgers.live()
        with mock.patch.object(withdrawals, "withdrawn", wraps=withdrawals.withdrawn) as read:
            self.ledgers.verify_quotes([item], live=live)
        self.assertEqual(read.call_count, 1)

    def test_live_keeps_the_original_ledger_index_after_a_withdrawal(self):
        self.ledgers.add(words=[said("Another one.", 4, "rec-w2")])
        self.withdraw("words", "rec-w1")
        self.assertEqual(
            [(index, word["message_id"]) for index, word in self.ledgers.live().indexed("words")],
            [(1, "rec-a1"), (2, "rec-w2")],
        )
        self.assertEqual(
            [(index, word["message_id"]) for index, word in undestined(self.ledgers)],
            [(2, "rec-w2")],
        )


class WithdrawCommand(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.body = root / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        inside = root / "work"
        inside.mkdir()
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{inside}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        from symphron.record import adopt

        self.ledgers = RecordLedgers(self.home / "records" / "invented")
        adopt(self.ledgers, self.body, at(0))
        append(
            self.ledgers.words,
            [
                said("Keep the old name.", 0, "rec-w1"),
                said(
                    "认可这一版",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question="Keep it? [D-1 v1]",
                ),
            ],
            key=word_key,
        )
        append(
            self.ledgers.questions,
            [shown("Keep it? [D-1 v1]", 2, "rec-q1", entry="D-1", version=1)],
            key=question_key,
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

    def test_withdraw_appends_one_withdrawal(self):
        code, out = self.run_cli(
            "entry",
            "withdraw",
            "--record",
            "invented",
            "--ledger",
            "words",
            "--message",
            "rec-a1",
            "--agent",
            "claude-code",
            "--session",
            "sess-invented",
        )
        self.assertEqual(code, 0, out)
        self.assertIn("words rec-a1", out)
        rows = list(entries(self.ledgers.withdrawals))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["by"], {"agent": "claude-code", "session": "sess-invented"})

    def test_withdraw_json_names_the_withdrawal(self):
        code, out = self.run_cli(
            "entry",
            "withdraw",
            "--record",
            "invented",
            "--ledger",
            "questions",
            "--message",
            "rec-q1",
            "--json",
        )
        self.assertEqual(code, 0, out)
        self.assertIn('"ledger": "questions"', out)
        self.assertIn('"message_id": "rec-q1"', out)

    def test_missing_ledger_or_unknown_message_is_refused(self):
        code, out = self.run_cli(
            "entry",
            "withdraw",
            "--record",
            "invented",
            "--message",
            "rec-a1",
        )
        self.assertEqual(code, 2)
        self.assertIn("usage:", out)
        code, out = self.run_cli(
            "entry",
            "withdraw",
            "--record",
            "invented",
            "--ledger",
            "questions",
            "--message",
            "rec-a1",
        )
        self.assertNotEqual(code, 0)
        self.assertIn("rec-a1", out)
        self.assertFalse(self.ledgers.withdrawals.exists())

    def test_only_one_of_agent_and_session_is_refused(self):
        code, out = self.run_cli(
            "entry",
            "withdraw",
            "--record",
            "invented",
            "--ledger",
            "words",
            "--message",
            "rec-a1",
            "--agent",
            "claude-code",
        )
        self.assertNotEqual(code, 0)
        self.assertIn("--session", out)
        self.assertFalse(self.ledgers.withdrawals.exists())
