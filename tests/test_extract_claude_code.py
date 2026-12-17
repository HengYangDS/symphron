"""Extraction of a Claude Code session record, on invented records only."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from symphron.extraction import UnknownFormat, extract_claude_code

SESSION = "11111111-2222-3333-4444-555555555555"


def user(text, uuid, *, origin=None, **extra):
    record = {
        "type": "user",
        "uuid": uuid,
        "sessionId": SESSION,
        "timestamp": "2031-01-02T03:04:05.000Z",
        "message": {"role": "user", "content": text},
    }
    if origin is not None:
        record["origin"] = origin
    record.update(extra)
    return record


def assistant_tool_use(name, tool_id, tool_input):
    return {
        "type": "assistant",
        "uuid": "a-" + tool_id,
        "sessionId": SESSION,
        "timestamp": "2031-01-02T03:04:00.000Z",
        "message": {
            "role": "assistant",
            "content": [{"type": "tool_use", "id": tool_id, "name": name, "input": tool_input}],
        },
    }


def run_on(records):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "session.jsonl"
        lines = [r if isinstance(r, str) else json.dumps(r, ensure_ascii=False) for r in records]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return extract_claude_code(path)


class ExtractClaudeCode(unittest.TestCase):
    run_on = staticmethod(run_on)

    def test_message_attributed_to_a_person_is_own_words_verbatim_with_provenance(self):
        words = "  Ship the orchard report on Friday.\nKeep the appendix.  "
        result = self.run_on([user(words, "u-1", origin={"kind": "human"})])

        self.assertEqual(len(result.messages), 1)
        message = result.messages[0]
        self.assertEqual(message.source, "own")
        self.assertEqual(message.text, words)
        self.assertEqual(message.sha256, hashlib.sha256(words.encode("utf-8")).hexdigest())
        self.assertEqual(
            (message.agent, message.session, message.message_id, message.timestamp),
            ("claude-code", SESSION, "u-1", "2031-01-02T03:04:05.000Z"),
        )
        self.assertEqual(message.evidence, "origin.kind=human")

    def test_reminder_block_in_front_of_typed_words_is_dropped_and_the_words_kept(self):
        blocks = [
            {
                "type": "text",
                "text": "<system-reminder>\nA task card was started.\n</system-reminder>\n\n",
            },
            {"type": "text", "text": "Start the three cards."},
        ]
        result = self.run_on([user(blocks, "u-2", origin={"kind": "human"})])

        self.assertEqual(
            [(m.source, m.text) for m in result.messages], [("own", "Start the three cards.")]
        )

    def test_many_reminder_blocks_before_typed_words_finish_quickly(self):
        import time

        blocks = [
            *[
                {"type": "text", "text": "<system-reminder>reminder</system-reminder>\n"}
                for _ in range(24)
            ],
            {"type": "text", "text": "typed words"},
        ]
        started = time.monotonic()
        result = self.run_on([user(blocks, "u-2", origin={"kind": "human"})])
        self.assertLess(time.monotonic() - started, 0.5)
        self.assertEqual([m.text for m in result.messages], ["typed words"])

        mixed = "<system-reminder>reminder</system-reminder>\n" * 24 + "typed words"
        started = time.monotonic()
        kept = self.run_on(
            [user([{"type": "text", "text": mixed}], "u-3", origin={"kind": "human"})]
        )
        self.assertLess(time.monotonic() - started, 0.5)
        self.assertEqual([m.text for m in kept.messages], [mixed])

    def test_message_from_another_session_is_relayed_with_its_sender(self):
        origin = {
            "kind": "peer",
            "from": "session-harbor",
            "name": "harbor",
            "body": "Please rebase.",
        }
        result = self.run_on([user("Please rebase.", "u-3", origin=origin, isMeta=True)])

        self.assertEqual(
            [(m.source, m.text, m.sender) for m in result.messages],
            [("relayed", "Please rebase.", "session-harbor")],
        )

    def test_generated_records_are_left_out_and_counted(self):
        tool_result = [{"type": "tool_result", "tool_use_id": "t-9", "content": "ok"}]
        result = self.run_on(
            [
                user(
                    "<task-notification>done</task-notification>",
                    "g-1",
                    origin={"kind": "task-notification"},
                ),
                user("Run the nightly check.", "g-2", turnOrigin="scheduled", isMeta=True),
                user("Continue from where you stopped.", "g-3", turnOrigin="auto_continuation"),
                user(
                    "Summary of the earlier conversation.",
                    "g-4",
                    turnOrigin="human",
                    isCompactSummary=True,
                ),
                user("<bash-input>ls</bash-input>", "g-5", origin={"kind": "human"}),
                user("<command-name>/model</command-name>", "g-6"),
                user(tool_result, "g-7"),
            ]
        )

        self.assertEqual(result.messages, [])
        self.assertEqual(
            result.left_out,
            {
                "origin.kind=task-notification": 1,
                "marked as generated": 3,
                "starts with a prefix the client writes": 2,
                "tool result": 1,
            },
        )
        self.assertEqual(result.counts["other"], 7)

    def test_user_record_with_nothing_the_person_typed_is_left_out_and_counted(self):
        reminder_only = [
            {
                "type": "text",
                "text": "<system-reminder>\nA task card was started.\n</system-reminder>\n",
            }
        ]
        picture_only = [{"type": "image", "source": {"type": "base64", "data": "x"}}]
        as_a_string = "<system-reminder>\nA task card was started.\n</system-reminder>\n"
        records = [
            user(reminder_only, "n-1", origin={"kind": "human"}),
            user(picture_only, "n-2", origin={"kind": "human"}),
            user(as_a_string, "n-5", origin={"kind": "human"}),
        ]
        result = self.run_on(records)

        self.assertEqual(result.messages, [])
        self.assertEqual(result.left_out, {"no typed text": 3})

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

    def test_form_with_two_answers_gives_one_reply_per_answer_citing_the_same_record(self):
        first, second = "Which layout?", "Which paper?"
        asking = assistant_tool_use(
            "AskUserQuestion", "t-52", {"questions": [{"question": first}, {"question": second}]}
        )
        answered = user(
            [{"type": "tool_result", "tool_use_id": "t-52", "content": "answered"}],
            "n-11",
            toolUseResult={"answers": {first: "Landscape", second: "A3"}},
        )
        result = self.run_on([asking, answered])

        self.assertEqual(
            [(m.source, m.text, m.message_id, m.question) for m in result.messages],
            [("control", "Landscape", "n-11", first), ("control", "A3", "n-11", second)],
        )
        self.assertEqual(result.left_out, {})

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

    def test_same_record_twice_stops_the_run(self):
        record = user("Once.", "n-12", origin={"kind": "human"})

        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([record, record])

        self.assertIn("n-12", str(raised.exception))

    def test_one_record_id_at_two_times_is_two_messages(self):
        records = [
            user("Again.", "n-13", origin={"kind": "human"}),
            user("Again.", "n-13", origin={"kind": "human"}, timestamp="2031-01-03T03:04:05.000Z"),
        ]

        self.assertEqual(
            [m.timestamp[:10] for m in self.run_on(records).messages], ["2031-01-02", "2031-01-03"]
        )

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

    def test_form_returned_with_no_answer_is_left_out_and_counted(self):
        asking = assistant_tool_use(
            "AskUserQuestion", "t-50", {"questions": [{"question": "Which layout?"}]}
        )
        empty = user(
            [{"type": "tool_result", "tool_use_id": "t-50", "content": "dismissed"}],
            "n-6",
            toolUseResult={"questions": [{"question": "Which layout?"}], "answers": {}},
        )
        result = self.run_on([asking, empty])

        self.assertEqual(result.messages, [])
        self.assertEqual(result.left_out, {"form returned with no answer": 1})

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

    def test_answers_whose_question_is_not_in_the_record_are_left_out_and_counted(self):
        orphan = user(
            [{"type": "tool_result", "tool_use_id": "t-404", "content": "answered"}],
            "n-4",
            toolUseResult={
                "questions": [{"question": "Which layout?"}],
                "answers": {"Which layout?": "Landscape"},
            },
        )
        result = self.run_on([orphan])

        self.assertEqual(result.messages, [])
        self.assertEqual(result.left_out, {"answers whose question is not in this record": 1})

    def test_text_record_without_any_evidence_of_origin_is_pending_not_own(self):
        result = self.run_on([user("Use the blue template.", "u-4")])

        self.assertEqual(
            [(m.source, m.text) for m in result.messages], [("pending", "Use the blue template.")]
        )
        self.assertEqual(result.counts["own"], 0)

    def test_answered_question_form_is_a_control_reply_with_its_question(self):
        question = "Which layout should the atlas use?"
        ask = assistant_tool_use("AskUserQuestion", "t-1", {"questions": [{"question": question}]})
        answer = user(
            [{"type": "tool_result", "tool_use_id": "t-1", "content": "answered"}],
            "u-5",
            toolUseResult={
                "questions": [{"question": question}],
                "answers": {question: "Landscape"},
            },
        )
        result = self.run_on([ask, answer])

        self.assertEqual(
            [(m.source, m.control, m.question, m.text) for m in result.messages],
            [("control", "AskUserQuestion", question, "Landscape")],
        )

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

    def test_reply_equal_to_an_offered_button_is_a_control_reply_with_the_question(self):
        offer = assistant_tool_use(
            "mcp__ccd_turn__wrap_up",
            "t-2",
            {
                "recap": "Draft ready.",
                "ask": "Publish the draft?",
                "actions": [{"label": "Yes, publish"}, {"label": "Not now"}],
            },
        )
        result = self.run_on(
            [
                offer,
                user("Yes, publish", "u-6", origin={"kind": "human"}),
                user("Yes, publish", "u-7", origin={"kind": "human"}),
            ]
        )

        self.assertEqual(
            [(m.source, m.control, m.question, m.text) for m in result.messages],
            [
                ("control", "mcp__ccd_turn__wrap_up", "Publish the draft?", "Yes, publish"),
                ("own", None, None, "Yes, publish"),
            ],
        )

    def test_user_role_message_in_a_record_type_the_criteria_do_not_know_stops_the_run(self):
        record = user("Typed here?", "o-7", origin={"kind": "human"}) | {"type": "new_envelope"}

        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([record])

        self.assertIn("new_envelope", str(raised.exception))

    def test_copy_of_a_request_sent_to_the_model_is_not_a_user_record(self):
        copy = user("Sent to the model.", "o-8") | {"type": "api-request-blob"}
        result = self.run_on([copy])

        self.assertEqual((result.messages, dict(result.left_out)), ([], {}))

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

    def test_message_sent_while_the_agent_was_working_is_kept_by_its_stated_origin(self):
        def queued(prompt, uuid, origin=None, mode="prompt"):
            attachment = {"type": "queued_command", "prompt": prompt, "commandMode": mode}
            if origin is not None:
                attachment["origin"] = origin
            return {
                "type": "attachment",
                "uuid": uuid,
                "sessionId": SESSION,
                "timestamp": "2031-01-02T03:05:00.000Z",
                "attachment": attachment,
            }

        result = self.run_on(
            [
                queued("Stop. Use the green template.", "q-1", {"kind": "human"}),
                queued("Rebase when you can.", "q-2", {"kind": "peer", "from": "session-harbor"}),
                queued(
                    "<task-notification>done</task-notification>",
                    "q-3",
                    {"kind": "task-notification"},
                    "task-notification",
                ),
                queued("Who sent this is not stated.", "q-4"),
                {
                    "type": "attachment",
                    "uuid": "q-5",
                    "sessionId": SESSION,
                    "attachment": {"type": "hook_success"},
                },
            ]
        )

        self.assertEqual(
            [(m.source, m.text, m.message_id, m.sender) for m in result.messages],
            [
                ("own", "Stop. Use the green template.", "q-1", None),
                ("relayed", "Rebase when you can.", "q-2", "session-harbor"),
                ("pending", "Who sent this is not stated.", "q-4", None),
            ],
        )
        self.assertEqual(result.counts["other"], 1)

    def test_origin_the_criteria_do_not_know_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on(
                [
                    user("First.", "u-8", origin={"kind": "human"}),
                    user("Second.", "u-9", origin={"kind": "hologram"}),
                ]
            )

        self.assertIn("hologram", str(raised.exception))

    def test_plugin_command_is_left_out_and_counted(self):
        result = self.run_on(
            [
                user("Keep going.", "u-50", origin={"kind": "human"}),
                user(
                    "<command-message>ponytail:review</command-message>",
                    "u-51",
                    origin={"kind": "plugin", "name": "ponytail"},
                ),
            ]
        )

        self.assertEqual([m.text for m in result.messages], ["Keep going."])
        self.assertEqual(result.left_out, {"origin.kind=plugin": 1})

    def test_unreadable_line_is_counted_and_the_rest_returned(self):
        result = self.run_on(
            [user("Keep going.", "u-10", origin={"kind": "human"}), '{"type": "user", "mess']
        )

        self.assertEqual([m.text for m in result.messages], ["Keep going."])
        self.assertEqual(result.unreadable_lines, 1)

    def test_prompt_source_that_agrees_with_a_human_origin_leaves_the_message_own(self):
        result = self.run_on(
            [user("Typed in a terminal.", "u-40", origin={"kind": "human"}, promptSource="typed")]
        )

        self.assertEqual(
            [(m.source, m.evidence) for m in result.messages], [("own", "origin.kind=human")]
        )

    def test_human_origin_beside_a_generated_prompt_source_is_pending_and_counted(self):
        result = self.run_on(
            [
                user(
                    "Says human, says system.",
                    "u-41",
                    origin={"kind": "human"},
                    promptSource="system",
                )
            ]
        )

        self.assertEqual(
            [(m.source, m.evidence) for m in result.messages],
            [("pending", "origin.kind=human contradicts promptSource=system")],
        )
        self.assertEqual(result.counts["contradictions"], 1)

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
