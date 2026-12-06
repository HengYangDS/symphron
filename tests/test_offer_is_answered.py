"""How an offered control is answered, on invented Claude Code records."""

import unittest

from test_extract_claude_code import SESSION, assistant_tool_use, run_on, user


class OfferIsAnswered(unittest.TestCase):
    run_on = staticmethod(run_on)

    def test_offer_is_answered_only_by_the_message_that_directly_follows_it(self):
        offer = assistant_tool_use(
            "mcp__ccd_turn__wrap_up",
            "t-60",
            {
                "recap": "Draft ready.",
                "ask": "Publish the draft?",
                "actions": [{"label": "Continue"}],
            },
        )
        question = "Which layout?"
        form = assistant_tool_use(
            "AskUserQuestion", "t-61", {"questions": [{"question": question}]}
        )
        answered = user(
            [{"type": "tool_result", "tool_use_id": "t-61", "content": "answered"}],
            "o-1",
            toolUseResult={"answers": {question: "Landscape"}},
        )
        between = {
            "a newer form's answer": [form, answered],
            "a relayed message": [
                user("Please rebase.", "o-2", origin={"kind": "peer", "from": "session-harbor"})
            ],
            "a generated record": [
                user(
                    "<task-notification>done</task-notification>",
                    "o-3",
                    origin={"kind": "task-notification"},
                )
            ],
            "a message whose origin is not stated": [user("Who sent this?", "o-4")],
        }
        for name, records in between.items():
            with self.subTest(between=name):
                result = self.run_on(
                    [offer, *records, user("Continue", "o-9", origin={"kind": "human"})]
                )

                self.assertEqual(
                    [(m.source, m.question) for m in result.messages if m.message_id == "o-9"],
                    [("own", None)],
                )

    def test_newer_form_asked_by_the_agent_withdraws_the_offer(self):
        offer = assistant_tool_use(
            "mcp__ccd_turn__wrap_up",
            "t-64",
            {
                "recap": "Draft ready.",
                "ask": "Publish the draft?",
                "actions": [{"label": "Continue"}],
            },
        )
        shown = user([{"type": "tool_result", "tool_use_id": "t-64", "content": "shown"}], "p-1")
        question = "Which layout?"
        form = assistant_tool_use(
            "AskUserQuestion", "t-65", {"questions": [{"question": question}]}
        )
        typed = user("Continue", "p-9", origin={"kind": "human"})
        answered = user(
            [{"type": "tool_result", "tool_use_id": "t-65", "content": "answered"}],
            "p-2",
            toolUseResult={"answers": {question: "Landscape"}},
        )
        dismissed = user(
            [{"type": "tool_result", "tool_use_id": "t-65", "content": "dismissed"}], "p-3"
        )
        queued = {
            "type": "attachment",
            "uuid": "p-9",
            "sessionId": SESSION,
            "timestamp": "2031-01-02T03:05:00.000Z",
            "attachment": {
                "type": "queued_command",
                "prompt": "Continue",
                "origin": {"kind": "human"},
            },
        }
        sequences = {
            "typed before the form is answered": [typed, answered],
            "typed after the form was dismissed": [dismissed, typed],
            "sent while the agent waited": [queued],
        }
        for name, rest in sequences.items():
            with self.subTest(sequence=name):
                result = self.run_on([offer, shown, form, *rest])

                self.assertEqual(
                    [(m.source, m.question) for m in result.messages if m.message_id == "p-9"],
                    [("own", None)],
                )

    def test_result_of_the_offering_tool_itself_does_not_withdraw_the_offer(self):
        offer = assistant_tool_use(
            "mcp__ccd_turn__wrap_up",
            "t-62",
            {
                "recap": "Draft ready.",
                "ask": "Publish the draft?",
                "actions": [{"label": "Continue"}],
            },
        )
        result_of_the_call = user(
            [{"type": "tool_result", "tool_use_id": "t-62", "content": "shown"}], "o-5"
        )
        result = self.run_on(
            [offer, result_of_the_call, user("Continue", "o-6", origin={"kind": "human"})]
        )

        self.assertEqual(
            [(m.source, m.question) for m in result.messages], [("control", "Publish the draft?")]
        )
