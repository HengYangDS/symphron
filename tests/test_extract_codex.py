"""Extraction of a Codex session log, on invented records only."""

import json
import tempfile
import unittest
from pathlib import Path

from symphron.extract import UnknownFormat, extract_codex

THREAD = "0aaaaaaa-bbbb-7ccc-8ddd-eeeeeeeeeeee"
PARENT = "0bbbbbbb-cccc-7ddd-8eee-ffffffffffff"
DECLARED = " (declared by the client)"


def meta(source="vscode", thread=THREAD, **more):
    return {
        "timestamp": "2031-01-02T03:04:00.000Z",
        "type": "session_meta",
        "payload": {"id": thread, "source": source, **more},
    }


def turn(trigger, turn_id="t-1"):
    attribution = {"turn_id": turn_id, "turn_trigger": trigger}
    return {
        "timestamp": "2031-01-02T03:04:01.000Z",
        "type": "event_msg",
        "payload": {"type": "task_started", "turn_id": turn_id, "turn_attribution": attribution},
    }


def stated(text, message_id, turn_id="t-1", kinds=("user.text",), parts=()):
    """The message as the client hands it to the model, with the kind the client states for it."""
    passthrough = {"turn_id": turn_id, "content_item_kinds": list(kinds)}
    content = [{"type": "input_text", "text": text}, *parts]
    payload = {
        "type": "message",
        "id": message_id,
        "role": "user",
        "content": content,
        "internal_chat_message_metadata_passthrough": passthrough,
    }
    return {"timestamp": "2031-01-02T03:04:02.000Z", "type": "response_item", "payload": payload}


def completed(text, item_id, turn_id="t-1", thread=THREAD):
    item = {"type": "UserMessage", "id": item_id, "content": [{"type": "text", "text": text}]}
    return {
        "timestamp": "2031-01-02T03:04:02.000Z",
        "type": "event_msg",
        "payload": {
            "type": "item_completed",
            "thread_id": thread,
            "turn_id": turn_id,
            "item": item,
        },
    }


def said(text, item_id, turn_id="t-1"):
    """A user message of a turn that completed: stated to the model, then reported as a
    completed item."""
    return [stated(text, "m-" + item_id, turn_id), completed(text, item_id, turn_id)]


def copied(record):
    """The record as a forked thread's log carries it: copied from the thread it was forked from."""
    return record | {"metadata": {"inherited_user_message": True}}


