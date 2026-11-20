"""Extraction of a Codex session log, on invented records only."""

import json
import tempfile
import unittest
from pathlib import Path

from entent.extract import UnknownFormat, extract_codex

THREAD = "0aaaaaaa-bbbb-7ccc-8ddd-eeeeeeeeeeee"


def meta(source="vscode", thread=THREAD):
    return {"timestamp": "2031-01-02T03:04:00.000Z", "type": "session_meta", "payload": {"id": thread, "source": source}}


def turn(trigger, turn_id="t-1"):
    attribution = {"turn_id": turn_id, "turn_trigger": trigger}
    return {"timestamp": "2031-01-02T03:04:01.000Z", "type": "event_msg", "payload": {"type": "task_started", "turn_id": turn_id, "turn_attribution": attribution}}


def stated(text, message_id, turn_id="t-1", kinds=("user.text",)):
    """The message as the client hands it to the model, with the kind the client states for it."""
    passthrough = {"turn_id": turn_id, "content_item_kinds": list(kinds)}
    payload = {"type": "message", "id": message_id, "role": "user", "content": [{"type": "input_text", "text": text}], "internal_chat_message_metadata_passthrough": passthrough}
    return {"timestamp": "2031-01-02T03:04:02.000Z", "type": "response_item", "payload": payload}


def completed(text, item_id, turn_id="t-1"):
    item = {"type": "UserMessage", "id": item_id, "content": [{"type": "text", "text": text}]}
    return {"timestamp": "2031-01-02T03:04:02.000Z", "type": "event_msg", "payload": {"type": "item_completed", "thread_id": THREAD, "turn_id": turn_id, "item": item}}


def said(text, item_id, turn_id="t-1"):
    """A user message of a turn that completed: stated to the model, then reported as a completed item."""
    return [stated(text, "m-" + item_id, turn_id), completed(text, item_id, turn_id)]


def copied(record):
    """The record as a forked thread's log carries it: copied from the thread it was forked from."""
    return record | {"metadata": {"inherited_user_message": True}}


