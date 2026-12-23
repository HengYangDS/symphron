"""Replies given through Codex's question control, on invented records only."""

import json
import tempfile
from pathlib import Path

from codex_records import (
    DECLARED,
    PARENT,
    CodexCase,
    completed,
    copied,
    meta,
    said,
    stated,
    turn,
    wrapper,
)

from symphron.record import store_words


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

    def test_a_message_that_mentions_the_wrapper_tag_is_pending_text(self):
        typed = "I saw <send_user_message_question_reply> in the log."

        result = self.run_on([meta(), turn("composer"), *said(typed, "i-62")])

        self.assertEqual(
            [(m.source, m.question, m.text) for m in result.messages],
            [("pending", None, typed)],
        )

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

    def test_two_answers_of_one_wrapper_are_stored_once(self):
        reply = wrapper(("Update all ten?", "One at a time."), ("May I delete?", "Yes."))

        result = self.run_on([meta(), turn("composer"), *said(reply, "i-61")])

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "words.jsonl"
            self.assertEqual(store_words(path, result.messages), (2, 0))
            self.assertEqual(store_words(path, result.messages), (0, 2))

    def test_a_copied_record_that_names_the_thread_it_came_from_is_left_out(self):
        result = self.run_on(
            [
                meta(forked_from_id=PARENT),
                meta("vscode", PARENT),
                turn("composer"),
                copied(stated("Said in the parent.", "m-70", "t-0", thread_id=PARENT)),
                *said("New in the fork.", "i-71"),
            ]
        )

        self.assertEqual([m.text for m in result.messages], ["New in the fork."])
        self.assertEqual(result.left_out["copied from the forked thread"], 1)

    def test_a_text_part_whose_text_is_another_type_is_named_beside_the_text(self):
        result = self.run_on(
            [
                meta(),
                turn("composer"),
                stated("Valid.", "m-72", parts=({"type": "input_text", "text": 7},)),
                completed("Valid.", "i-72"),
            ]
        )

        self.assertEqual(result.messages[0].text, "Valid.")
        self.assertIn("1 content part(s) that are not text", result.messages[0].evidence)

    def test_a_record_whose_payload_is_not_an_object_stops_the_run(self):
        broken = stated("Ship it.", "m-73") | {"payload": "garbage"}

        self.stops([meta(), turn("composer"), broken], "holds a payload that is not an object")

    def test_an_item_completed_that_holds_no_object_stops_the_run(self):
        broken = completed("Ship it.", "i-74")
        broken["payload"]["item"] = "garbage"

        self.stops([meta(), turn("composer"), broken], "holds an item that is not an object")

    def test_an_unknown_user_role_payload_names_its_type(self):
        record = stated("Ship it.", "m-75") | {
            "payload": {"type": "user_message", "role": "user", "id": "m-75"}
        }

        self.stops([meta(), turn("composer"), record], "a user-role payload of type 'user_message'")

    def test_two_answers_that_state_the_same_question_stop_the_run(self):
        reply = wrapper(("Update all ten?", "One at a time."), ("Update all ten?", "All at once."))

        self.stops([meta(), turn("composer"), *said(reply, "i-62")], "is stated twice and differs")

    def test_a_reply_with_one_blank_answer_returns_the_answered_one(self):
        reply = wrapper(("Update all ten?", "   "), ("May I delete?", "Yes."))

        result = self.run_on([meta(), turn("composer"), *said(reply, "i-63")])

        self.assertEqual(
            [(m.question, m.text) for m in result.messages], [("May I delete?", "Yes.")]
        )
        self.assertEqual(result.left_out, {})
