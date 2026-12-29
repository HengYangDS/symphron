"""One description per ledger decides whether an incoming entry is stored, new or a rewrite."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from symphron.extraction import Message
from symphron.record import (
    EntryKind,
    RewrittenWords,
    append,
    questions_kind,
    rows,
    store_words,
    word_key,
    words_kind,
)
from symphron.record import record as record_module


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def word(message_id="m-1", text="hi", **fields):
    return {
        "kind": "words",
        "agent": "codex",
        "session": "s-1",
        "message_id": message_id,
        "timestamp": "2026-12-19T08:00:00Z",
        "source": "own",
        "text": text,
        "sha256": sha(text),
        "redacted": 0,
    } | fields


class WordsKind(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "words.jsonl"

    def test_an_equal_entry_is_present_and_a_different_one_is_refused(self):
        append(self.path, [word()], kind=words_kind)
        self.assertEqual(append(self.path, [word()], kind=words_kind), (0, 1))
        with self.assertRaises(RewrittenWords):
            append(self.path, [word(text="changed")], kind=words_kind)

    def test_a_redacted_stored_entry_matches_a_plain_incoming_one(self):
        stored = word(text="use [已遮:github-pat] here", redacted=1)
        append(self.path, [stored], kind=words_kind)
        self.assertEqual(
            append(self.path, [word(text="use a secret here")], kind=words_kind), (0, 1)
        )

    def test_a_legacy_form_answer_without_index_matches_one_with_it(self):
        stored = word(
            text="yes",
            control="AskUserQuestion",
            question="Q?",
            agent="claude-code",
        )
        incoming = dict(stored, index=0)
        append(self.path, [stored], kind=words_kind)
        self.assertEqual(append(self.path, [incoming], kind=words_kind), (0, 1))

    def test_a_stored_entry_under_its_completed_items_id_matches_through_the_alias(self):
        stored = word(message_id="done-1", timestamp="2026-12-18T23:59:59Z")
        append(self.path, [stored], kind=words_kind)
        incoming = word(message_id="m-1", timestamp="2026-12-19T08:00:00Z")
        self.assertEqual(append(self.path, [incoming], kind=words_kind, aliases=["done-1"]), (0, 1))

    def test_a_form_answer_sibling_under_a_different_key_is_not_a_rewrite(self):
        first = word(
            text="yes", control="AskUserQuestion", question="Q?", agent="claude-code", index=0
        )
        second = word(
            text="no", control="AskUserQuestion", question="Q?", agent="claude-code", index=1
        )
        append(self.path, [first], kind=words_kind)
        self.assertEqual(append(self.path, [second], kind=words_kind), (1, 0))


class QuestionsKind(unittest.TestCase):
    def test_a_shown_question_twice_is_present_and_a_changed_text_is_refused(self):
        shown = {
            "kind": "question",
            "agent": "codex",
            "session": "s-1",
            "message_id": "q-1",
            "timestamp": "2026-12-19T08:00:00Z",
            "position": 0,
            "text": "Proceed?",
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "questions.jsonl"
            append(path, [shown], kind=questions_kind)
            self.assertEqual(append(path, [shown], kind=questions_kind), (0, 1))
            with self.assertRaises(RewrittenWords):
                append(path, [dict(shown, text="Different?")], kind=questions_kind)


class BatchDuplicates(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "sub" / "words.jsonl"

    def lines(self):
        return self.path.read_text(encoding="utf-8").splitlines() if self.path.exists() else []

    def test_an_equal_repeat_in_one_batch_is_present(self):
        self.assertEqual(append(self.path, [word(), word()], kind=words_kind), (1, 1))
        self.assertEqual(len(self.lines()), 1)

    def test_a_differing_repeat_in_one_batch_is_refused(self):
        with self.assertRaises(RewrittenWords):
            append(self.path, [word(text="a"), word(text="b")], kind=words_kind)
        self.assertEqual(self.lines(), [])

    def test_an_equal_repeat_of_a_question_in_one_batch_is_present(self):
        shown = {
            "kind": "question",
            "agent": "codex",
            "session": "s-1",
            "message_id": "q-1",
            "timestamp": "2026-12-19T08:00:00Z",
            "position": 0,
            "text": "Proceed?",
        }
        path = self.path.with_name("questions.jsonl")
        self.assertEqual(append(path, [shown, shown], kind=questions_kind), (1, 1))

    def test_misused_arguments_are_refused_before_the_ledger_is_touched(self):
        for call in (
            lambda: append(self.path, [word()], kind=words_kind, key=word_key),
            lambda: append(self.path, [word()], kind=words_kind, same=lambda a, b: a == b),
            lambda: append(self.path, [word()], kind=words_kind, aliases=[]),
            lambda: append(self.path, [word()], kind=questions_kind, aliases=["done-1"]),
            lambda: append(self.path, [word()], key=word_key, aliases=["done-1"]),
            lambda: append(self.path, [word()], same=lambda a, b: a == b),
            lambda: append(self.path, [word(), word()], aliases=["a", "b"]),
            lambda: append(
                self.path,
                [word()],
                kind=EntryKind(key=word_key, rules=rows.WORDS_ROW, alias=True),
                aliases=["done-1"],
            ),
            lambda: append(self.path, [word()], lock_held=True, wait=5),
            lambda: append(
                self.path,
                [{"kind": "question", "message_id": "q-1"}],
                kind=words_kind,
                aliases=["done-1"],
            ),
        ):
            with self.subTest(call=call), self.assertRaises(ValueError):
                call()
        self.assertFalse(self.path.parent.exists())

    def test_store_refuses_aliases_for_a_kind_that_does_not_use_them(self):
        with self.assertRaises(ValueError):
            record_module._store(
                self.path,
                [word()],
                kind=EntryKind(key=word_key, rules=rows.WORDS_ROW, alias=True),
                aliases=["done-1"],
                committed=([], 0),
                deadline=None,
            )
        self.assertFalse(self.path.parent.exists())

    def test_store_refuses_aliases_for_an_empty_batch(self):
        with self.assertRaises(ValueError):
            record_module._store(
                self.path,
                [],
                kind=words_kind,
                aliases=["done-1"],
                committed=([], 0),
                deadline=None,
            )
        self.assertFalse(self.path.parent.exists())

    def test_a_later_batch_entry_matches_an_earlier_one_by_alias(self):
        first = word(message_id="done-1", timestamp="2026-12-18T23:59:59Z")
        second = word(message_id="m-1", timestamp="2026-12-19T08:00:00Z")
        self.assertEqual(
            append(self.path, [first, second], kind=words_kind, aliases=[None, "done-1"]),
            (1, 1),
        )

    def test_store_words_settles_a_repeat_in_one_batch(self):
        message = Message(
            source="own",
            text="hi",
            sha256=sha("hi"),
            agent="codex",
            session="s-1",
            message_id="m-1",
            timestamp="2026-12-19T08:00:00Z",
            evidence="invented",
        )
        self.assertEqual(store_words(self.path, [message, message]), (1, 1))

    def test_a_stored_non_words_row_under_the_same_prefix_is_a_rewrite(self):
        other = dict(word(), kind="question")
        append(self.path, [other])
        with self.assertRaises(RewrittenWords):
            append(self.path, [word()], kind=words_kind)


if __name__ == "__main__":
    unittest.main()
