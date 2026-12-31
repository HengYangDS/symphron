"""Regression tests for the ninth audit's extraction findings."""

import json
import tempfile
import unittest
from pathlib import Path

from test_extract_claude_code import SESSION, user
from test_extraction_review_edges import asked

from symphron.extraction import UnknownFormat, extract_claude_code, read_claude_code_questions


def assistant(uuid, *blocks, **extra):
    record = {
        "type": "assistant",
        "uuid": uuid,
        "sessionId": SESSION,
        "timestamp": "2031-01-02T03:04:05.000Z",
        "message": {"role": "assistant", "model": "invented-model", "content": list(blocks)},
    }
    record.update(extra)
    return record


def tool_result(uuid="u-1", tool_id="toolu_1", content="x", **extra):
    return user(
        [{"type": "tool_result", "tool_use_id": tool_id, "content": content}],
        uuid,
        **extra,
    )


class JudgedBeforeLeavingOut(unittest.TestCase):
    def run_on(self, *rows):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                encoding="utf-8",
            )
            return extract_claude_code(path)

    def test_a_tool_result_and_a_typed_record_with_one_id_and_time_stop_the_read(self):
        result = tool_result()
        typed = user("Hello.", "u-1", origin={"kind": "human"})
        for name, rows in {
            "tool result first": (result, typed),
            "typed first": (typed, result),
        }.items():
            with self.subTest(order=name):
                with self.assertRaises(UnknownFormat) as raised:
                    self.run_on(*rows)
                self.assertIn("u-1", str(raised.exception))

    def test_a_sidechain_and_a_typed_record_with_one_id_and_time_stop_the_read(self):
        hidden = user("Hidden.", "u-1", origin={"kind": "human"}, isSidechain=True)
        shown = user("Shown.", "u-1", origin={"kind": "human"})
        for name, rows in {"hidden first": (hidden, shown), "shown first": (shown, hidden)}.items():
            with self.subTest(order=name):
                with self.assertRaises(UnknownFormat) as raised:
                    self.run_on(*rows)
                self.assertIn("u-1", str(raised.exception))

    def test_two_sidechain_records_with_one_id_and_time_count_once(self):
        hidden = user("Hidden.", "u-1", origin={"kind": "human"}, isSidechain=True)
        found = self.run_on(hidden, hidden)
        self.assertEqual(found.left_out, {"a sub-agent thread": 1, "written again": 1})

    def test_a_tool_result_record_written_twice_is_judged_once(self):
        result = tool_result()
        found = self.run_on(result, result)
        self.assertEqual(found.left_out, {"tool result": 1, "written again": 1})

    def test_a_contradicted_record_written_twice_is_counted_once(self):
        record = user("Hello.", "u-1", origin={"kind": "human"}, promptSource="system")
        found = self.run_on(record, record)
        self.assertEqual(found.counts["contradictions"], 1)
        self.assertEqual(found.left_out, {"written again": 1})

    def test_an_unshown_assistant_record_written_twice_is_judged_once(self):
        hidden = assistant("a-1", {"type": "text", "text": "Hidden."}, isSidechain=True)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in (hidden, hidden)),
                encoding="utf-8",
            )
            found = extract_claude_code(path)
            log = read_claude_code_questions(path)
        self.assertEqual(found.left_out, {"written again": 1})
        self.assertEqual(log.counts["not shown"], 1)

    def test_an_unshown_assistant_record_with_other_content_stops_the_read(self):
        first = assistant("a-1", {"type": "text", "text": "One."}, isSidechain=True)
        second = assistant("a-1", {"type": "text", "text": "Two."}, isSidechain=True)
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on(first, second)
        self.assertIn("a-1", str(raised.exception))

    def test_a_form_returned_with_no_answer_written_twice_is_judged_once(self):
        dismissed = tool_result("u-1", "toolu_1", "x")
        found = self.run_on(asked(), dismissed, dismissed)
        self.assertEqual(found.left_out, {"form returned with no answer": 1, "written again": 1})


class FormAnswerReasons(unittest.TestCase):
    def run_on(self, *rows):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                encoding="utf-8",
            )
            return extract_claude_code(path)

    def test_an_answer_to_a_question_the_form_did_not_ask_is_named_after_its_own_reason(self):
        answer = user(
            [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"}],
            "u-2",
            toolUseResult={"answers": {"Q2": "x"}},
            origin={"kind": "human"},
        )
        found = self.run_on(asked(), answer)
        self.assertEqual(found.messages, [])
        self.assertEqual(found.left_out, {"answers whose question is not in this record": 1})


class UnknownBlockTypes(unittest.TestCase):
    def test_an_unknown_block_type_beside_a_block_without_a_type_names_it(self):
        record = assistant("a-1", {"type": "hologram"}, {"text": "x"})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
            with self.assertRaises(UnknownFormat) as raised:
                extract_claude_code(path)
        self.assertIn("hologram", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
