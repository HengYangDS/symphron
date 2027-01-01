"""Regression tests for the tenth audit's extraction findings."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from codex_records import completed, copied, meta, stated, turn
from hermes_store import HermesStore, clarify, response, session
from test_extract_claude_code import SESSION, run_on

from symphron.extraction import (
    UnknownFormat,
    extract_claude_code,
    read_claude_code_questions,
    read_codex,
)


def assistant(uuid, *blocks, role="assistant"):
    return {
        "type": "assistant",
        "uuid": uuid,
        "sessionId": SESSION,
        "timestamp": "2031-01-02T03:04:05.000Z",
        "message": {"role": role, "model": "invented-model", "content": list(blocks)},
    }


class CodexContinuedTurn(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "rollout.jsonl"

    def write(self, records, path=None):
        flat = [r for group in records for r in (group if isinstance(group, list) else [group])]
        with open(path or self.path, "a", encoding="utf-8") as log:
            log.write("".join(json.dumps(r) + "\n" for r in flat))

    def test_a_continued_read_completes_one_message_while_another_still_waits(self):
        self.write([meta(), turn("composer"), stated("One.", "m-1")])
        first = read_codex(self.path)
        self.assertEqual(first.place["awaiting"], {"t-1": [hashlib.sha256(b"One.").hexdigest()]})
        for name, records in {
            "message first": [stated("Two.", "m-2"), completed("Two.", "i-2")],
            "item first": [completed("Two.", "i-2"), stated("Two.", "m-2")],
        }.items():
            with self.subTest(order=name):
                path = self.path.with_name(f"{name.split()[0]}.jsonl")
                path.write_text(self.path.read_text(encoding="utf-8"), encoding="utf-8")
                self.write(records, path)
                second = read_codex(path, first.place)
                self.assertEqual(
                    [(m.text, m.message_id, m.completed_id) for m in second.messages],
                    [("Two.", "m-2", "i-2")],
                )
                self.assertEqual(
                    second.place["awaiting"], {"t-1": [hashlib.sha256(b"One.").hexdigest()]}
                )
                self.assertEqual(second.place["completed"], {})

    def test_an_item_arriving_while_a_message_waits_that_matches_none_stops(self):
        self.write([meta(), turn("composer"), stated("One.", "m-1")])
        first = read_codex(self.path)
        self.write([completed("Two.", "i-9")])
        with self.assertRaises(UnknownFormat) as raised:
            read_codex(self.path, first.place)
        self.assertIn("i-9", str(raised.exception))


class ClaudeRoleUserAssistant(unittest.TestCase):
    def test_an_assistant_record_holding_a_user_role_message_stops_the_run(self):
        record = assistant("a-1", {"type": "text", "text": "Hello?"}, role="user")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(json.dumps(record) + "\n", encoding="utf-8")
            with self.assertRaises(UnknownFormat) as raised:
                extract_claude_code(path)
        self.assertIn("assistant", str(raised.exception))


class ClaudeRepeatedShownRecord(unittest.TestCase):
    def test_a_shown_assistant_record_repeated_with_other_text_stops_the_run(self):
        for texts in (("Hello.", "Goodbye."), ("Which?", "Which? Extra.")):
            with self.subTest(texts=texts):
                with self.assertRaises(UnknownFormat) as raised:
                    run_on([assistant("a-1", {"type": "text", "text": t}) for t in texts])
                self.assertIn("a-1", str(raised.exception))

    def test_a_shown_assistant_record_repeated_with_one_text_is_judged_once(self):
        record = assistant("a-1", {"type": "text", "text": "Which?"})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text((json.dumps(record) + "\n") * 2, encoding="utf-8")
            log = read_claude_code_questions(path)
        self.assertEqual([q.text for q in log.questions], ["Which?"])


class CodexMessageChecks(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "rollout.jsonl"

    def run_on(self, records):
        flat = [r for group in records for r in (group if isinstance(group, list) else [group])]
        self.path.write_text("".join(json.dumps(r) + "\n" for r in flat), encoding="utf-8")
        from symphron.extraction import extract_codex

        return extract_codex(self.path)

    def test_an_injected_message_without_content_parts_or_turn_stops_the_run(self):
        for name, change in {
            "no content parts": lambda r: r["payload"].update(content="not a list"),
            "no turn": lambda r: r["payload"]["internal_chat_message_metadata_passthrough"].update(
                turn_id=None
            ),
        }.items():
            with self.subTest(problem=name):
                record = stated("Injected.", "m-80", kinds=("environments.environment_context",))
                change(record)
                with self.assertRaises(UnknownFormat) as raised:
                    self.run_on([meta(), turn("composer"), record])
                self.assertIn("m-80", str(raised.exception))

    def test_a_copied_message_with_unknown_kinds_or_no_content_parts_stops_the_run(self):
        for name, change in {
            "unknown kinds": lambda r: r["payload"][
                "internal_chat_message_metadata_passthrough"
            ].update(content_item_kinds=["bogus.kind"]),
            "no content parts": lambda r: r["payload"].update(content="not a list"),
        }.items():
            with self.subTest(problem=name):
                record = copied(stated("Said in the parent.", "m-81", "t-1", thread_id="p"))
                change(record)
                with self.assertRaises(UnknownFormat) as raised:
                    self.run_on(
                        [meta(forked_from_id="p"), meta("vscode", "p"), turn("composer"), record]
                    )
                self.assertIn("m-81", str(raised.exception))


class HermesClarifyPositions(HermesStore):
    def test_two_answers_with_one_question_text_stop_the_run(self):
        for answers in (("A1", "A2"), ("A1", "A1")):
            with self.subTest(answers=answers):
                row = {
                    "role": "tool",
                    "tool_name": "clarify",
                    "content": clarify(
                        response("Q?", "answered", answers[0]),
                        response("Q?", "answered", answers[1]),
                    ),
                }
                with self.assertRaises(UnknownFormat) as raised:
                    self.run_on([session()], [row])
                self.assertIn("would be returned twice", str(raised.exception))

    def test_two_answers_to_one_clarify_row_keep_their_positions(self):
        row = {
            "role": "tool",
            "tool_name": "clarify",
            "content": clarify(
                response("Ship it?", "answered", "Yes."),
                response("Ship it on Friday?", "answered", "No."),
            ),
        }
        result = self.run_on([session()], [row])
        self.assertEqual([m.index for m in result.messages], [0, 1])


class HermesLeftOutUserRows(HermesStore):
    def test_a_hidden_row_with_unreadable_structured_content_stops(self):
        row = {"content": "\u0000json:not json", "display_kind": "hidden"}
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([session()], [row])
        self.assertIn("uid-1", str(raised.exception))

    def test_an_observed_steer_without_its_wrapper_stops(self):
        row = {"content": "Not wrapped.", "display_kind": "steer", "observed": 1}
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([session()], [row])
        self.assertIn("uid-1", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
