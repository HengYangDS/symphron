"""Replies given through Codex's question control, on invented records only."""

import json

from codex_records import DECLARED, CodexCase, meta, said, stated, turn, wrapper


class QuestionControl(CodexCase):
    def test_a_reply_given_through_the_question_control_is_returned_with_its_question(self):
        reply = wrapper(
            ("Update all ten?", "One at a time."), ("May I delete?", "Yes, with a list.")
        )

        result = self.run_on(
            [meta(), turn("send_user_message_async_question"), *said(reply, "i-51")]
        )

        self.assertEqual(
            [(m.source, m.control, m.question, m.text, m.message_id) for m in result.messages],
            [
                (
                    "control",
                    "request_user_input_async",
                    "Update all ten?",
                    "One at a time.",
                    "i-51",
                ),
                (
                    "control",
                    "request_user_input_async",
                    "May I delete?",
                    "Yes, with a list.",
                    "i-51",
                ),
            ],
        )

    def test_a_typed_message_in_the_turn_a_reply_came_in_is_still_pending(self):
        reply = wrapper(("Update all ten?", "One at a time."))
        typed = "Why are two clients disabled?"

        result = self.run_on(
            [
                meta(),
                turn("send_user_message_async_question"),
                *said(reply, "i-52"),
                *said(typed, "i-53"),
            ]
        )

        self.assertEqual(
            [(m.source, m.control, m.question, m.text) for m in result.messages],
            [
                ("control", "request_user_input_async", "Update all ten?", "One at a time."),
                ("pending", None, None, typed),
            ],
        )

    def test_a_reply_with_no_completed_item_carries_its_own_id_and_time(self):
        reply = wrapper(("Update all ten?", "One at a time."))
        handed = stated(reply, "m-i-54") | {"timestamp": "2031-01-02T03:04:02.500Z"}

        result = self.run_on([meta(), turn("send_user_message_async_question"), handed])

        self.assertEqual(
            [(m.message_id, m.timestamp) for m in result.messages],
            [("m-i-54", "2031-01-02T03:04:02.500Z")],
        )

    def test_the_turn_trigger_is_a_clue_beside_each_question_control_reply(self):
        reply = wrapper(("Update all ten?", "One at a time."))

        result = self.run_on(
            [meta(), turn("send_user_message_async_question"), *said(reply, "i-55")]
        )

        self.assertEqual(
            result.messages[0].evidence.split("; ")[:2],
            [
                "question control=request_user_input_async",
                "turn_trigger=send_user_message_async_question" + DECLARED,
            ],
        )

    def test_a_reply_whose_answer_is_blank_is_left_out_and_counted(self):
        reply = wrapper(("Update all ten?", "  "))

        result = self.run_on(
            [meta(), turn("send_user_message_async_question"), *said(reply, "i-56")]
        )

        self.assertEqual(result.messages, [])
        self.assertEqual(result.left_out, {"no answer": 1})

    def test_a_wrapper_without_its_closing_tag_stops_the_run(self):
        reply = "<send_user_message_question_reply>\n[]"

        self.stops(
            [meta(), turn("composer"), *said(reply, "i-57")],
            "question-control wrapper",
        )

    def test_a_wrapper_around_no_json_array_stops_the_run(self):
        reply = "<send_user_message_question_reply>\nnot json\n</send_user_message_question_reply>"

        self.stops([meta(), turn("composer"), *said(reply, "i-58")], "no JSON array")

    def test_an_item_that_is_not_a_question_and_an_answer_stops_the_run(self):
        item = {"questionItemId": json.dumps(["request_user_input_async", "call_1", 0])}
        reply = (
            "<send_user_message_question_reply>\n"
            + json.dumps([item])
            + "\n</send_user_message_question_reply>"
        )

        self.stops([meta(), turn("composer"), *said(reply, "i-59")], "an item that is not")

    def test_a_call_the_reply_names_that_is_no_json_array_stops_the_run(self):
        item = {
            "questionItemId": "request_user_input_async",
            "question": "Update all ten?",
            "answer": "One at a time.",
        }
        reply = (
            "<send_user_message_question_reply>\n"
            + json.dumps([item])
            + "\n</send_user_message_question_reply>"
        )

        self.stops([meta(), turn("composer"), *said(reply, "i-60")], "names a call")
