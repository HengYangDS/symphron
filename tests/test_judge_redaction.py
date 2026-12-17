"""The judge's input holds no raw secret: the judged message, its question and the previous
agent turn reach the sidecar redacted, on invented records only."""

import hashlib
import json
import time
import unittest

import test_judge_proposals as judge_tests
import test_questions as questions

from symphron.delivery import judge as judge_module
from symphron.extraction import Message
from symphron.record import entries

SESSION = judge_tests.SESSION
user = judge_tests.user
# An invented token in the shape of a GitHub personal access token; it grants nothing.
TOKEN = "ghp_" + "Xy3kQ7mN2pL9vR4tW8zB1cD5fG6hJ0aS2dF4"


class RedactedJudge(judge_tests.JudgeCase):
    def test_a_judged_message_holding_a_secret_reaches_the_sidecar_redacted(self):
        self.write_transcript([user(f"use this token: {TOKEN} for the run", "u-1")])
        self.run_hook("Stop")
        sent = self.last_input()
        stored = next(iter(entries(self.ledgers / "words.jsonl")))
        self.assertNotIn(TOKEN, stored["text"])
        self.assertEqual(sent["message"]["text"], stored["text"])
        self.assertEqual(sent["message"]["text_sha256"], stored["sha256"])
        self.assertNotIn(TOKEN, json.dumps(sent, ensure_ascii=False))
        proposal = self.proposals()[0]
        self.assertEqual(proposal["sha256"], stored["sha256"])
        raw = (self.ledgers / "proposals.jsonl").read_text(encoding="utf-8")
        self.assertNotIn(TOKEN, raw)

    def test_the_previous_agent_turn_reaches_the_sidecar_redacted(self):
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text(f"I will use {TOKEN} now.")),
                user("Keep the public API unchanged.", "u-1"),
            ]
        )
        self.run_hook("Stop")
        previous = self.last_input()["context"]["previous_agent_message"]
        self.assertNotIn(TOKEN, previous)
        self.assertIn("github-pat", previous)
        self.assertTrue(previous.startswith("I will use "))

    def test_a_control_reply_question_holding_a_secret_is_judged_redacted(self):
        ask = f"Publish the draft with {TOKEN}?"
        wrap = questions.tool(
            "mcp__ccd_turn__wrap_up",
            {"recap": "Done.", "ask": ask, "actions": [{"label": "Yes, publish"}]},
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
        self.assertNotIn(TOKEN, json.dumps(sent, ensure_ascii=False))
        question = sent["message"]["question"]
        self.assertIn("github-pat", question)
        self.assertEqual(sent["context"]["answered_question"], question)
        for name in ("proposals.jsonl", "words.jsonl"):
            raw = (self.ledgers / name).read_text(encoding="utf-8")
            self.assertNotIn(TOKEN, raw, name)

    def test_a_previous_turn_is_left_out_when_the_deadline_has_passed(self):
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text("First turn.")),
                user("Keep the public API unchanged.", "u-1"),
            ]
        )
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
        payload = judge_module._payload(
            {"name": "invented", "ledgers": self.ledgers},
            SESSION,
            message,
            self.transcript,
            deadline=time.monotonic() - 1,
        )
        self.assertNotIn("previous_agent_message", payload["context"])


if __name__ == "__main__":
    unittest.main()
