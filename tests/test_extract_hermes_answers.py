"""Extraction of a Hermes session store's answers, steers and branch copies, on invented rows."""

import json
import tempfile
from pathlib import Path

from hermes_store import (
    SESSION,
    HermesStore,
    clarify,
    response,
    session,
    steer,
)

from symphron.extraction import UnknownFormat
from symphron.record import store_words


class ExtractHermesAnswers(HermesStore):
    def test_an_answer_given_through_the_question_control_comes_with_its_question(self):
        rows = [
            {
                "role": "tool",
                "tool_name": "clarify",
                "content": clarify(response("Ship the importer?", "answered", "Yes, on Friday.")),
                "message_uid": "uid-q1",
            }
        ]

        result = self.run_on([session()], rows)

        self.assertEqual(
            [
                (
                    m.source,
                    m.control,
                    m.question,
                    m.text,
                    m.message_id,
                    m.timestamp,
                    m.evidence,
                )
                for m in result.messages
            ],
            [
                (
                    "control",
                    "clarify",
                    "Ship the importer?",
                    "Yes, on Friday.",
                    "uid-q1",
                    "2031-01-01T00:00:01Z",
                    "question control=clarify; outcome=submitted; session source=desktop",
                )
            ],
        )

    def test_two_answers_of_one_control_row_are_stored_once(self):
        rows = [
            {
                "role": "tool",
                "tool_name": "clarify",
                "content": clarify(
                    response("Ship the importer?", "answered", "Yes."),
                    response("Ship it on Friday?", "answered", "No."),
                ),
            }
        ]
        result = self.run_on([session()], rows)

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "words.jsonl"
            self.assertEqual(store_words(path, result.messages), (2, 0))
            self.assertEqual(store_words(path, result.messages), (0, 2))

    def test_a_question_that_was_not_answered_is_left_out_and_counted(self):
        rows = [
            {
                "role": "tool",
                "tool_name": "clarify",
                "content": clarify(
                    response("Ship the importer?", "answered", "Yes."),
                    response("Delete the old data?", "skipped"),
                    response("Which branch?", "unanswered"),
                ),
            }
        ]
        result = self.run_on([session()], rows)

        self.assertEqual([m.question for m in result.messages], ["Ship the importer?"])
        self.assertEqual(result.left_out, {"no answer": 2})

    def test_a_multi_select_answer_keeps_its_items_in_order(self):
        rows = [
            {
                "role": "tool",
                "tool_name": "clarify",
                "content": clarify(
                    response("Which checks?", "answered", ["Ruff", "Unittest", "Proof"])
                ),
            }
        ]
        result = self.run_on([session()], rows)

        self.assertEqual([m.text for m in result.messages], ["Ruff; Unittest; Proof"])

    def test_a_status_the_criteria_do_not_know_stops_the_run(self):
        rows = [
            {
                "role": "tool",
                "tool_name": "clarify",
                "content": clarify(response("Ship it?", "described", "Yes.")),
            }
        ]

        self.stops([session()], rows, "described")

    def test_a_control_row_with_no_responses_under_a_known_outcome_is_skipped(self):
        rows = [
            {
                "role": "tool",
                "tool_name": "clarify",
                "content": clarify(outcome="timed_out"),
            }
        ]
        result = self.run_on([session()], rows)

        self.assertEqual(result.messages, [])
        self.assertEqual(result.counts.get("other", 0), 0)

    def test_an_outcome_the_criteria_do_not_know_stops_the_run(self):
        rows = [
            {
                "role": "tool",
                "tool_name": "clarify",
                "content": clarify(response("Ship it?", "answered", "Yes."), outcome="abandoned"),
            }
        ]
        self.stops([session()], rows, "abandoned")

    def test_a_control_row_that_holds_no_responses_stops_the_run(self):
        for content in (
            "not json",
            json.dumps({"responses": {}, "outcome": "submitted"}),
        ):
            with self.assertRaises(UnknownFormat) as raised:
                self.run_on(
                    [session()],
                    [{"role": "tool", "tool_name": "clarify", "content": content}],
                )

            self.assertIn("uid-1", str(raised.exception))

    def test_a_mid_turn_steer_is_returned_without_the_clients_wrapper(self):
        rows = [{"content": steer("Also check the local models."), "display_kind": "steer"}]
        result = self.run_on([session()], rows)

        self.assertEqual(
            [(m.source, m.text, m.evidence) for m in result.messages],
            [
                (
                    "pending",
                    "Also check the local models.",
                    "session source=desktop; mid-turn steer",
                )
            ],
        )

    def test_a_steer_in_another_form_stops_the_run(self):
        for content in (
            "Also check the local models.",
            steer("Also check the local models.").replace("[/OUT-OF-BAND USER MESSAGE]", ""),
        ):
            with self.assertRaises(UnknownFormat) as raised:
                self.run_on([session()], [{"content": content, "display_kind": "steer"}])

            self.assertIn("uid-1", str(raised.exception))

    def test_a_steer_whose_archived_copy_lost_its_marker_is_still_a_steer(self):
        rows = [
            {
                "content": steer("Also check the local models."),
                "display_kind": "steer",
                "message_uid": "uid-s",
                "active": 0,
                "compacted": 0,
            },
            {
                "content": steer("Also check the local models."),
                "message_uid": "uid-s",
                "active": 0,
                "compacted": 1,
            },
        ]
        result = self.run_on([session()], rows)

        self.assertEqual(
            [(m.text, m.evidence) for m in result.messages],
            [
                (
                    "Also check the local models.",
                    "session source=desktop; mid-turn steer",
                )
            ],
        )

    def test_a_message_copied_into_a_branch_session_is_returned_once_in_the_parent(
        self,
    ):
        child = session(
            "desktop",
            "sess-child",
            model_config=json.dumps({"_branched_from": SESSION}),
        )
        rows = [
            {"content": "Keep the public API unchanged.", "message_uid": "uid-h"},
            {
                "content": "Keep the public API unchanged.",
                "message_uid": "uid-h",
                "session_id": "sess-child",
            },
            {
                "content": "Branch this later.",
                "message_uid": "uid-i",
                "session_id": "sess-child",
            },
        ]
        result = self.run_on([session(), child], rows)

        self.assertEqual(
            [(m.text, m.session) for m in result.messages],
            [
                ("Keep the public API unchanged.", SESSION),
                ("Branch this later.", "sess-child"),
            ],
        )
        self.assertEqual(result.left_out, {"a copy in a branch session": 1})

    def test_a_branch_of_a_branch_returns_the_message_once_in_the_root(self):
        middle = session(
            "desktop",
            "sess-middle",
            model_config=json.dumps({"_branched_from": SESSION}),
        )
        tip = session(
            "desktop",
            "sess-tip",
            model_config=json.dumps({"_branched_from": "sess-middle"}),
        )
        row = {"content": "Keep the public API unchanged.", "message_uid": "uid-j"}
        rows = [
            row,
            row | {"session_id": "sess-middle"},
            row | {"session_id": "sess-tip"},
        ]
        result = self.run_on([session(), middle, tip], rows)

        self.assertEqual(
            [(m.text, m.session) for m in result.messages], [(row["content"], SESSION)]
        )
        self.assertEqual(result.left_out, {"a copy in a branch session": 2})

    def test_a_control_row_the_client_marked_is_left_out(self):
        row = {
            "role": "tool",
            "tool_name": "clarify",
            "content": clarify(response("Ship it?", "answered", "Yes.")),
        }
        marks = (
            ({"observed": 1}, "observed only"),
            ({"display_kind": "hidden"}, "display kind hidden"),
            ({"_compressed_summary": 1}, "compaction summary"),
        )
        for mark, reason in marks:
            with self.subTest(reason=reason):
                result = self.run_on([session()], [row | mark])
                self.assertEqual(result.messages, [])
                self.assertEqual(result.left_out, {reason: 1})
        delegated = session("desktop", model_config=json.dumps({"_delegate_from": "sess-parent"}))
        result = self.run_on([delegated], [row])
        self.assertEqual(result.messages, [])
        self.assertEqual(result.left_out, {"delegate session": 1})

    def test_a_clarify_row_that_is_malformed_stops_the_run(self):
        payloads = (
            ("[]", "content that is not an object"),
            (json.dumps({"responses": [response("Ship it?", "answered", "Yes.")]}), "no outcome"),
            (
                json.dumps({"responses": ["not an object"], "outcome": "submitted"}),
                "a response that is not an object",
            ),
            (
                json.dumps(
                    {
                        "responses": [{"status": "answered", "user_response": "Yes."}],
                        "outcome": "submitted",
                    }
                ),
                "a response without a question",
            ),
            (
                json.dumps(
                    {
                        "responses": [{"question": "Ship it?", "status": "answered"}],
                        "outcome": "submitted",
                    }
                ),
                "an answered question without an answer",
            ),
        )
        for content, fault in payloads:
            with self.subTest(content=content):
                with self.assertRaises(UnknownFormat) as raised:
                    self.run_on(
                        [session()],
                        [{"role": "tool", "tool_name": "clarify", "content": content}],
                    )
                self.assertIn("uid-1", str(raised.exception))
                self.assertIn(fault, str(raised.exception))

    def test_a_branch_cycle_stops_the_run(self):
        first = session("desktop", "sess-a", model_config=json.dumps({"_branched_from": "sess-b"}))
        second = session("desktop", "sess-b", model_config=json.dumps({"_branched_from": "sess-a"}))
        rows = [{"content": "Keep the public API unchanged.", "session_id": "sess-a"}]
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([first, second], rows)
        self.assertIn("own branch ancestor", str(raised.exception))

    def test_a_branch_parent_that_is_not_a_session_id_stops_the_run(self):
        child = session("desktop", "sess-child", model_config=json.dumps({"_branched_from": 7}))
        self.stops([child], [], "not a session id")

    def test_a_branch_parent_not_in_the_store_stops_the_run(self):
        child = session(
            "desktop", "sess-child", model_config=json.dumps({"_branched_from": "sess-gone"})
        )
        self.stops([child], [], "not in the store")

    def test_a_weixin_or_wecom_session_is_pending_with_its_source(self):
        for source in ("weixin", "wecom", "gui"):
            with self.subTest(source=source):
                sessions = [session(source, "sess-channel")]
                result = self.run_on(sessions, [{"content": "你好", "session_id": "sess-channel"}])

                self.assertEqual(
                    [(m.source, m.text, m.evidence) for m in result.messages],
                    [("pending", "你好", f"session source={source}")],
                )
