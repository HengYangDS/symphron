"""The Claude Code hook's projection states its times as the person's clock on this host shows
them; on invented records only."""

import json
import unittest

import test_extract_claude_code as claude_code
import test_questions as questions
from local_zone import OFFSET, SEASONAL, ZONE, local_zone
from test_hook import SESSION, HookCase

from symphron.delivery import handle


class LocalTime(HookCase):
    """The projection states its times as the person's clock on this host shows them."""

    def context(self, event, at, zone=ZONE, **more):
        payload = {
            "hook_event_name": event,
            "session_id": SESSION,
            "transcript_path": str(self.transcript),
            "cwd": "/tmp",
        } | more
        with local_zone(zone):
            output = handle(payload, self.home, today="2031-01-02", now=at)
        return output["hookSpecificOutput"]["additionalContext"] if output else None

    def test_a_prompt_says_when_its_message_arrived(self):
        lines = self.context("UserPromptSubmit", "2031-01-01T18:15:00Z").splitlines()
        self.assertEqual(
            lines[0],
            f"This message arrived 2031-01-02 00:00:00{OFFSET}, local time. Session {SESSION}. "
            "This replaces any earlier projection.",
        )
        self.assertTrue(lines[1].startswith("Record invented"), lines[1])

    def test_a_failed_projection_still_says_the_time(self):
        (self.ledgers / "items.jsonl").unlink()
        for event, more, first in (
            ("UserPromptSubmit", {}, "This message arrived 2031-01-02"),
            ("SessionStart", {"source": "compact"}, "Made 2031-01-02"),
        ):
            with self.subTest(event=event):
                lines = self.context(event, "2031-01-01T18:15:00Z", **more).splitlines()
                self.assertTrue(lines[0].startswith(first), lines[0])
                self.assertTrue(lines[1].startswith("symphron: the projection failed"), lines[1])

    def test_each_time_takes_the_offset_of_its_own_date(self):
        self.failed_at("2031-01-15T17:00:00Z")
        context = self.context("UserPromptSubmit", "2031-07-01T16:00:00Z", zone=SEASONAL)
        self.assertIn("arrived 2031-07-01 12:00:00-04:00,", context)
        self.assertIn("Ledger update failed at 2031-01-15 12:00:00-05:00: odd.", context)

    def failed_at(self, stamp):
        path = self.ledgers / "status" / f"{SESSION}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        status = {"state": "failed", "failed_at": stamp, "error": "odd"}
        path.write_text(json.dumps(status), encoding="utf-8")

    def test_a_stamp_the_local_clock_cannot_show(self):
        self.failed_at("0001-01-01T00:00:00Z")
        context = self.context("UserPromptSubmit", "2031-01-01T18:15:00Z", zone=SEASONAL)
        self.assertEqual(
            context.splitlines()[1], "Ledger update failed at 0001-01-01T00:00:00Z: odd."
        )

    def test_a_compacted_session_says_when_the_projection_was_made(self):
        lines = self.context("SessionStart", "2031-01-01T18:15:00Z", source="compact").splitlines()
        self.assertEqual(
            lines[0],
            f"Made 2031-01-02 00:00:00{OFFSET}, local time. Session {SESSION}. The session was "
            "compacted: this replaces every earlier projection.",
        )

    def test_an_update_that_went_well_is_not_told(self):
        self.context("Stop", "2031-01-01T18:00:00Z")
        self.assertEqual(self.status()["updated_at"], "2031-01-01T18:00:00Z")
        context = self.context("UserPromptSubmit", "2031-01-01T18:15:00Z")
        self.assertNotIn("updated", context)

    def test_a_failed_and_an_unfinished_update_in_local_time(self):
        (self.ledgers / "status").mkdir(parents=True)
        path = self.ledgers / "status" / f"{SESSION}.json"
        for status, said in (
            (
                {
                    "state": "failed",
                    "failed_at": "2031-01-01T18:00:00Z",
                    "error": "invented",
                },
                f"Ledger update failed at 2031-01-01 23:45:00{OFFSET}: invented.",
            ),
            (
                {"state": "running", "started_at": "2031-01-01T18:00:00Z"},
                f"The ledger update started at 2031-01-01 23:45:00{OFFSET} has not finished.",
            ),
        ):
            with self.subTest(state=status["state"]):
                path.write_text(json.dumps(status), encoding="utf-8")
                self.assertIn(said, self.context("UserPromptSubmit", "2031-01-01T18:15:00Z"))

    def test_an_update_that_may_still_run_is_no_trouble(self):
        (self.ledgers / "status").mkdir(parents=True)
        path = self.ledgers / "status" / f"{SESSION}.json"
        running = {"state": "running", "started_at": "2031-01-01T18:14:50Z"}
        path.write_text(json.dumps(running), encoding="utf-8")
        for now, told in (
            ("2031-01-01T18:14:49Z", False),
            ("2031-01-01T18:15:00Z", False),
            ("2031-01-01T18:15:05Z", True),
        ):
            context = self.context("UserPromptSubmit", now) or ""
            self.assertEqual("has not finished" in context, told, now)

    def test_a_status_time_the_hook_did_not_stamp(self):
        self.failed_at("yesterday evening")
        self.assertIn(
            "Ledger update failed at yesterday evening: odd.",
            self.context("UserPromptSubmit", "2031-01-01T18:15:00Z"),
        )

    def test_waiting_control_questions_are_counted_in_the_projection(self):
        (self.ledgers / "status").mkdir(parents=True)
        (self.ledgers / "status" / f"{SESSION}.json").write_text(
            json.dumps({"state": "done", "updated_at": "2031-01-01T18:00:00Z", "waiting": 2}),
            encoding="utf-8",
        )
        context = self.context("UserPromptSubmit", "2031-01-01T18:15:00Z")
        self.assertIn("2 control questions wait", context)

    def test_waiting_counts_each_control_question_of_a_reply(self):
        form = {
            "questions": [
                {"question": "Keep it?", "header": "Scope", "options": [{"label": "Yes"}]},
                {"question": "Ship it?", "header": "When", "options": [{"label": "Yes"}]},
            ]
        }
        self.write_transcript(
            [
                claude_code.user(
                    "Keep the public API unchanged.",
                    "u-1",
                    origin={"kind": "human"},
                    promptSource="typed",
                ),
                questions.assistant("a-1", questions.tool("AskUserQuestion", form)),
            ]
        )
        self.assertIsNone(self.run_hook("Stop"))
        self.assertEqual(self.status()["waiting"], 2)
        context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("2 control questions wait", context)


if __name__ == "__main__":
    unittest.main()