class ExtractCodex(unittest.TestCase):
    def run_on(self, records):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rollout.jsonl"
            flat = [r for group in records for r in (group if isinstance(group, list) else [group])]
            path.write_text(
                "\n".join(json.dumps(r, ensure_ascii=False) for r in flat) + "\n", encoding="utf-8"
            )
            return extract_codex(path)

    def stops(self, records, naming):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on(records)
        self.assertIn(naming, str(raised.exception))

    # What a message is sorted as, and the clues it carries.

    def test_message_of_a_turn_the_input_box_started_is_pending_with_trigger_and_source_clues(
        self,
    ):
        result = self.run_on([meta(), turn("composer"), said("Move the launch to Tuesday.", "i-1")])

        self.assertEqual(
            [
                (m.source, m.text, m.agent, m.session, m.message_id, m.evidence)
                for m in result.messages
            ],
            [
                (
                    "pending",
                    "Move the launch to Tuesday.",
                    "codex",
                    THREAD,
                    "i-1",
                    f"turn_trigger=composer{DECLARED}; thread source=vscode",
                )
            ],
        )

    def test_no_message_is_ever_the_persons_own_words(self):
        records = [
            meta(),
            turn("composer", "t-1"),
            said("One.", "i-30", "t-1"),
            turn("queue", "t-2"),
            said("Two.", "i-31", "t-2"),
        ]

        self.assertEqual([m.source for m in self.run_on(records).messages], ["pending", "pending"])
        self.assertEqual(
            [
                m.source
                for m in self.run_on([meta("cli"), turn("user"), said("Three.", "i-32")]).messages
            ],
            ["pending"],
        )

    def test_each_message_takes_the_trigger_of_its_own_turn(self):
        records = [
            meta(),
            turn("composer", "t-1"),
            said("First, typed.", "i-3", "t-1"),
            turn("queue", "t-2"),
            said("Second, queued.", "i-4", "t-2"),
        ]
        result = self.run_on(records)

        self.assertEqual(
            [(m.text, m.evidence) for m in result.messages],
            [
                ("First, typed.", f"turn_trigger=composer{DECLARED}; thread source=vscode"),
                ("Second, queued.", f"turn_trigger=queue{DECLARED}; thread source=vscode"),
            ],
        )

    def test_message_whose_turn_states_no_trigger_says_so(self):
        result = self.run_on([meta(), said("No turn record came first.", "i-5")])

        self.assertEqual(
            [(m.source, m.evidence) for m in result.messages],
            [("pending", "no turn trigger stated; thread source=vscode")],
        )

    def test_any_trigger_is_kept_by_name_as_a_clue(self):
        result = self.run_on([meta(), turn("hologram"), said("From somewhere new.", "i-6")])

        self.assertEqual(
            [m.evidence for m in result.messages],
            [f"turn_trigger=hologram{DECLARED}; thread source=vscode"],
        )

    def test_later_message_of_a_turn_says_it_was_not_the_first(self):
        result = self.run_on(
            [
                meta(),
                turn("composer"),
                said("Start the migration.", "i-20"),
                said("Also update the docs.", "i-21"),
            ]
        )

        self.assertEqual(
            [(m.text, m.evidence) for m in result.messages],
            [
                ("Start the migration.", f"turn_trigger=composer{DECLARED}; thread source=vscode"),
                (
                    "Also update the docs.",
                    f"turn_trigger=composer{DECLARED}; thread source=vscode; "
                    "not the first message of its turn",
                ),
            ],
        )

    def test_messages_keep_the_order_in_which_they_were_handed_to_the_model(self):
        records = [
            meta(),
            turn("composer", "t-1"),
            said("A.", "i-40", "t-1"),
            turn("queue", "t-2"),
            said("B.", "i-41", "t-2"),
            said("C.", "i-42", "t-1"),
        ]

        self.assertEqual([m.text for m in self.run_on(records).messages], ["A.", "B.", "C."])

    def test_goal_set_for_the_thread_is_returned_with_its_kind_as_the_clue(self):
        goal = stated("<wrapper>Ship the importer.</wrapper>", "m-50", "g-1", kinds=("user.goal",))
        result = self.run_on([meta(), goal])

        self.assertEqual(
            [(m.source, m.message_id, m.evidence) for m in result.messages],
            [("pending", "m-50", "content kind=user.goal; thread source=vscode")],
        )

    def test_content_that_is_not_text_is_named_beside_the_text(self):
        picture = {"type": "input_image", "image_url": "data:x"}
        result = self.run_on(
            [meta(), turn("composer"), stated("Look at this.", "m-51", parts=(picture,))]
        )

        self.assertEqual([m.text for m in result.messages], ["Look at this."])
        self.assertIn("1 content part(s) that are not text", result.messages[0].evidence)

    # The thread a log belongs to.

    def test_thread_source_is_named_whatever_kind_of_thread_it_is(self):
        for source, name in [
            ("exec", "exec"),
            ({"subagent": {"thread_spawn": {"depth": 1}}}, "subagent"),
            ({"internal": "memory_consolidation"}, "internal"),
            ({"custom": "some-tool"}, "custom"),
        ]:
            result = self.run_on(
                [meta(source), turn("exec"), said("Read TASK.md and do it.", "i-7")]
            )

            self.assertEqual(
                [(m.source, m.evidence) for m in result.messages],
                [("pending", f"turn_trigger=exec{DECLARED}; thread source={name}")],
            )

    def test_thread_source_the_criteria_do_not_know_stops_the_run(self):
        self.stops([meta("hovercraft"), turn("composer"), said("Hello.", "i-9")], "hovercraft")
        self.stops([meta({"hologram": {}}), turn("composer"), said("Hello.", "i-27")], "hologram")

    def test_record_before_the_session_header_stops_the_run(self):
        self.stops(
            [turn("composer"), said("Whose thread is this?", "i-35"), meta()],
            "before the session header",
        )

    def test_header_without_a_thread_id_stops_the_run(self):
        self.stops(
            [meta(thread=""), turn("composer"), said("Whose thread is this?", "i-36")], "thread id"
        )

    def test_log_of_a_forked_thread_returns_its_own_messages_and_says_it_is_a_fork(self):
        for source in ({"subagent": {"thread_spawn": {"depth": 1}}}, "vscode"):
            records = [
                meta(source, forked_from_id=PARENT),
                meta("vscode", PARENT),
                turn("composer", "t-0"),
                copied(stated("Said in the other thread.", "m-28", "t-0")),
                turn("composer"),
                said("Said here.", "i-29"),
            ]
            result = self.run_on(records)

            self.assertEqual([m.text for m in result.messages], ["Said here."])
            self.assertTrue(
                result.messages[0].evidence.endswith(
                    "; in the log of a forked thread, not marked as copied from its parent"
                )
            )
            self.assertEqual(result.left_out, {"copied from the forked thread": 1})

    def test_log_whose_header_names_a_parent_is_a_fork_even_without_the_parents_header(self):
        records = [
            meta(forked_from_id=PARENT),
            turn("composer", "t-0"),
            copied(stated("Said there.", "m-70", "t-0")),
            turn("composer"),
            said("Said here.", "i-71"),
        ]
        result = self.run_on(records)

        self.assertEqual([m.text for m in result.messages], ["Said here."])
        self.assertTrue(
            result.messages[0].evidence.endswith(
                "; in the log of a forked thread, not marked as copied from its parent"
            )
        )
        self.assertEqual(result.left_out, {"copied from the forked thread": 1})

    def test_record_marked_as_copied_in_a_log_that_names_no_parent_stops_the_run(self):
        self.stops(
            [meta(), turn("composer"), copied(stated("From where?", "m-72"))], "names no parent"
        )

    def test_unmarked_message_among_copied_history_stops_the_run(self):
        records = [
            meta(forked_from_id=PARENT),
            meta("vscode", PARENT),
            turn("composer", "t-0"),
            stated("Whose is this?", "m-73", "t-0"),
            copied(stated("Said there.", "m-74", "t-0")),
        ]

        self.stops(records, "m-73")

    def test_user_role_payload_in_a_record_type_the_criteria_do_not_know_stops_the_run(self):
        self.stops(
            [meta(), turn("composer"), stated("Typed here?", "m-94") | {"type": "new_envelope"}],
            "new_envelope",
        )

    def test_message_that_names_another_thread_stops_the_run(self):
        for kinds in (("user.text",), ("environments.environment_context",)):
            record = stated("Not of this thread.", "m-75", kinds=kinds)
            record["payload"]["thread_id"] = PARENT

            self.stops([meta(), turn("composer"), record], "m-75")

    def test_message_that_repeats_the_id_of_an_injected_record_stops_the_run(self):
        injected = copied(
            stated("<instructions>", "m-91", "t-0", kinds=("agents_md.instructions",))
        )

        self.stops(
            [
                meta(forked_from_id=PARENT),
                turn("composer", "t-0"),
                injected,
                stated("<instructions>", "m-91", "t-0"),
            ],
            "m-91",
        )

    def test_line_separator_inside_a_record_does_not_split_it(self):
        result = self.run_on([meta(), turn("composer"), said("One\u2028two.", "i-90")])

        self.assertEqual([m.text for m in result.messages], ["One\u2028two."])
        self.assertEqual(result.unreadable_lines, 0)

    def test_unmarked_message_that_repeats_a_copied_one_stops_the_run(self):
        records = [
            meta(forked_from_id=PARENT),
            turn("composer", "t-0"),
            copied(stated("Said there.", "m-80", "t-0")),
            stated("Said there.", "m-80", "t-0"),
        ]

        self.stops(records, "m-80")

    def test_second_header_that_is_not_the_thread_this_one_was_forked_from_stops_the_run(self):
        self.stops(
            [meta(), meta("exec", PARENT), turn("composer"), said("Whose thread?", "i-34")],
            "second session header",
        )
        self.stops(
            [
                meta(forked_from_id=PARENT),
                meta("vscode", PARENT),
                meta("vscode", PARENT),
                said("Whose thread?", "i-37"),
            ],
            "second session header",
        )

    def test_turn_that_starts_twice_with_different_triggers_stops_the_run(self):
        self.stops(
            [meta(), turn("goal"), turn("composer"), said("Which one started it?", "i-22")], "t-1"
        )

    # What is a message, and what is left out.

    def test_content_the_client_marks_as_injected_is_left_out_and_counted(self):
        injected = stated(
            "<environment_context>cwd</environment_context>",
            "m-12",
            kinds=("agents_md.instructions", "environments.environment_context"),
        )
        result = self.run_on([meta(), turn("composer"), injected, said("The real one.", "i-13")])

        self.assertEqual([m.text for m in result.messages], ["The real one."])
        self.assertEqual(result.left_out, {"injected content": 1})
        self.assertEqual(result.counts["other"], 1)

    def test_content_kind_the_criteria_do_not_know_stops_the_run(self):
        self.stops(
            [
                meta(),
                turn("composer"),
                stated("What is this?", "m-52", kinds=("hologram.context",)),
            ],
            "hologram.context",
        )

    def test_user_text_mixed_with_another_kind_stops_the_run(self):
        self.stops(
            [
                meta(),
                turn("composer"),
                stated(
                    "Typed, with a skill.",
                    "m-53",
                    kinds=("user.text", "skills.selected_skill_instructions"),
                ),
            ],
            "m-53",
        )

    def test_user_message_that_states_no_content_kind_stops_the_run(self):
        record = stated("From an older client?", "m-54")
        del record["payload"]["internal_chat_message_metadata_passthrough"]["content_item_kinds"]

        self.stops([meta(), turn("composer"), record], "m-54")

    def test_message_that_names_no_turn_stops_the_run(self):
        self.stops([meta(), stated("Which turn?", "m-55", turn_id=None)], "m-55")

    def test_message_id_that_appears_twice_stops_the_run(self):
        self.stops(
            [meta(), turn("composer"), stated("Once.", "m-56"), stated("Once.", "m-56")], "m-56"
        )

    def test_message_with_no_text_is_left_out_and_counted(self):
        picture = {"type": "input_image", "image_url": "data:x"}
        for records in (
            [stated("", "m-57", parts=(picture,))],
            [stated("", "m-57", parts=(picture,)), completed("", "i-57")],
        ):
            result = self.run_on([meta(), turn("composer"), *records])

            self.assertEqual(result.messages, [])
            self.assertEqual(result.left_out, {"no text": 1})

    def test_content_part_that_is_not_an_object_is_named_beside_the_text(self):
        result = self.run_on(
            [meta(), turn("composer"), stated("Text and a hole.", "m-76", parts=(None,))]
        )

        self.assertEqual([m.text for m in result.messages], ["Text and a hole."])
        self.assertIn("1 content part(s) that are not text", result.messages[0].evidence)

    def test_text_part_whose_text_is_not_a_string_is_named_beside_the_text(self):
        result = self.run_on(
            [
                meta(),
                turn("composer"),
                stated("Valid.", "m-92", parts=({"type": "input_text", "text": None},)),
            ]
        )

        self.assertEqual([m.text for m in result.messages], ["Valid."])
        self.assertIn("1 content part(s) that are not text", result.messages[0].evidence)

    def test_message_whose_record_states_no_time_stops_the_run(self):
        for timestamp in (None, "", [], 7):
            record = stated("When was this said?", "m-93") | {"timestamp": timestamp}

            self.stops([meta(), turn("composer"), record], "m-93")

    def test_content_that_is_not_a_list_of_parts_stops_the_run(self):
        record = stated("x", "m-77")
        record["payload"]["content"] = "a bare string"

        self.stops([meta(), turn("composer"), record], "m-77")

    # The two records of one message.

    def test_message_with_no_completed_item_is_still_returned(self):
        result = self.run_on([meta(), turn("composer"), stated("Ship it on Friday.", "m-11")])

        self.assertEqual(
            [(m.source, m.text, m.message_id, m.evidence) for m in result.messages],
            [
                (
                    "pending",
                    "Ship it on Friday.",
                    "m-11",
                    f"turn_trigger=composer{DECLARED}; thread source=vscode; "
                    "no completed item for this message",
                )
            ],
        )

    def test_turn_cut_short_after_its_first_message_keeps_both_messages(self):
        result = self.run_on(
            [
                meta(),
                turn("composer"),
                stated("One.", "m-15"),
                stated("Two.", "m-16"),
                completed("One.", "i-15"),
            ]
        )

        self.assertEqual(
            [(m.text, m.message_id) for m in result.messages], [("One.", "i-15"), ("Two.", "m-16")]
        )
        self.assertTrue(result.messages[1].evidence.endswith("no completed item for this message"))

    def test_completed_message_whose_text_differs_from_what_the_model_was_given_stops_the_run(self):
        self.stops(
            [
                meta(),
                turn("composer"),
                stated("Delete the old logs.", "m-18"),
                completed("Delete the logs.", "i-18"),
            ],
            "i-18",
        )

    def test_completed_message_the_client_never_marked_as_user_text_stops_the_run(self):
        injected = stated("Looks like a prompt.", "m-14", kinds=("goal.internal_context",))

        self.stops(
            [meta(), turn("composer"), injected, completed("Looks like a prompt.", "i-14")], "i-14"
        )

    def test_completed_message_of_another_thread_stops_the_run(self):
        self.stops(
            [
                meta(),
                turn("composer"),
                stated("Mine.", "m-58"),
                completed("Mine.", "i-58", thread=PARENT),
            ],
            "i-58",
        )

    def test_completed_message_in_another_envelope_stops_the_run(self):
        self.stops(
            [
                meta(),
                turn("composer"),
                stated("Mine.", "m-59"),
                completed("Mine.", "i-59") | {"type": "response_item"},
            ],
            "i-59",
        )

    def test_completed_message_that_names_no_thread_stops_the_run(self):
        record = completed("Mine.", "i-78")
        del record["payload"]["thread_id"]

        self.stops([meta(), turn("composer"), stated("Mine.", "m-78"), record], "i-78")

    def test_two_returned_messages_never_share_an_id(self):
        records = [
            meta(),
            turn("composer", "t-1"),
            stated("Cut short.", "i-79", "t-1"),
            turn("composer", "t-2"),
            said("Completed.", "i-79", "t-2"),
        ]

        self.stops(records, "i-79")

    def test_completed_message_with_a_part_that_is_not_text_stops_the_run(self):
        record = completed("Mine.", "i-81")
        record["payload"]["item"]["content"].append(None)

        self.stops([meta(), turn("composer"), stated("Mine.", "m-81"), record], "i-81")

    def test_completed_message_marked_as_copied_stops_the_run(self):
        self.stops(
            [
                meta(forked_from_id=PARENT),
                turn("composer"),
                copied(stated("Theirs.", "m-60")),
                copied(completed("Theirs.", "i-60")),
            ],
            "i-60",
        )

    def test_completed_message_id_that_appears_twice_stops_the_run(self):
        self.stops(
            [meta(), turn("composer"), said("Once.", "i-61"), completed("Once.", "i-61")], "i-61"
        )


if __name__ == "__main__":
    unittest.main()
