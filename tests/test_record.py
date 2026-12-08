"""The append-only ledger and the words store, on temporary folders and invented messages."""

import hashlib
import multiprocessing
import tempfile
import unittest
from pathlib import Path

from symphron.extract import Message
from symphron.record import LedgerFault, RewrittenWords, append, entries, store_words, verify


def message(text="keep the old name", session="sess-invented", record="rec-1", **more):
    import hashlib

    fields = dict(
        source="own",
        text=text,
        sha256=hashlib.sha256(text.encode()).hexdigest(),
        agent="claude-code",
        session=session,
        message_id=record,
        timestamp="2031-01-02T03:04:05.000Z",
        evidence="origin.kind=human",
    )
    return Message(**(fields | more))


def _append_many(path, prefix, count):
    for number in range(count):
        append(Path(path), [{"key": f"{prefix}-{number}"}])


class Ledger(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "words.jsonl"

    def tearDown(self):
        self.folder.cleanup()

    def test_an_intact_ledger(self):
        append(self.path, [{"key": "a"}, {"key": "b"}])
        append(self.path, [{"key": "c"}])
        self.assertEqual(verify(self.path), 3)
        self.assertEqual([e["key"] for e in entries(self.path)], ["a", "b", "c"])

    def test_a_line_edited_afterwards(self):
        append(self.path, [{"key": "a"}, {"key": "b"}, {"key": "c"}])
        lines = self.path.read_text().splitlines()
        lines[0] = lines[0].replace('"a"', '"z"')
        self.path.write_text("\n".join(lines) + "\n")
        with self.assertRaises(LedgerFault) as raised:
            verify(self.path)
        self.assertEqual(raised.exception.line, 2)

    def test_a_line_removed(self):
        append(self.path, [{"key": "a"}, {"key": "b"}, {"key": "c"}])
        lines = self.path.read_text().splitlines()
        del lines[1]
        self.path.write_text("\n".join(lines) + "\n")
        with self.assertRaises(LedgerFault) as raised:
            verify(self.path)
        self.assertEqual(raised.exception.line, 2)

    def test_a_line_that_is_not_an_entry(self):
        append(self.path, [{"key": "a"}])
        with open(self.path, "a") as ledger:
            ledger.write('["not", "an", "entry"]\n')
        with self.assertRaises(LedgerFault) as raised:
            verify(self.path)
        self.assertEqual(raised.exception.line, 2)

    def test_the_last_line_edited_with_its_prev_kept(self):
        append(self.path, [{"key": "a"}, {"key": "b"}])
        lines = self.path.read_text().splitlines()
        lines[1] = lines[1].replace('"b"', '"c"')
        self.path.write_text("\n".join(lines) + "\n")
        with self.assertRaises(LedgerFault) as raised:
            verify(self.path)
        self.assertEqual(raised.exception.line, 2)

    def test_the_last_line_removed(self):
        append(self.path, [{"key": "a"}, {"key": "b"}])
        lines = self.path.read_text().splitlines()
        self.path.write_text(lines[0] + "\n")
        with self.assertRaises(LedgerFault):
            verify(self.path)

    def test_a_lone_surrogate_in_a_line_is_a_fault(self):
        append(self.path, [{"key": "a"}])
        prev = hashlib.sha256(self.path.read_bytes()).hexdigest()
        with open(self.path, "a") as ledger:
            ledger.write(f'{{"entry":{{"key":"\\ud800"}},"prev":"{prev}"}}\n')
        with self.assertRaises(LedgerFault) as raised:
            verify(self.path)
        self.assertEqual(raised.exception.line, 2)

    def test_a_batch_that_cannot_be_written_writes_nothing(self):
        append(self.path, [{"key": "a"}])
        before = self.path.read_bytes()
        with self.assertRaises(TypeError):
            append(self.path, [{"key": "b"}, {"bad": {1}}])
        self.assertEqual(self.path.read_bytes(), before)
        append(self.path, [{"key": "c"}])
        self.assertEqual(verify(self.path), 2)

    def test_a_line_nested_too_deep_to_read(self):
        append(self.path, [{"key": "a"}])
        with open(self.path, "a") as ledger:
            ledger.write('{"prev":"","entry":{"bad":' + "[" * 10000 + "0" + "]" * 10000 + "}}\n")
        with self.assertRaises(LedgerFault):
            verify(self.path)

    def test_a_missing_ledger_is_empty(self):
        self.assertEqual(verify(self.path), 0)
        self.assertEqual(list(entries(self.path)), [])

    def test_two_writers_at_once(self):
        context = multiprocessing.get_context("spawn")
        writers = [
            context.Process(target=_append_many, args=(str(self.path), name, 40))
            for name in ("x", "y")
        ]
        for writer in writers:
            writer.start()
        for writer in writers:
            writer.join(60)
            self.assertEqual(writer.exitcode, 0)
        self.assertEqual(verify(self.path), 80)
        self.assertEqual(len({e["key"] for e in entries(self.path)}), 80)


class Words(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "words.jsonl"

    def tearDown(self):
        self.folder.cleanup()

    def test_the_same_extraction_stored_twice(self):
        batch = [message(record="rec-1"), message("and keep the tests", record="rec-2")]
        self.assertEqual(store_words(self.path, batch), (2, 0))
        self.assertEqual(store_words(self.path, batch), (0, 2))
        self.assertEqual(verify(self.path), 2)

    def test_a_message_that_comes_back_with_different_text(self):
        store_words(self.path, [message(record="rec-1")])
        before = self.path.read_bytes()
        with self.assertRaises(RewrittenWords) as raised:
            store_words(
                self.path,
                [
                    message("a new one", record="rec-9"),
                    message("keep the new name", record="rec-1"),
                ],
            )
        self.assertIn("rec-1", str(raised.exception))
        self.assertEqual(self.path.read_bytes(), before)

    def test_a_copy_in_a_forked_session(self):
        self.assertEqual(
            store_words(self.path, [message(session="sess-a"), message(session="sess-b")]), (2, 0)
        )

    def test_one_button_reply_seen_under_another_question_is_one_message(self):
        first = message(
            "Yes", source="control", control="mcp__ccd_turn__wrap_up", question="Keep it?"
        )
        store_words(self.path, [first])
        with self.assertRaises(RewrittenWords):
            store_words(
                self.path,
                [
                    message(
                        "Yes",
                        source="control",
                        control="mcp__ccd_turn__wrap_up",
                        question="Rename it?",
                    )
                ],
            )
        self.assertEqual(verify(self.path), 1)

    def test_two_answers_of_one_form_are_two_messages(self):
        answers = [
            message("Yes", source="control", control="AskUserQuestion", question=q)
            for q in ("First?", "Second?")
        ]
        self.assertEqual(store_words(self.path, answers), (2, 0))

    def test_what_a_stored_message_keeps(self):
        reply = message("Yes", source="control", control="AskUserQuestion", question="Rename it?")
        store_words(self.path, [reply])
        entry = next(entries(self.path))
        for name in (
            "text",
            "sha256",
            "agent",
            "session",
            "message_id",
            "timestamp",
            "source",
            "evidence",
            "control",
            "question",
        ):
            self.assertEqual(entry[name], getattr(reply, name), name)
        self.assertEqual(entry["kind"], "words")

    def test_a_hash_that_does_not_match_the_text_is_refused(self):
        with self.assertRaises(ValueError):
            store_words(self.path, [message(sha256="0" * 64)])
        self.assertFalse(self.path.exists())


# An invented token in the shape of a GitHub personal access token; it grants nothing.
TOKEN = "ghp_" + "Xy3kQ7mN2pL9vR4tW8zB1cD5fG6hJ0aS2dF4"


class Redaction(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "words.jsonl"

    def tearDown(self):
        self.folder.cleanup()

    def test_a_text_with_a_secret(self):
        store_words(self.path, [message(f"use this token: {TOKEN} for the run")])
        entry = next(entries(self.path))
        self.assertNotIn(TOKEN, entry["text"])
        self.assertTrue(
            entry["text"].startswith("use this token: ") and entry["text"].endswith(" for the run")
        )
        self.assertIn("github-pat", entry["text"])
        self.assertEqual(entry["redacted"], 1)
        self.assertEqual(entry["sha256"], hashlib.sha256(entry["text"].encode()).hexdigest())

    def test_a_text_without_a_secret(self):
        store_words(self.path, [message("keep the old name")])
        entry = next(entries(self.path))
        self.assertEqual((entry["text"], entry["redacted"]), ("keep the old name", 0))

    def test_the_same_message_stored_twice_after_redaction(self):
        batch = [message(f"token {TOKEN}")]
        self.assertEqual(store_words(self.path, batch), (1, 0))
        self.assertEqual(store_words(self.path, batch), (0, 1))

    def test_the_scanner_cannot_run(self):
        from unittest import mock

        from symphron import record

        with mock.patch.object(record, "_scanner", return_value="/nonexistent/gitleaks"):
            with self.assertRaises(record.RedactionUnavailable):
                store_words(self.path, [message("keep the old name")])
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
