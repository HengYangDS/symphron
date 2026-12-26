"""Extraction and question-log edge cases the third audit found."""

import json
import tempfile
import unittest
from pathlib import Path

import test_extract_claude_code as claude_code
from codex_records import CodexCase, completed, meta, stated, turn
from hermes_store import HermesStore, session

from symphron.extraction import UnknownFormat, read_claude_code, read_codex

SESSION = claude_code.SESSION
WRAP = {
    "type": "tool_use",
    "id": "toolu_1",
    "name": "mcp__ccd_turn__wrap_up",
    "input": {"recap": "Done.", "ask": "Delete?", "actions": [{"label": "Yes"}, {"label": "No"}]},
}


def assistant(uuid, blocks, **extra):
    return {
        "type": "assistant",
        "uuid": uuid,
        "sessionId": SESSION,
        "timestamp": "2031-01-02T03:04:05.000Z",
        "message": {"role": "assistant", "model": "invented-model", "content": blocks},
        **extra,
    }


class UnshownAssistant(unittest.TestCase):
    def test_a_sidechain_control_offer_does_not_make_the_answer_a_control_reply(self):
        offer = assistant("a-1", [WRAP], isSidechain=True)
        result = claude_code.run_on([offer, claude_code.user("Yes", "u-1")])
        self.assertNotEqual(result.messages[0].source, "control")

    def test_a_synthetic_model_control_offer_does_not_make_the_answer_a_control_reply(self):
        offer = assistant("a-1", [WRAP])
        offer["message"]["model"] = "<synthetic>"
        result = claude_code.run_on([offer, claude_code.user("Yes", "u-1")])
        self.assertNotEqual(result.messages[0].source, "control")


class VersionCounting(unittest.TestCase):
    def test_an_unchecked_version_on_a_user_record_is_counted(self):
        record = claude_code.user("Hi", "u-1", version="9.9.9")
        result = claude_code.run_on([record])
        self.assertEqual(result.counts.get("unchecked_version", 0), 1)

    def test_a_record_without_a_version_is_not_counted(self):
        system = {
            "type": "system",
            "uuid": "s-1",
            "sessionId": SESSION,
            "timestamp": "2031-01-02T03:04:00.000Z",
        }
        result = claude_code.run_on([system])
        self.assertEqual(result.counts.get("unchecked_version", 0), 0)


class OriginShape(unittest.TestCase):
    def test_an_origin_that_is_not_an_object_stops(self):
        with self.assertRaises(UnknownFormat):
            claude_code.run_on([claude_code.user("Hi", "u-1", origin="human")])


class QuestionsAcrossReads(unittest.TestCase):
    def test_a_plain_question_written_again_after_a_read_is_not_logged_again(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            record = assistant("a-1", [{"type": "text", "text": "Which layout?"}])
            path.write_text(json.dumps(record) + "\n", encoding="utf-8")
            first = read_claude_code(path)
            with path.open("a", encoding="utf-8") as log:
                log.write(json.dumps(record) + "\n")
            second = read_claude_code(path, first.cursor)
        self.assertEqual(len(first.questions), 1)
        self.assertEqual(second.questions, [])


class FormRewrittenWithNewAnswers(unittest.TestCase):
    def test_a_form_record_rewritten_with_changed_answers_is_not_taken_as_written_again(self):
        from symphron.extraction import Extraction
        from symphron.extraction import extract as extract_module

        question = "Which layout?"
        asking = claude_code.assistant_tool_use(
            "AskUserQuestion", "t-1", {"questions": [{"question": question}]}
        )

        def answered(text):
            return claude_code.user(
                [{"type": "tool_result", "tool_use_id": "t-1", "content": "ok"}],
                "u-5",
                toolUseResult={"answers": {question: text}},
            )

        result = Extraction()
        words = extract_module.ClaudeCodeWords(result)
        for record in (asking, answered("Landscape"), answered("Portrait")):
            words.feed(record)
        self.assertEqual([m.text for m in result.messages], ["Landscape"])
        self.assertNotIn("written again", result.left_out)
        self.assertEqual(result.left_out, {"answers whose question is not in this record": 1})


class EmptyPromptContent(unittest.TestCase):
    def test_a_user_record_with_an_empty_content_list_does_not_end_a_held_question(self):
        asked = assistant(
            "a-1",
            [
                {
                    "type": "tool_use",
                    "id": "toolu_1",
                    "name": "mcp__ccd_turn__wrap_up",
                    "input": {
                        "recap": "Done.",
                        "ask": "Rename it?",
                        "actions": [{"label": "Yes"}],
                    },
                }
            ],
        )
        empty = {
            "type": "user",
            "uuid": "u-1",
            "sessionId": SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "message": {"role": "user", "content": []},
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(json.dumps(asked) + "\n", encoding="utf-8")
            first = read_claude_code(path)
            with path.open("a", encoding="utf-8") as log:
                log.write(json.dumps(empty) + "\n")
            second = read_claude_code(path, first.cursor)
        self.assertEqual([q.text for q in first.questions], [])
        self.assertEqual([q.text for q in second.questions], [])


class CodexEdges(CodexCase):
    def test_a_later_goal_message_says_it_was_not_the_first_of_its_turn(self):
        first = stated("One.", "m-i-1")
        goal = stated("Goal.", "m-i-2", kinds=("user.goal",))
        result = self.run_on([meta(), turn("composer"), first, goal])
        goal_message = next(m for m in result.messages if "Goal." in m.text)
        self.assertIn("not the first message of its turn", goal_message.evidence)

    def test_an_id_shared_with_a_completed_item_in_an_earlier_read_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rollout.jsonl"
            with open(path, "w", encoding="utf-8") as log:
                for record in (meta(), turn("composer"), completed("One.", "x-1")):
                    log.write(json.dumps(record) + "\n")
            first = read_codex(path)
            with open(path, "a", encoding="utf-8") as log:
                log.write(json.dumps(stated("Two.", "x-1")) + "\n")
            with self.assertRaises(UnknownFormat):
                read_codex(path, first.place)


class HermesEdges(HermesStore):
    def test_a_text_part_whose_text_is_not_a_string_is_counted_as_not_text(self):
        content = "\u0000json:" + json.dumps(
            [{"type": "text", "text": "hello"}, {"type": "text", "text": 42}]
        )
        result = self.run_on([session()], [{"content": content}])
        self.assertEqual(len(result.messages), 1)
        self.assertIn("not text", result.messages[0].evidence)

    def test_a_control_row_without_responses_counts_nothing(self):
        message = {
            "content": json.dumps({"outcome": "timed_out"}),
            "role": "tool",
            "tool_name": "clarify",
        }
        result = self.run_on([session()], [message])
        self.assertEqual(result.messages, [])

    def test_a_delegated_row_without_a_message_uid_stops(self):
        message = {"content": "Delegated.", "message_uid": None}
        sessions = [session(delegated=1)]
        with self.assertRaises(UnknownFormat):
            self.run_on(sessions, [message])


if __name__ == "__main__":
    unittest.main()
