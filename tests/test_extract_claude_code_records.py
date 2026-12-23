"""How a Claude Code session record is read and where it stops, on invented records only."""

import json
import tempfile
import unittest
from pathlib import Path

from test_extract_claude_code import SESSION, assistant_tool_use, run_on, user

from symphron.extraction import UnknownFormat, extract_claude_code


class ExtractClaudeCodeRecords(unittest.TestCase):
    run_on = staticmethod(run_on)

    def test_content_that_is_neither_text_nor_a_list_of_blocks_stops_the_run(self):
        for content in (None, {"text": "Typed?"}, ["a bare string"], 7):
            with self.assertRaises(UnknownFormat) as raised:
                self.run_on([user(content, "n-3", origin={"kind": "human"})])

            self.assertIn("n-3", str(raised.exception))

    def test_block_that_is_not_text_is_named_beside_the_text(self):
        content = [
            {"type": "image", "source": {"type": "base64", "data": "x"}},
            {"type": "text", "text": "See this."},
        ]
        result = self.run_on([user(content, "n-10", origin={"kind": "human"})])

        self.assertEqual(
            [(m.text, m.evidence) for m in result.messages],
            [("See this.", "origin.kind=human; 1 content block(s) that are not text")],
        )

    def test_message_whose_record_states_no_time_stops_the_run(self):
        for timestamp in (None, "", [], 7):
            with self.assertRaises(UnknownFormat) as raised:
                self.run_on(
                    [
                        user(
                            "When was this said?",
                            "n-17",
                            origin={"kind": "human"},
                            timestamp=timestamp,
                        )
                    ]
                )

            self.assertIn("n-17", str(raised.exception))

    def test_a_record_stated_again_is_taken_once(self):
        record = user("Once.", "n-12", origin={"kind": "human"})
        again = record | {"slug": "a-field-of-the-client"}
        after = user("After it.", "n-13", origin={"kind": "human"})

        result = self.run_on([record, again, after])

        self.assertEqual([m.text for m in result.messages], ["Once.", "After it."])
        self.assertEqual(result.left_out, {"stated again": 1})

    def test_an_answer_stated_again_without_the_offer_before_it_is_taken_once(self):
        asks = {"ask": "Go?", "actions": [{"label": "Yes"}]}
        offer = assistant_tool_use("mcp__ccd_turn__wrap_up", "t-1", asks)
        answer = user("Yes", "n-15", origin={"kind": "human"})
        real = user("Yes", "n-16", origin={"kind": "human"})

        result = self.run_on([offer, answer, answer, offer | {"uuid": "a-2"}, answer, real])

        self.assertEqual(
            [(m.message_id, m.source) for m in result.messages],
            [("n-15", "control"), ("n-16", "control")],
        )
        self.assertEqual(result.left_out, {"stated again": 2})

    def test_a_history_written_again_opens_no_offer_and_no_form(self):
        asks = {
            "ask": "Delete the old branches now?",
            "actions": [{"label": "Yes"}, {"label": "No"}],
        }
        offer = assistant_tool_use("mcp__ccd_turn__wrap_up", "t-1", asks)
        refused = user("No", "n-15", origin={"kind": "human"})
        later = user("Yes", "n-16", origin={"kind": "human"})

        result = self.run_on([offer, refused, offer, refused, later])

        self.assertEqual(
            [(m.text, m.source) for m in result.messages], [("No", "control"), ("Yes", "own")]
        )

    def test_a_form_answer_is_compared_with_its_answers(self):
        ask = assistant_tool_use("AskUserQuestion", "t-1", {"questions": [{"question": "Which?"}]})
        told = [{"type": "tool_result", "tool_use_id": "t-1", "content": "answered"}]
        first, other = (
            user(told, "n-17", toolUseResult={"answers": {"Which?": x}}) for x in ("One.", "Two.")
        )
        result = self.run_on([ask, first, ask, first])
        self.assertEqual([m.text for m in result.messages], ["One."])
        with self.assertRaises(UnknownFormat):
            self.run_on([ask, first, ask, other, ask | {"uuid": "a-2"}, other])
        # a copy whose question is not there yet does not hide the one that has it
        result = self.run_on([first, ask, first])
        self.assertEqual([m.text for m in result.messages], ["One."])

    def test_a_record_stated_again_with_another_text_or_source_stops_the_run(self):
        record = user("Once.", "n-12", origin={"kind": "human"})
        for other in (user("Twice.", "n-12", origin={"kind": "human"}), user("Once.", "n-12")):
            with self.subTest(other=other), self.assertRaises(UnknownFormat) as raised:
                self.run_on([record, other | {"timestamp": record["timestamp"]}])

            self.assertIn("n-12", str(raised.exception))

    def test_line_separator_inside_a_record_does_not_split_it(self):
        result = self.run_on(
            [user("Line one\u2028line two\u2029and \x85 three.", "n-14", origin={"kind": "human"})]
        )

        self.assertEqual(
            [m.text for m in result.messages], ["Line one\u2028line two\u2029and \x85 three."]
        )
        self.assertEqual(result.unreadable_lines, 0)

    def test_line_that_cannot_be_decoded_or_parsed_is_counted_as_unreadable(self):
        good = json.dumps(user("Still here.", "n-15", origin={"kind": "human"})).encode()
        not_utf8 = (
            b'{"type": "user", "uuid": "n-16", "sessionId": "s", "message": {"content": "\xff"}}'
        )
        too_deep = b"[" * 100_000 + b"]" * 100_000
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_bytes(not_utf8 + b"\n" + too_deep + b"\n" + good + b"\n")
            result = extract_claude_code(path)

        self.assertEqual([m.text for m in result.messages], ["Still here."])
        self.assertEqual(result.unreadable_lines, 2)

    def test_a_line_past_the_depth_limit_is_counted_as_unreadable(self):
        record = user("Still here.", "n-17", origin={"kind": "human"})
        line = json.dumps(record)[:-1] + ', "deep": ' + "[" * 1000 + "0" + "]" * 1000 + "}"

        result = self.run_on([line])

        self.assertEqual(result.messages, [])
        self.assertEqual(result.unreadable_lines, 1)

    def test_typed_text_beside_a_tool_result_stops_the_run(self):
        mixed = [
            {"type": "tool_result", "tool_use_id": "t-51", "content": "ok"},
            {"type": "text", "text": "And also rename it."},
        ]
        for extra in ({}, {"toolUseResult": {"answers": {}}}):
            with self.assertRaises(UnknownFormat) as raised:
                self.run_on([user(mixed, "n-7", origin={"kind": "human"}, **extra)])

            self.assertIn("n-7", str(raised.exception))

    def test_message_without_a_record_id_stops_the_run(self):
        record = user("Whose is this?", "n-8", origin={"kind": "human"})
        del record["uuid"]

        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([record])

        self.assertIn("lacks an id", str(raised.exception))

    def test_line_that_is_not_an_object_is_counted_as_unreadable(self):
        result = self.run_on(
            ["[1, 2]", '"a bare string"', user("Still here.", "n-9", origin={"kind": "human"})]
        )

        self.assertEqual([m.text for m in result.messages], ["Still here."])
        self.assertEqual(result.unreadable_lines, 2)

    def test_form_answer_that_states_another_origin_stops_the_run(self):
        question = "Which layout should the atlas use?"
        ask = assistant_tool_use("AskUserQuestion", "t-1", {"questions": [{"question": question}]})
        answer = user(
            [{"type": "tool_result", "tool_use_id": "t-1", "content": "answered"}],
            "u-5",
            origin={"kind": "peer", "from": "session-harbor"},
            toolUseResult={
                "questions": [{"question": question}],
                "answers": {question: "Landscape"},
            },
        )
        with self.assertRaises(UnknownFormat):
            self.run_on([ask, answer])

    def test_user_role_message_in_a_record_type_the_criteria_do_not_know_stops_the_run(self):
        record = user("Typed here?", "o-7", origin={"kind": "human"}) | {"type": "new_envelope"}

        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([record])

        self.assertIn("new_envelope", str(raised.exception))

    def test_line_in_another_encoding_is_counted_as_unreadable(self):
        good = json.dumps(user("Still here.", "o-10", origin={"kind": "human"})).encode()
        utf16 = json.dumps(user("In another encoding.", "o-11", origin={"kind": "human"})).encode(
            "utf-16"
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_bytes(good + b"\n" + utf16)
            result = extract_claude_code(path)

        self.assertEqual([m.text for m in result.messages], ["Still here."])
        self.assertEqual(result.unreadable_lines, 1)

    def test_origin_the_criteria_do_not_know_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on(
                [
                    user("First.", "u-8", origin={"kind": "human"}),
                    user("Second.", "u-9", origin={"kind": "hologram"}),
                ]
            )

        self.assertIn("hologram", str(raised.exception))

    def test_unreadable_line_is_counted_and_the_rest_returned(self):
        result = self.run_on(
            [user("Keep going.", "u-10", origin={"kind": "human"}), '{"type": "user", "mess']
        )

        self.assertEqual([m.text for m in result.messages], ["Keep going."])
        self.assertEqual(result.unreadable_lines, 1)

    def test_prompt_source_the_criteria_do_not_know_beside_a_human_origin_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on(
                [
                    user(
                        "From a new surface.",
                        "u-42",
                        origin={"kind": "human"},
                        promptSource="telepathy",
                    )
                ]
            )

        self.assertIn("telepathy", str(raised.exception))

    def test_a_version_outside_the_checked_list_is_counted_and_the_run_continues(self):
        record = {
            "type": "system",
            "uuid": "s-1",
            "sessionId": SESSION,
            "timestamp": "2031-01-02T03:04:01.000Z",
            "version": "9.9.9",
        }
        result = self.run_on(
            [record, user("Ship the orchard report.", "u-50", origin={"kind": "human"})]
        )

        self.assertEqual(result.counts["unchecked_version"], 1)
        self.assertEqual(
            [(m.source, m.text) for m in result.messages], [("own", "Ship the orchard report.")]
        )

    def test_a_checked_version_is_not_counted(self):
        record = {
            "type": "system",
            "uuid": "s-2",
            "sessionId": SESSION,
            "timestamp": "2031-01-02T03:04:01.000Z",
            "version": "2.1.325",
        }
        result = self.run_on(
            [record, user("Ship the orchard report.", "u-51", origin={"kind": "human"})]
        )

        self.assertEqual(result.counts["unchecked_version"], 0)
        self.assertEqual(len(result.messages), 1)


if __name__ == "__main__":
    unittest.main()
