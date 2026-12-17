"""A Codex session log's thread and its copies, on invented records only."""

import unittest

from codex_records import DECLARED, PARENT, CodexCase, copied, meta, said, stated, turn


class ThreadOfALog(CodexCase):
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


if __name__ == "__main__":
    unittest.main()
