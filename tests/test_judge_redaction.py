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
        self.assertEqual(stored["text"], "use this token: [已遮:github-pat] for the run")
        self.assertEqual(sent["message"]["text"], stored["text"])
        self.assertEqual(sent["message"]["text_sha256"], stored["sha256"])
        # boundary: the raw secret reaches no byte the product writes or sends, in any field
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
        self.assertEqual(previous, "I will use [已遮:github-pat] now.")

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
        # boundary: the raw secret reaches no byte the product writes or sends, in any field
        self.assertNotIn(TOKEN, json.dumps(sent, ensure_ascii=False))
        question = sent["message"]["question"]
        self.assertEqual(question, "Publish the draft with [已遮:github-pat]?")
        self.assertEqual(sent["context"]["answered_question"], question)
        for name in ("proposals.jsonl", "words.jsonl"):
            raw = (self.ledgers / name).read_text(encoding="utf-8")
            self.assertNotIn(TOKEN, raw, name)

    def test_a_message_not_in_the_words_ledger_is_not_judged(self):
        text = "Keep the public API unchanged."
        Message(
            "own",
            text,
            hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "claude-code",
            SESSION,
            "u-1",
            "2031-01-02T03:04:05.000Z",
            "typed",
        )
        result = judge_module.propose(
            self.home,
            {"name": "invented", "ledgers": self.ledgers},
            SESSION,
            self.transcript,
            time.monotonic() + 10,
            "2031-01-02T00:00:00Z",
        )
        self.assertIsNone(result)
        self.assertFalse((self.ledgers / "proposals.jsonl").exists())
        self.assertFalse((self.bin / "last_input.json").exists())

    def test_two_form_answers_whose_questions_redact_alike_get_their_own_proposals(self):
        from symphron.record import store_words

        other = "ghp_" + "Zy3kQ7mN2pL9vR4tW8zB1cD5fG6hJ0aS2dF4"
        messages = [
            Message(
                "control",
                answer,
                hashlib.sha256(answer.encode("utf-8")).hexdigest(),
                "claude-code",
                SESSION,
                "u-form",
                "2031-01-02T03:04:06.000Z",
                "toolUseResult.answers",
                control="AskUserQuestion",
                question=f"use {token}?",
                asked_in="toolu_1",
                index=index,
            )
            for index, (token, answer) in enumerate(zip((TOKEN, other), ("yes", "no"), strict=True))
        ]
        record = {"name": "invented", "ledgers": self.ledgers}
        for message in messages:
            store_words(self.ledgers / "words.jsonl", [message])
            self.assertIsNone(
                judge_module.propose(
                    self.home,
                    record,
                    SESSION,
                    self.transcript,
                    time.monotonic() + 10,
                    "2031-01-02T00:00:00Z",
                )
            )
        self.assertEqual([entry["index"] for entry in self.proposals()], [0, 1])
        # boundary: the raw secret reaches no byte the product writes or sends, in any field
        raw = (self.ledgers / "proposals.jsonl").read_text(encoding="utf-8")
        self.assertNotIn(TOKEN, raw)
        self.assertNotIn(other, raw)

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
        self.assertEqual(payload["context"], {})


if __name__ == "__main__":
    unittest.main()
