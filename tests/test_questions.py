"""The question log of a Claude Code session record, on invented records only."""

import json
import tempfile
import unittest
from pathlib import Path

from symphron.extract import UnknownFormat
from symphron.questions import read_claude_code_questions

SESSION = "11111111-2222-3333-4444-555555555555"


def assistant(uuid, *blocks, **extra):
    return {"type": "assistant", "uuid": uuid, "sessionId": SESSION, "timestamp": "2031-01-02T03:04:05.000Z",
            "message": {"role": "assistant", "model": "invented-model", "content": list(blocks)}} | extra


def text(value):
    return {"type": "text", "text": value}


def tool(name, tool_input, tool_id="toolu_1"):
    return {"type": "tool_use", "id": tool_id, "name": name, "input": tool_input}


class QuestionLog(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "session.jsonl"

    def tearDown(self):
        self.folder.cleanup()

    def read(self, *records):
        self.path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        return read_claude_code_questions(self.path)

    def test_a_question_asked_through_a_form(self):
        form = {"questions": [{"question": "Keep the name? [D-14 v2]", "header": "Name", "options": []},
                              {"question": "Write it in capitals?", "header": "Case", "options": []}]}
        log = self.read(assistant("a-1", tool("AskUserQuestion", form)))
        self.assertEqual([(q.kind, q.control, q.position, q.text) for q in log.questions],
                         [("question", "AskUserQuestion", 0, "Keep the name? [D-14 v2]"), ("question", "AskUserQuestion", 1, "Write it in capitals?")])
        self.assertEqual((log.questions[0].entry, log.questions[0].version), ("D-14", 2))
        self.assertEqual(log.counts["unmarked questions"], 1)

    def test_a_question_with_buttons(self):
        log = self.read(assistant("a-1", tool("mcp__ccd_turn__wrap_up", {"recap": "Done.", "ask": "Rename it? [D-14 v3]", "actions": [{"label": "Yes"}]})))
        self.assertEqual([(q.kind, q.control, q.text, q.entry, q.version) for q in log.questions],
                         [("question", "mcp__ccd_turn__wrap_up", "Rename it? [D-14 v3]", "D-14", 3)])

    def test_buttons_without_a_question(self):
        log = self.read(assistant("a-1", tool("mcp__ccd_turn__wrap_up", {"recap": "Done."})))
        self.assertEqual(log.questions, [])

    def test_a_marked_restatement(self):
        log = self.read(assistant("a-1", text("我这样理解：先查同名公司再给名字。[C-19 v4]")))
        self.assertEqual([(q.kind, q.entry, q.version) for q in log.questions], [("restatement", "C-19", 4)])
        self.assertEqual(log.unmarked_restatements, [])

    def test_two_markers_in_one_text(self):
        log = self.read(assistant("a-1", text("我这样理解：一。[G-1 v2] 我这样理解：二。[G-2 v1]")))
        self.assertEqual([(q.entry, q.version) for q in log.questions], [("G-1", 2), ("G-2", 1)])

    def test_a_restatement_phrase_without_a_marker(self):
        log = self.read(assistant("a-1", text("我这样理解：先查同名公司再给名字。")))
        self.assertEqual([(q.kind, q.entry) for q in log.questions], [("restatement", None)])
        self.assertEqual([(place.message_id, place.position) for place in log.unmarked_restatements], [("a-1", 0)])

    def test_a_plain_reply_is_not_logged(self):
        log = self.read(assistant("a-1", text("The tests pass.")))
        self.assertEqual(log.questions, [])

    def test_what_the_person_did_not_see(self):
        log = self.read(
            assistant("a-1", {"type": "thinking", "thinking": "我这样理解：x [D-1 v1]", "signature": "s"}),
            assistant("a-2", tool("Bash", {"command": "echo '我这样理解：x [D-1 v1]'"})),
            assistant("a-3", text("我这样理解：x [D-1 v1]"), isSidechain=True),
            assistant("a-4", text("我这样理解：x [D-1 v1]"), isApiErrorMessage=True),
            {**assistant("a-5", text("我这样理解：x [D-1 v1]")), "message": {"role": "assistant", "model": "<synthetic>", "content": [text("我这样理解：x [D-1 v1]")]}},
            {"type": "user", "uuid": "u-1", "sessionId": SESSION, "timestamp": "2031-01-02T03:04:05.000Z", "message": {"role": "user", "content": "我这样理解：x [D-1 v1]"}},
        )
        self.assertEqual(log.questions, [])

    def test_a_block_type_the_criteria_do_not_know(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.read(assistant("a-1", {"type": "hologram", "data": "x"}))
        self.assertIn("hologram", str(raised.exception))

    def test_a_record_that_appears_twice_stops_the_run(self):
        record = assistant("a-1", text("我这样理解：x [D-1 v1]"))
        with self.assertRaises(UnknownFormat) as raised:
            self.read(record, record)
        self.assertIn("twice", str(raised.exception))

    def test_what_an_entry_keeps(self):
        log = self.read(assistant("a-1", text("我这样理解：x [D-1 v1]")))
        entry = log.questions[0].entry_for_ledger()
        for name in ("kind", "agent", "session", "message_id", "timestamp", "position", "text", "sha256", "entry", "version"):
            self.assertIn(name, entry, name)
        self.assertEqual(entry["kind"], "restatement")


if __name__ == "__main__":
    unittest.main()