class ExtractCodex(unittest.TestCase):
    def run_on(self, records):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rollout.jsonl"
            flat = [r for group in records for r in (group if isinstance(group, list) else [group])]
            path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in flat) + "\n", encoding="utf-8")
            return extract_codex(path)

    def test_message_of_a_turn_the_input_box_started_is_pending_with_trigger_and_thread_source_as_clues(self):
        result = self.run_on([meta(), turn("composer"), said("Move the launch to Tuesday.", "i-1")])

        self.assertEqual(
            [(m.source, m.text, m.agent, m.session, m.message_id, m.evidence) for m in result.messages],
            [("pending", "Move the launch to Tuesday.", "codex", THREAD, "i-1", "turn_trigger=composer; thread source=vscode")],
        )

    def test_no_message_is_ever_the_persons_own_words(self):
        records = [meta(), turn("composer", "t-1"), said("One.", "i-30", "t-1"), turn("queue", "t-2"), said("Two.", "i-31", "t-2")]

        self.assertEqual([m.source for m in self.run_on(records).messages], ["pending", "pending"])
        self.assertEqual([m.source for m in self.run_on([meta("cli"), turn("user"), said("Three.", "i-32")]).messages], ["pending"])

    def test_message_of_a_turn_a_queued_message_started_is_pending(self):
        result = self.run_on([meta(), turn("queue"), said("Please review the patch.", "i-2")])

        self.assertEqual([(m.source, m.text) for m in result.messages], [("pending", "Please review the patch.")])
        self.assertEqual(result.messages[0].evidence, "turn_trigger=queue; thread source=vscode")

    def test_each_message_takes_the_trigger_of_its_own_turn(self):
        result = self.run_on(
            [
                meta(),
                turn("composer", "t-1"),
                said("First, typed.", "i-3", "t-1"),
                turn("queue", "t-2"),
                said("Second, queued.", "i-4", "t-2"),
            ]
        )

        self.assertEqual(
            [(m.text, m.evidence) for m in result.messages],
            [("First, typed.", "turn_trigger=composer; thread source=vscode"), ("Second, queued.", "turn_trigger=queue; thread source=vscode")],
        )

    def test_message_whose_turn_states_no_trigger_is_pending(self):
        result = self.run_on([meta(), said("No turn record came first.", "i-5")])

        self.assertEqual([(m.source, m.evidence) for m in result.messages], [("pending", "no turn trigger stated; thread source=vscode")])

    def test_any_trigger_is_kept_by_name_as_a_clue(self):
        result = self.run_on([meta(), turn("hologram"), said("From somewhere new.", "i-6")])

        self.assertEqual([(m.source, m.evidence) for m in result.messages], [("pending", "turn_trigger=hologram; thread source=vscode")])

    def test_prompt_of_a_scripted_run_is_pending_with_the_thread_source_as_a_clue(self):
        result = self.run_on([meta("exec"), turn("exec"), said("Read TASK.md and do it.", "i-7")])

        self.assertEqual([(m.source, m.evidence) for m in result.messages], [("pending", "turn_trigger=exec; thread source=exec")])

    def test_thread_of_a_sub_agent_is_left_out_whole(self):
        result = self.run_on([meta({"subagent": {"thread_spawn": {"depth": 1}}}), turn("composer"), said("Summarise the diff.", "i-8")])

        self.assertEqual(result.messages, [])
        self.assertEqual(result.counts["other"], 1)

    def test_thread_source_the_criteria_do_not_know_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([meta("hovercraft"), turn("composer"), said("Hello.", "i-9")])

        self.assertIn("hovercraft", str(raised.exception))

    def test_message_with_no_completed_item_is_still_returned(self):
        result = self.run_on([meta(), turn("composer"), stated("Ship it on Friday.", "m-11")])

        self.assertEqual(
            [(m.source, m.text, m.message_id, m.evidence) for m in result.messages],
            [("pending", "Ship it on Friday.", "m-11", "turn_trigger=composer; thread source=vscode; no completed item for this message")],
        )

    def test_completed_message_whose_text_differs_from_what_the_model_was_given_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([meta(), turn("composer"), stated("Delete the old logs.", "m-18"), completed("Delete the logs.", "i-18")])

        self.assertIn("i-18", str(raised.exception))

    def test_content_the_client_marks_as_injected_is_not_a_message(self):
        injected = stated("<environment_context>cwd</environment_context>", "m-12", kinds=("environments.environment_context",))
        result = self.run_on([meta(), turn("composer"), injected, said("The real one.", "i-13")])

        self.assertEqual([(m.source, m.text) for m in result.messages], [("pending", "The real one.")])

    def test_completed_message_the_client_never_marked_as_user_text_stops_the_run(self):
        injected = stated("Looks like a prompt.", "m-14", kinds=("goal.internal_context",))
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([meta(), turn("composer"), injected, completed("Looks like a prompt.", "i-14")])

        self.assertIn("i-14", str(raised.exception))

    def test_turn_whose_two_counts_of_user_messages_differ_stops_the_run(self):
        with self.assertRaises(UnknownFormat):
            self.run_on([meta(), turn("composer"), stated("One.", "m-15"), stated("Two.", "m-16"), completed("One.", "i-15")])

    def test_unfinished_message_of_a_sub_agent_thread_is_left_out(self):
        result = self.run_on([meta({"subagent": {"thread_spawn": {"depth": 1}}}), turn("composer"), stated("Summarise.", "m-17")])

        self.assertEqual(result.messages, [])
        self.assertEqual(result.counts["other"], 1)

    def test_later_message_of_a_turn_says_it_was_not_the_first(self):
        records = [meta(), turn("composer"), said("Start the migration.", "i-20"), said("Also update the docs.", "i-21")]
        result = self.run_on(records)

        self.assertEqual(
            [(m.text, m.evidence) for m in result.messages],
            [
                ("Start the migration.", "turn_trigger=composer; thread source=vscode"),
                ("Also update the docs.", "turn_trigger=composer; thread source=vscode; not the first message of its turn"),
            ],
        )

    def test_turn_that_starts_twice_with_different_triggers_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([meta(), turn("goal"), turn("composer"), said("Which one started it?", "i-22")])

        self.assertIn("t-1", str(raised.exception))

    def test_thread_of_an_internal_session_is_left_out_whole(self):
        result = self.run_on([meta({"internal": "memory_consolidation"}), turn("composer"), said("Consolidate.", "i-25")])

        self.assertEqual(result.messages, [])
        self.assertEqual(result.counts["other"], 1)

    def test_thread_a_custom_client_started_is_pending_with_that_as_a_clue(self):
        result = self.run_on([meta({"custom": "some-tool"}), turn("composer"), said("From a custom client.", "i-26")])

        self.assertEqual([(m.source, m.evidence) for m in result.messages], [("pending", "turn_trigger=composer; thread source=custom")])

    def test_tagged_thread_source_the_criteria_do_not_know_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([meta({"hologram": {}}), turn("composer"), said("Hello.", "i-27")])

        self.assertIn("hologram", str(raised.exception))

    def test_message_copied_from_the_thread_this_one_was_forked_from_is_left_out(self):
        records = [meta(), turn("composer", "t-0"), copied(stated("Said in the other thread.", "m-28", "t-0")), turn("composer"), said("Said here.", "i-29")]
        result = self.run_on(records)

        self.assertEqual([m.text for m in result.messages], ["Said here."])
        self.assertEqual(result.counts["other"], 1)

    def test_header_copied_into_a_sub_agents_log_does_not_make_it_another_thread(self):
        records = [
            meta({"subagent": {"thread_spawn": {"depth": 1}}}),
            meta("vscode", "0bbbbbbb-cccc-7ddd-8eee-ffffffffffff"),
            turn("composer"),
            copied(stated("Said to the parent.", "m-33")),
        ]
        result = self.run_on(records)

        self.assertEqual(result.messages, [])
        self.assertEqual(result.counts["other"], 1)

    def test_log_without_a_session_header_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([turn("composer"), said("Whose thread is this?", "i-35")])

        self.assertIn("no session header", str(raised.exception))

    def test_second_header_in_a_log_that_is_not_a_sub_agents_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([meta(), meta("exec", "0bbbbbbb-cccc-7ddd-8eee-ffffffffffff"), turn("composer"), said("Whose thread?", "i-34")])

        self.assertIn("second session header", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
