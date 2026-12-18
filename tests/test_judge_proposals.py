"""The judge sidecar at the end of a turn, on invented records only: a stub sidecar written
beside the test's files stands in for the local judge. `test_judge_proposals` also carries the
shared case and names that the other judge tests import."""

import hashlib
import json
import os
import unittest
from unittest import mock

import test_questions as questions
from judge_case import SESSION, JudgeCase, user

from symphron.delivery import judge as judge_module
from symphron.extraction import Message
from symphron.record import entries


class Proposes(JudgeCase):
    def test_a_turn_ends_and_the_sidecar_is_called_once(self):
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text("I will keep the public API unchanged.")),
                user("Keep the public API unchanged.", "u-1"),
            ]
        )
        self.assertIsNone(self.run_hook("Stop"))
        stored = self.proposals()
        self.assertEqual(len(stored), 1)
        entry = stored[0]
        self.assertEqual(entry["kind"], "proposal")
        self.assertEqual(entry["record"], "invented")
        self.assertEqual(entry["agent"], "claude-code")
        self.assertEqual(entry["session"], SESSION)
        self.assertEqual(entry["message_id"], "u-1")
        self.assertEqual(entry["answer"]["kind"], "constraint")
        self.assertEqual(entry["answer"]["reading"], "The public API stays unchanged.")
        words = list(entries(self.ledgers / "words.jsonl"))
        self.assertEqual([w["text"] for w in words], ["Keep the public API unchanged."])
        self.assertFalse((self.ledgers / "readings.jsonl").exists())

    def test_a_card_without_a_reading_is_an_abstention(self):
        """A level and no reading cannot become a card, so the answer is kept as an abstention
        naming why."""
        self.mode("no_reading")
        self.write_transcript([user("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        answer = self.proposals()[0]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("without a reading", answer["abstain_reason"])

    def test_a_call_with_neither_a_limit_nor_a_deadline_uses_the_configured_time(self):
        text = "Keep the public API unchanged."
        message = Message(
            "own",
            text,
            hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "claude-code",
            SESSION,
            "u-1",
            "2031-01-02T03:04:05.000Z",
            "typed",
        )
        answer = judge_module.judge_message(
            self.home,
            {"name": "invented", "ledgers": self.ledgers},
            SESSION,
            message,
            self.transcript,
        )
        self.assertEqual(answer["kind"], "constraint")

    def test_the_input_follows_the_contract(self):
        long_text = "A" * 5000
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text(long_text)),
                user("Keep the public API unchanged.", "u-1"),
            ]
        )
        self.run_hook("Stop")
        sent = self.last_input()
        self.assertEqual(sent["message"]["text"], "Keep the public API unchanged.")
        self.assertEqual(sent["message"]["agent"], "claude-code")
        self.assertEqual(sent["message"]["session"], SESSION)
        self.assertEqual(sent["message"]["record_id"], "invented")
        self.assertEqual(sent["message"]["origin_class"], "own")
        self.assertEqual(sent["message"]["message_id"], "u-1")
        self.assertEqual(sent["message"]["time"], "2031-01-02T03:04:05.000Z")
        self.assertEqual(len(sent["context"]["previous_agent_message"]), 4000)
        self.assertEqual(sent["record"]["items"], [])
        self.assertNotIn("last_restated", sent["record"])
        self.assertEqual(sent["conventions"]["reading_limit"], 110)
        self.assertIn("(?P<entry>", sent["conventions"]["marker"])
        self.assertIn("同意", sent["conventions"]["agreement"]["confirm"])
        self.assertIn("不认可", sent["conventions"]["agreement"]["reject"])
        self.assertEqual(
            sent["conventions"]["restatement_phrases"], ["我这样理解", "I read this as"]
        )
        self.assertNotIn("answered_question", sent["context"])

    def test_previous_agent_message_holds_the_agent_text_before_the_message(self):
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text("First turn.")),
                user("Keep the public API unchanged.", "u-1"),
                {
                    "type": "assistant",
                    "uuid": "a-2",
                    "sessionId": SESSION,
                    "timestamp": "2031-01-02T03:04:06.000Z",
                    "message": {
                        "role": "assistant",
                        "model": "m",
                        "content": [{"type": "text", "text": "Second turn."}],
                    },
                },
                user("Second message.", "u-2"),
            ]
        )
        self.run_hook("Stop")
        sent = self.last_input()
        self.assertEqual(sent["message"]["text"], "Second message.")
        self.assertEqual(sent["context"]["previous_agent_message"], "Second turn.")

    def test_a_control_reply_is_judged_with_its_question(self):
        wrap = questions.tool(
            "mcp__ccd_turn__wrap_up",
            {"recap": "Done.", "ask": "Publish the draft?", "actions": [{"label": "Yes, publish"}]},
            tool_id="toolu_9",
        )
        self.write_transcript(
            [
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-2", wrap),
                {
                    "type": "user",
                    "uuid": "r-1",
                    "sessionId": SESSION,
                    "timestamp": "2031-01-02T03:04:06.000Z",
                    "message": {
                        "role": "user",
                        "content": [
                            {"type": "tool_result", "tool_use_id": "toolu_9", "content": "shown"}
                        ],
                    },
                },
                user("Yes, publish", "u-3"),
            ]
        )
        self.run_hook("Stop")
        sent = self.last_input()
        self.assertEqual(sent["message"]["text"], "Yes, publish")
        self.assertEqual(sent["message"]["origin_class"], "control_reply")
        self.assertEqual(sent["message"]["question"], "Publish the draft?")
        self.assertEqual(sent["context"]["answered_question"], "Publish the draft?")
        self.assertEqual(sent["context"]["previous_agent_message"], "Publish the draft?")

    def test_last_restated_names_the_last_marked_restatement(self):
        self.write_transcript(
            [
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-1", questions.text("我这样理解：接口不变。[D-1 v1]")),
                user("Yes", "u-2"),
            ]
        )
        self.run_hook("Stop")
        sent = self.last_input()
        self.assertEqual(sent["record"]["last_restated"]["entry"], "D-1")
        self.assertEqual(sent["record"]["last_restated"]["version"], 1)
        self.assertEqual(sent["record"]["last_restated"]["messages_ago"], 0)

    def test_an_agreement_answer_not_on_the_record_becomes_an_abstention(self):
        self.mode("confirm")
        self.write_transcript(
            [
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-1", questions.text("我这样理解：接口不变。[D-1 v1]")),
                user("Sounds right", "u-2"),
            ]
        )
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("agree", answer["abstain_reason"])

    def test_an_agreement_answer_without_a_restatement_becomes_an_abstention(self):
        self.mode("confirm")
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("restatement", answer["abstain_reason"])

    def test_a_confirm_that_the_agree_list_holds_is_kept(self):
        self.mode("confirm")
        self.write_transcript(
            [
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-1", questions.text("我这样理解：接口不变。[D-1 v1]")),
                {
                    "type": "assistant",
                    "uuid": "a-2",
                    "sessionId": SESSION,
                    "timestamp": "2031-01-02T03:04:06.000Z",
                    "message": {
                        "role": "assistant",
                        "model": "m",
                        "content": [{"type": "text", "text": "Understood."}],
                    },
                },
                user("同意", "u-3"),
            ]
        )
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "confirm")
        self.assertEqual(answer["target"], {"entry": "D-1", "version": 1})

    def test_a_confirm_in_another_letter_case_is_kept(self):
        self.mode("confirm")
        self.write_transcript(
            [
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-1", questions.text("我这样理解：接口不变。[D-1 v1]")),
                {
                    "type": "assistant",
                    "uuid": "a-2",
                    "sessionId": SESSION,
                    "timestamp": "2031-01-02T03:04:06.000Z",
                    "message": {
                        "role": "assistant",
                        "model": "m",
                        "content": [{"type": "text", "text": "Understood."}],
                    },
                },
                user("yes", "u-3"),
            ]
        )
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "confirm")
        self.assertEqual(answer["target"], {"entry": "D-1", "version": 1})

    def test_the_stub_reads_a_non_ascii_message_under_an_ascii_stdout_encoding(self):
        self.mode("confirm")
        self.write_transcript(
            [
                user("接口不变。", "u-1"),
                questions.assistant("a-1", questions.text("我这样理解：接口不变。[D-1 v1]")),
            ]
        )
        with mock.patch.dict(os.environ, {"PYTHONIOENCODING": "ascii"}):
            self.run_hook("Stop")
        self.assertEqual(self.last_input()["message"]["text"], "接口不变。")

    def test_no_judge_writes_no_proposals(self):
        self.configure(judge=False)
        self.run_hook("Stop")
        self.assertFalse((self.ledgers / "proposals.jsonl").exists())
        self.assertTrue((self.ledgers / "words.jsonl").exists())

    def test_only_relayed_messages_are_not_judged(self):
        self.write_transcript([user("Forwarded text.", "u-1", origin={"kind": "peer"})])
        self.run_hook("Stop")
        self.assertFalse((self.ledgers / "proposals.jsonl").exists())
        self.assertFalse((self.bin / "last_input.json").exists())

    def test_a_second_stop_for_the_same_message_stores_one_entry(self):
        self.run_hook("Stop")
        self.run_hook("Stop")
        self.assertEqual(len(self.proposals()), 1)

    def test_a_form_reply_uses_the_last_group_not_the_last_item(self):
        # store_words splits a form answer into one Message per sub-question, all sharing the same
        # message_id and timestamp. The sidecar should receive the last sub-question's Message;
        # the proposal entry must name that sub-question, not an earlier one.
        ask = questions.tool(
            "AskUserQuestion",
            {
                "questions": [
                    {"question": "First question?"},
                    {"question": "Second question?"},
                ]
            },
            tool_id="toolu_form",
        )
        self.write_transcript(
            [
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-2", ask),
                {
                    "type": "user",
                    "uuid": "r-2",
                    "sessionId": SESSION,
                    "timestamp": "2031-01-02T03:04:06.000Z",
                    "message": {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": "toolu_form",
                                "content": "shown",
                            }
                        ],
                    },
                    "toolUseResult": {
                        "answers": {
                            "First question?": "Answer one",
                            "Second question?": "Answer two",
                        }
                    },
                },
            ]
        )
        self.run_hook("Stop")
        sent = self.last_input()
        # The last group by (message_id, timestamp, source) is taken; both sub-questions share
        # the same group, so the last item in that group carries "Second question?".
        self.assertEqual(sent["message"]["question"], "Second question?")
        self.assertEqual(sent["message"]["text"], "Answer two")

    def test_the_previous_message_of_a_missing_transcript_is_none(self):
        from symphron.extraction import claude_code_previous_message

        self.assertIsNone(
            claude_code_previous_message(self.transcript.with_name("gone"), "u-1", 4000)
        )

    def test_a_missing_command_is_an_abstention(self):
        self.stub.unlink()
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("command", answer["abstain_reason"])
        status = json.loads((self.ledgers / "status" / f"{SESSION}.json").read_text())
        self.assertEqual(status["state"], "done")

    def test_a_failing_sidecar_is_an_abstention(self):
        self.mode("fail")
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("exit", answer["abstain_reason"])

    def test_output_outside_the_contract_is_an_abstention(self):
        self.mode("noise")
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("JSON", answer["abstain_reason"])

    def test_json_that_is_not_an_object_is_an_abstention(self):
        for raw in (["constraint"], "constraint", 3, None):
            with self.subTest(raw=raw):
                answer = judge_module._answer_from(raw)
                self.assertEqual(answer["kind"], "ambiguous")
                self.assertEqual(answer["abstain_reason"], "output is not a JSON object")

    def test_a_deadline_already_passed_abstains_without_running_the_sidecar(self):
        import time

        text = "Keep the public API unchanged."
        message = Message(
            "own",
            text,
            hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "claude-code",
            SESSION,
            "u-1",
            "2031-01-02T03:04:05.000Z",
            "typed",
        )
        answer = judge_module.judge_message(
            self.home,
            {"name": "invented", "ledgers": self.ledgers},
            SESSION,
            message,
            self.transcript,
            deadline=time.monotonic() - 1,
        )
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("deadline reached before the judge ran", answer["abstain_reason"])
        self.assertFalse((self.bin / "calls").exists())

    def test_a_slow_sidecar_is_stopped_and_recorded_as_an_abstention(self):
        self.mode("sleep")
        (self.home / "config.toml").write_text(
            (self.home / "config.toml")
            .read_text()
            .replace("timeout_seconds = 2", "timeout_seconds = 0.5"),
            encoding="utf-8",
        )
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("deadline", answer["abstain_reason"])

    def test_a_slow_sidecar_takes_every_process_it_started_with_it(self):
        import signal
        import time

        self.mode("child")
        (self.home / "config.toml").write_text(
            (self.home / "config.toml")
            .read_text()
            .replace("timeout_seconds = 2", "timeout_seconds = 1.0"),
            encoding="utf-8",
        )
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("deadline", answer["abstain_reason"])
        pid = int((self.bin / "child.pid").read_text())
        deadline = time.monotonic() + 5
        while True:
            try:
                os.kill(pid, signal.SIGKILL if time.monotonic() >= deadline else 0)
            except ProcessLookupError:
                break
            if time.monotonic() >= deadline:
                self.fail(f"the sidecar's child process {pid} still runs after the deadline")
            time.sleep(0.05)

    def test_a_malformed_judge_table_keeps_the_update_and_records_the_fault(self):
        (self.home / "config.toml").write_text(
            (self.home / "config.toml").read_text().replace('command = "', "command = 5\n# "),
            encoding="utf-8",
        )
        self.run_hook("Stop")
        self.assertEqual(
            [w["text"] for w in entries(self.ledgers / "words.jsonl")],
            ["Keep the public API unchanged."],
        )
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("judge", answer["abstain_reason"].lower())


if __name__ == "__main__":
    unittest.main()
