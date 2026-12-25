"""The append-only ledger and the words store, on temporary folders and invented messages."""

import hashlib
import multiprocessing
import tempfile
import unittest
from pathlib import Path

from symphron.extraction import Message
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

    def test_a_line_past_the_depth_limit_cannot_be_written_back(self):
        append(self.path, [{"key": "a"}])
        with open(self.path, "a") as ledger:
            ledger.write('{"prev":"","entry":{"bad":' + "[" * 1000 + "0" + "]" * 1000 + "}}\n")
        with self.assertRaises(LedgerFault) as raised:
            verify(self.path)
        self.assertIn("can be written back", str(raised.exception))

    def test_a_missing_ledger_is_empty(self):
        self.assertEqual(verify(self.path), 0)
        self.assertEqual(list(entries(self.path)), [])

    def test_seen_cannot_be_used_with_prepare(self):
        from symphron.record import record as record_module

        append(self.path, [{"key": "a"}])
        committed, size = record_module.committed_entries(self.path)
        with self.assertRaises(ValueError):
            append(self.path, prepare=lambda rows: [{"key": "b"}], seen=(committed, size))
        self.assertEqual([e["key"] for e in entries(self.path)], ["a"])

    def test_an_append_can_return_every_entry_the_ledger_holds_after_it(self):
        self.assertEqual(append(self.path, [{"key": "a"}]), (1, 0))
        added, present, held = append(self.path, [{"key": "b"}], with_entries=True)
        self.assertEqual((added, present, [e["key"] for e in held]), (1, 0, ["a", "b"]))

    def test_an_append_interrupted_before_its_head(self):
        append(self.path, [{"key": "a"}])
        prev = hashlib.sha256(self.path.read_bytes()).hexdigest()
        tail = ('{"entry":{"key":"b"},"prev":"' + prev + '"}\n').encode()
        with open(self.path, "ab") as ledger:
            ledger.write(tail)
        self.assertEqual([e["key"] for e in entries(self.path)], ["a"])
        with self.assertRaises(LedgerFault):
            verify(self.path)
        append(self.path, [{"key": "c"}])
        self.assertEqual([e["key"] for e in entries(self.path)], ["a", "c"])
        self.assertEqual(verify(self.path), 2)
        self.assertEqual(self.path.with_name("words.jsonl.uncommitted").read_bytes(), tail)

    def test_a_torn_last_line(self):
        append(self.path, [{"key": "a"}])
        with open(self.path, "ab") as ledger:
            ledger.write(b'{"entry":{"ke')
        self.assertEqual([e["key"] for e in entries(self.path)], ["a"])
        append(self.path, [{"key": "c"}])
        self.assertEqual(verify(self.path), 2)

    def test_seen_is_not_trusted_when_the_head_is_gone(self):
        append(self.path, [{"key": "a"}])
        self.path.with_name("words.jsonl.head").unlink()
        with self.assertRaises(LedgerFault):
            append(self.path, [{"key": "b"}], seen=([], 0))
        self.assertEqual(len(self.path.read_text().splitlines()), 1)

    def test_a_committed_read_retries_when_the_head_appears_meanwhile(self):
        from unittest import mock

        append(self.path, [{"key": "a"}])
        head = self.path.with_name("words.jsonl.head")
        exists, seen = Path.exists, []

        def race(path, *args, **kwargs):
            if path == head and not seen:
                seen.append(True)
                return False
            return exists(path)

        with mock.patch.object(Path, "exists", race):
            self.assertEqual([e["key"] for e in entries(self.path)], ["a"])

    def test_an_append_compares_a_repeated_key_through_a_same_predicate(self):
        append(self.path, [{"key": "a", "text": "v1"}], key=lambda e: e["key"])

        def same(stored, incoming):
            return stored["key"] == incoming["key"]

        self.assertEqual(
            append(self.path, [{"key": "a", "text": "v2"}], key=lambda e: e["key"], same=same),
            (0, 1),
        )
        with self.assertRaises(RewrittenWords):
            append(self.path, [{"key": "a", "text": "v3"}], key=lambda e: e["key"])

    def test_a_ledger_whose_head_is_gone(self):
        append(self.path, [{"key": "a"}])
        self.path.with_name("words.jsonl.head").unlink()
        with self.assertRaises(LedgerFault):
            list(entries(self.path))
        with self.assertRaises(LedgerFault):
            append(self.path, [{"key": "b"}])

    def test_a_writer_that_cannot_get_the_lock_in_time(self):
        import fcntl
        import os
        import time

        from symphron.record import LedgerBusy

        append(self.path, [{"key": "a"}])
        holder = os.open(self.path, os.O_RDONLY)
        try:
            fcntl.flock(holder, fcntl.LOCK_EX)
            started = time.monotonic()
            with self.assertRaises(LedgerBusy):
                append(self.path, [{"key": "b"}], wait=0.3)
            self.assertLess(time.monotonic() - started, 2)
        finally:
            os.close(holder)
        self.assertEqual(verify(self.path), 1)

    def test_a_writer_on_a_ledgers_value_that_cannot_get_the_lock_in_time(self):
        import fcntl
        import os

        from symphron.record import LedgerBusy, Ledgers, ledger_lock

        ledgers = Ledgers(Path(self.folder.name))
        holder = os.open(ledgers, os.O_RDONLY)
        try:
            fcntl.flock(holder, fcntl.LOCK_EX)
            with self.assertRaises(LedgerBusy) as raised:
                with ledger_lock(ledgers, wait=0.1):
                    pass
            self.assertIn(ledgers.folder.name, str(raised.exception))
        finally:
            os.close(holder)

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

    def test_storing_no_new_message_returns_the_ledger_as_it_is(self):
        store_words(self.path, [message(record="rec-1")])
        added, present, held = store_words(self.path, [], with_entries=True)
        self.assertEqual((added, present, [e["message_id"] for e in held]), (0, 0, ["rec-1"]))

    def test_a_message_of_only_spaces_is_stored(self):
        self.assertEqual(store_words(self.path, [message(text="   ", record="rec-1")]), (1, 0))

    def test_storing_words_reads_the_ledger_once(self):
        from unittest import mock

        from symphron.record import record as record_module

        store_words(self.path, [message(record="rec-1")])
        original = record_module.committed_entries
        read = []

        def counted(path, *args, **kwargs):
            read.append(path)
            return original(path, *args, **kwargs)

        with mock.patch.object(record_module, "committed_entries", side_effect=counted):
            store_words(self.path, [message("a second one", record="rec-2")])
        self.assertEqual(len(read), 1)

    def test_words_stored_while_another_writer_appended_chain_after_it(self):
        from unittest import mock

        from symphron.record import record as record_module

        store_words(self.path, [message(record="rec-1")])
        other = {
            "kind": "words",
            "agent": "claude-code",
            "session": "another-session",
            "message_id": "rec-other",
            "timestamp": "2031-01-02T03:04:05.000Z",
            "text": "another writer",
            "sha256": "0" * 64,
        }
        scan = record_module.redact_texts

        def appends_meanwhile(texts, deadline=None):
            append(self.path, [other])
            return scan(texts, deadline)

        with mock.patch.object(record_module, "redact_texts", side_effect=appends_meanwhile):
            self.assertEqual(store_words(self.path, [message(record="rec-2")]), (1, 0))
        self.assertEqual(verify(self.path), 3)
        self.assertEqual(
            [e.get("message_id") for e in entries(self.path)], ["rec-1", "rec-other", "rec-2"]
        )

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
        from symphron.record import StateFault

        with self.assertRaises(StateFault):
            store_words(self.path, [message(sha256="0" * 64)])
        self.assertFalse(self.path.exists())

    def test_a_missing_ledger_with_a_head_naming_a_last_line_is_a_fault(self):
        from symphron.record import record

        record._write_head(self.path, 0, "0" * 64)
        with self.assertRaises(LedgerFault):
            verify(self.path)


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
        self.assertEqual(
            (entry["text"], entry["redacted"]), ("use this token: [已遮:github-pat] for the run", 1)
        )
        self.assertEqual(entry["sha256"], hashlib.sha256(entry["text"].encode()).hexdigest())

    def test_a_text_without_a_secret(self):
        store_words(self.path, [message("keep the old name")])
        entry = next(entries(self.path))
        self.assertEqual((entry["text"], entry["redacted"]), ("keep the old name", 0))

    def test_the_same_message_stored_twice_after_redaction(self):
        batch = [message(f"token {TOKEN}")]
        self.assertEqual(store_words(self.path, batch), (1, 0))
        self.assertEqual(store_words(self.path, batch), (0, 1))

    def test_stored_messages_are_not_scanned_again(self):
        from unittest import mock

        from symphron.record import record

        batch = [message(f"token {TOKEN}"), message("keep the old name", record="rec-2")]
        store_words(self.path, batch)
        with mock.patch.object(record, "redact_texts", wraps=record.redact_texts) as scanned:
            self.assertEqual(
                store_words(self.path, batch + [message("one more", record="rec-3")]), (1, 2)
            )
        # a stored redacted message is matched through its marks and never scanned again
        self.assertEqual(scanned.call_args.args[0], ["one more"])

    def test_several_texts_are_scanned_in_one_run(self):
        from unittest import mock

        from symphron.record import redact

        batch = [
            message(f"token {TOKEN}", record="rec-1"),
            message("keep the old name", record="rec-2"),
        ]
        with mock.patch.object(redact.subprocess, "run", wraps=redact.subprocess.run) as run:
            store_words(self.path, batch)

        self.assertEqual([call.args[0][1] for call in run.call_args_list], ["version", "stdin"])
        stored = {entry["message_id"]: entry for entry in entries(self.path)}
        self.assertEqual(
            (stored["rec-2"]["text"], stored["rec-2"]["redacted"]), ("keep the old name", 0)
        )
        self.assertEqual(
            (stored["rec-1"]["text"], stored["rec-1"]["redacted"]), ("token [已遮:github-pat]", 1)
        )

    def test_batches_follow_the_declared_size(self):
        from unittest import mock

        from symphron.record import redact

        rules = redact._redaction() | {"batch_texts": 2}
        batch = [message(f"text {number}", record=f"rec-{number}") for number in range(5)]
        with (
            mock.patch.object(redact, "_redaction", return_value=rules),
            mock.patch.object(redact.subprocess, "run", wraps=redact.subprocess.run) as run,
        ):
            store_words(self.path, batch)

        self.assertEqual(
            [call.args[0][1] for call in run.call_args_list],
            ["version", "stdin", "stdin", "stdin"],
        )
        self.assertEqual([entry["text"] for entry in entries(self.path)], [m.text for m in batch])

    def test_a_store_stopped_at_its_deadline(self):
        import time

        from symphron.record import Unfinished

        with self.assertRaises(Unfinished) as raised:
            store_words(
                self.path,
                [message(record="rec-1"), message("and keep the tests", record="rec-2")],
                deadline=time.monotonic() - 1,
            )
        self.assertEqual((raised.exception.stored, raised.exception.left), (0, 2))
        self.assertEqual(list(entries(self.path)), [])

    def test_the_scanner_cannot_run(self):
        from unittest import mock

        from symphron.record import RedactionUnavailable, redact

        with mock.patch.object(redact, "_scanner", return_value="/nonexistent/gitleaks"):
            with self.assertRaises(RedactionUnavailable):
                store_words(self.path, [message("keep the old name")])
        self.assertFalse(self.path.exists())


