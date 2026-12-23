"""The question log of a Claude Code session record, on invented records only."""

import json
import tempfile
import unittest
from pathlib import Path

from symphron.extraction import UnknownFormat, read_claude_code, read_claude_code_questions

SESSION = "11111111-2222-3333-4444-555555555555"


def assistant(uuid, *blocks, **extra):
    return {
        "type": "assistant",
        "uuid": uuid,
        "sessionId": SESSION,
        "timestamp": "2031-01-02T03:04:05.000Z",
        "message": {"role": "assistant", "model": "invented-model", "content": list(blocks)},
    } | extra


def text(value):
    return {"type": "text", "text": value}


def tool(name, tool_input, tool_id="toolu_1"):
    return {"type": "tool_use", "id": tool_id, "name": name, "input": tool_input}


def tool_result(uuid, *tool_use_ids, refused=False):
    block = {"type": "tool_result"}
    if refused:
        block |= {
            "is_error": True,
            "content": "<tool_use_error>InputValidationError: header</tool_use_error>",
        }
    return {
        "type": "user",
        "uuid": uuid,
        "sessionId": SESSION,
        "timestamp": "2031-01-02T03:04:06.000Z",
        "message": {
            "role": "user",
            "content": [block | {"tool_use_id": tool_use_id} for tool_use_id in tool_use_ids],
        },
    }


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
        form = {
            "questions": [
                {"question": "Keep the name? [D-14 v2]", "header": "Name", "options": []},
                {"question": "Write it in capitals?", "header": "Case", "options": []},
            ]
        }
        log = self.read(assistant("a-1", tool("AskUserQuestion", form)))
        self.assertEqual(
            [(q.kind, q.control, q.position, q.text) for q in log.questions],
            [
                ("question", "AskUserQuestion", 0, "Keep the name? [D-14 v2]"),
                ("question", "AskUserQuestion", 1, "Write it in capitals?"),
            ],
        )
        self.assertEqual((log.questions[0].entry, log.questions[0].version), ("D-14", 2))
        self.assertEqual(log.counts["unmarked questions"], 1)

    def test_a_question_with_buttons(self):
        log = self.read(
            assistant(
                "a-1",
                tool(
                    "mcp__ccd_turn__wrap_up",
                    {
                        "recap": "Done.",
                        "ask": "Rename it? [D-14 v3]",
                        "actions": [{"label": "Yes"}],
                    },
                ),
            )
        )
        self.assertEqual(
            [(q.kind, q.control, q.text, q.entry, q.version) for q in log.questions],
            [("question", "mcp__ccd_turn__wrap_up", "Rename it? [D-14 v3]", "D-14", 3)],
        )

    def test_buttons_without_a_question(self):
        log = self.read(assistant("a-1", tool("mcp__ccd_turn__wrap_up", {"recap": "Done."})))
        self.assertEqual(log.questions, [])

    def test_a_marked_restatement(self):
        log = self.read(assistant("a-1", text("我这样理解：先查同名公司再给名字。[C-19 v4]")))
        self.assertEqual(
            [(q.kind, q.entry, q.version) for q in log.questions], [("restatement", "C-19", 4)]
        )
        self.assertEqual(log.unmarked_restatements, [])

    def test_two_markers_in_one_text(self):
        log = self.read(
            assistant("a-1", text("我这样理解：一。[G-1 v2]\n我这样理解：二。[G-2 v1]"))
        )
        self.assertEqual([(q.entry, q.version) for q in log.questions], [("G-1", 2), ("G-2", 1)])

    def test_a_restatement_phrase_without_a_marker(self):
        log = self.read(assistant("a-1", text("我这样理解：先查同名公司再给名字。")))
        self.assertEqual([(q.kind, q.entry) for q in log.questions], [("restatement", None)])
        self.assertEqual(
            [(place.message_id, place.position) for place in log.unmarked_restatements],
            [("a-1", 0)],
        )

    def test_a_question_in_the_reply_text(self):
        log = self.read(assistant("a-1", text("Shall I rename it now? [D-14 v4]")))
        self.assertEqual(
            [(q.kind, q.entry, q.version, q.control) for q in log.questions],
            [("question", "D-14", 4, None)],
        )

    def test_an_unmarked_question_in_the_reply_text(self):
        log = self.read(assistant("a-1", text("The build passed.\n\nShall I publish it?")))
        self.assertEqual(
            [(q.kind, q.text, q.entry) for q in log.questions],
            [("question", "Shall I publish it?", None)],
        )
        self.assertEqual(log.counts["unmarked questions"], 1)

    def test_each_restatement_in_one_text_is_bound_on_its_own(self):
        log = self.read(assistant("a-1", text("I read this as A. [D-1 v1]\nI read this as B.")))
        self.assertEqual(
            [(q.text, q.entry) for q in log.questions],
            [("I read this as A. [D-1 v1]", "D-1"), ("I read this as B.", None)],
        )
        self.assertEqual(len(log.unmarked_restatements), 1)

    def test_two_versions_named_in_one_question_is_ambiguous(self):
        form = {"questions": [{"question": "Compare [D-1 v1] with [D-1 v2] and approve v2?"}]}
        log = self.read(assistant("a-1", tool("AskUserQuestion", form)))
        self.assertEqual([(q.entry, q.version) for q in log.questions], [(None, None)])
        self.assertEqual(log.counts["ambiguous markers"], 1)

    def test_a_control_call_refused_before_it_was_shown(self):
        form = {"questions": [{"question": "Keep it?", "header": 42}]}
        refused = {
            "type": "user",
            "uuid": "u-1",
            "sessionId": SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "message": {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "toolu_1",
                        "is_error": True,
                        "content": "<tool_use_error>InputValidationError: header</tool_use_error>",
                    }
                ],
            },
        }
        log = self.read(assistant("a-1", tool("AskUserQuestion", form)), refused)
        self.assertEqual(log.questions, [])
        self.assertEqual(log.counts["refused before shown"], 1)

    def continued(self, *records):
        """The questions each line logs when the record is read on from where the last read
        stopped, as the hook reads it, so an assistant record waits in the cursor."""
        logged, cursor = [], None
        self.path.write_text("", encoding="utf-8")
        for record in records:
            with self.path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(record) + "\n")
            found = read_claude_code(self.path, cursor)
            logged.append([(q.text, q.position) for q in found.questions])
            cursor = found.cursor
        return logged

    def test_a_record_waits_for_every_control_call_it_asked(self):
        form = {"questions": [{"question": "Keep it?", "header": "Scope"}]}
        asked = assistant(
            "a-1",
            tool("AskUserQuestion", form, tool_id="toolu_1"),
            tool("AskUserQuestion", form, tool_id="toolu_2"),
        )
        logged = self.continued(asked, tool_result("u-1", "toolu_1"), tool_result("u-2", "toolu_2"))
        self.assertEqual(logged, [[], [], [("Keep it?", 0), ("Keep it?", 1)]])

    def test_one_refused_call_does_not_release_a_record_still_waiting(self):
        form = {"questions": [{"question": "Keep it?", "header": "Scope"}]}
        asked = assistant(
            "a-1",
            tool("AskUserQuestion", form, tool_id="toolu_1"),
            tool("AskUserQuestion", form, tool_id="toolu_2"),
        )
        refused, answered = (
            tool_result("u-1", "toolu_1", refused=True),
            tool_result("u-2", "toolu_2"),
        )
        self.assertEqual(self.continued(asked, refused, answered), [[], [], [("Keep it?", 0)]])
        self.assertEqual(self.read(asked, refused, answered).counts["refused before shown"], 1)

    def test_questions_that_are_not_a_list_stop_the_run(self):
        with self.assertRaises(UnknownFormat):
            self.read(assistant("a-1", tool("AskUserQuestion", {"questions": False})))

    def test_a_button_question_that_is_not_text_stops_the_run(self):
        with self.assertRaises(UnknownFormat):
            self.read(
                assistant("a-1", tool("mcp__ccd_turn__wrap_up", {"recap": "Done.", "ask": 0}))
            )

    def test_a_plain_reply_is_not_logged(self):
        log = self.read(assistant("a-1", text("The tests pass.")))
        self.assertEqual(log.questions, [])

    def test_a_run_of_question_marks_is_one_question(self):
        log = self.read(assistant("a-1", text("Ship it??")))

        self.assertEqual(
            [(q.kind, q.text, q.entry) for q in log.questions],
            [("question", "Ship it??", None)],
        )
        self.assertEqual(log.counts["unmarked questions"], 1)

    def test_a_run_of_question_marks_keeps_the_marker_that_follows(self):
        log = self.read(assistant("a-1", text("Ship it?? [D-1 v2]")))

        self.assertEqual(
            [(q.kind, q.text, q.entry, q.version) for q in log.questions],
            [("question", "Ship it?? [D-1 v2]", "D-1", 2)],
        )

    def test_a_redacted_thinking_block_is_not_shown(self):
        log = self.read(
            assistant("a-1", {"type": "redacted_thinking", "data": "x"}, text("The tests pass."))
        )
        self.assertEqual(log.questions, [])

    def test_what_the_person_did_not_see(self):
        log = self.read(
            assistant(
                "a-1", {"type": "thinking", "thinking": "我这样理解：x [D-1 v1]", "signature": "s"}
            ),
            assistant("a-2", tool("Bash", {"command": "echo '我这样理解：x [D-1 v1]'"})),
            assistant("a-3", text("我这样理解：x [D-1 v1]"), isSidechain=True),
            assistant("a-4", text("我这样理解：x [D-1 v1]"), isApiErrorMessage=True),
            {
                **assistant("a-5", text("我这样理解：x [D-1 v1]")),
                "message": {
                    "role": "assistant",
                    "model": "<synthetic>",
                    "content": [text("我这样理解：x [D-1 v1]")],
                },
            },
            {
                "type": "user",
                "uuid": "u-1",
                "sessionId": SESSION,
                "timestamp": "2031-01-02T03:04:05.000Z",
                "message": {"role": "user", "content": "我这样理解：x [D-1 v1]"},
            },
        )
        self.assertEqual(log.questions, [])

    def test_a_block_type_the_criteria_do_not_know(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.read(assistant("a-1", {"type": "hologram", "data": "x"}))
        self.assertIn("hologram", str(raised.exception))

    def test_a_record_stated_again_is_logged_once(self):
        record = assistant("a-1", text("我这样理解：x [D-1 v1]"))
        blocks = [dict(reversed(block.items())) for block in record["message"]["content"]]
        again = {
            "slug": "a-field-of-the-client",
            "message": record["message"] | {"content": blocks},
        }
        log = self.read(record, record | again)
        self.assertEqual(len(log.questions), 1)
        self.assertEqual(log.counts["stated again"], 1)

    def test_a_record_stated_again_with_another_content_stops_the_run(self):
        first, other = (assistant("a-1", text(f"我这样理解：{x} [D-1 v1]")) for x in "xy")
        with self.assertRaises(UnknownFormat) as raised:
            self.read(first, other | {"timestamp": first["timestamp"]})
        self.assertIn("twice", str(raised.exception))

    def test_a_restatement_body_that_contains_a_phrase_is_logged_whole(self):
        log = self.read(assistant("a-1", text("我这样理解：We say 我这样理解 every day.")))
        self.assertEqual(
            [(q.kind, q.text) for q in log.questions],
            [("restatement", "我这样理解：We say 我这样理解 every day.")],
        )

    def test_a_restatement_body_keeps_a_question_mark_and_what_follows(self):
        log = self.read(
            assistant("a-1", text("I read this as: Should we keep the old name? Yes, until 2.0."))
        )
        self.assertEqual(
            [(q.kind, q.text) for q in log.questions],
            [("restatement", "I read this as: Should we keep the old name? Yes, until 2.0.")],
        )

    def test_a_marker_inside_a_restatement_body_does_not_name_it(self):
        log = self.read(
            assistant("a-1", text("I read this as: A restatement names [D-1 v1] at its end."))
        )
        self.assertEqual(
            [(q.kind, q.entry, q.version) for q in log.questions],
            [("restatement", None, None)],
        )
        self.assertEqual(len(log.unmarked_restatements), 1)

    def test_a_marker_right_after_the_restatement_phrase_names_it(self):
        log = self.read(assistant("a-1", text("我这样理解：[C-19 v4] 先查同名公司再给名字。")))
        self.assertEqual(
            [(q.kind, q.entry, q.version) for q in log.questions], [("restatement", "C-19", 4)]
        )

    def test_a_question_before_a_restatement_on_one_line_stays_a_question(self):
        log = self.read(assistant("a-1", text("Shall I rename it? I read this as: Keep it.")))
        self.assertEqual(
            [(q.kind, q.text) for q in log.questions],
            [("question", "Shall I rename it?"), ("restatement", "I read this as: Keep it.")],
        )

    def test_what_an_entry_keeps(self):
        log = self.read(assistant("a-1", text("我这样理解：x [D-1 v1]")))
        entry = log.questions[0].entry_for_ledger()
        for name in (
            "kind",
            "agent",
            "session",
            "message_id",
            "timestamp",
            "position",
            "text",
            "sha256",
            "entry",
            "version",
        ):
            self.assertIn(name, entry, name)
        self.assertEqual(entry["kind"], "restatement")


if __name__ == "__main__":
    unittest.main()