class Carry(unittest.TestCase):
    """Cases from the independent review after the change was carried onto the released base,
    2026-12-08."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "ledger.jsonl"

    def tearDown(self):
        self.folder.cleanup()

    @staticmethod
    def row(text, record="rec-1"):
        from dataclasses import asdict

        return {"kind": "words"} | {
            name: value
            for name, value in asdict(message(text, record=record)).items()
            if value is not None
        }

    def test_a_crash_inside_the_first_append_leaves_a_whole_append(self):
        from symphron.record import record, word_key

        first = record._line(record.GENESIS, self.row("written, head not", record="rec-0"))
        self.path.write_bytes(first)
        record._write_head(self.path, 0, record.GENESIS)  # the head a first append writes first
        self.assertEqual(
            append(self.path, [self.row("this turn", record="rec-1")], key=word_key), (1, 0)
        )
        self.assertEqual([e["text"] for e in entries(self.path)], ["this turn"])
        self.assertEqual(self.path.with_name(self.path.name + ".uncommitted").read_bytes(), first)

    def test_a_fresh_ledger_has_its_head_before_its_first_line(self):
        from symphron.record import record, word_key

        append(self.path, [self.row("one")], key=word_key)
        self.assertTrue(record._head_path(self.path).exists())
        self.assertEqual(record.verify(self.path), 1)

    def test_the_scanner_is_not_started_past_the_deadline(self):
        import time
        from unittest import mock

        from symphron.record import redact

        with mock.patch.object(redact.subprocess, "run") as run:
            stored = redact.redact_texts(["anything"], time.monotonic() - 1)
        self.assertEqual(stored, [])
        run.assert_not_called()

    def test_a_question_holding_a_secret_is_stored_redacted(self):
        from symphron.extraction import QuestionLog, Shown
        from symphron.record import store_questions

        question = Shown(
            agent="claude-code",
            session="sess-invented",
            message_id="rec-q",
            timestamp="2031-01-02T03:01:00.000Z",
            position=0,
            text=f"is this your token {TOKEN}?",
            sha256=hashlib.sha256(f"is this your token {TOKEN}?".encode()).hexdigest(),
            kind="question",
        )
        questions = Path(self.folder.name) / "questions.jsonl"
        store_questions(questions, QuestionLog(questions=[question]))
        stored = list(entries(questions))
        self.assertEqual(
            (stored[0]["text"], stored[0]["redacted"]), ("is this your token [已遮:github-pat]?", 1)
        )
        self.assertEqual(
            stored[0]["sha256"], hashlib.sha256(stored[0]["text"].encode()).hexdigest()
        )

    def test_a_question_stored_without_a_secret_states_no_redaction(self):
        from symphron.extraction import QuestionLog, Shown
        from symphron.record import store_questions

        text = "is this right?"
        question = Shown(
            agent="claude-code",
            session="sess-invented",
            message_id="rec-q",
            timestamp="2031-01-02T03:01:00.000Z",
            position=0,
            text=text,
            sha256=hashlib.sha256(text.encode()).hexdigest(),
            kind="question",
        )
        questions = Path(self.folder.name) / "questions.jsonl"
        self.assertEqual(store_questions(questions, QuestionLog(questions=[question])), (1, 0))
        stored = next(entries(questions))
        self.assertEqual((stored["text"], stored["redacted"]), (text, 0))
        self.assertEqual(store_questions(questions, QuestionLog(questions=[question])), (0, 1))


if __name__ == "__main__":
    unittest.main()
