"""The Claude Code hook's projection states its times as the person's clock on this host shows
them; on invented records only."""

import json
import unittest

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
            f"The person's message of this turn arrived at 2031-01-02 00:00:00{OFFSET}, "
            "this host's local time.",
        )
        self.assertTrue(lines[1].startswith("Ledgers not updated yet"), lines[1])

    def test_a_failed_projection_still_says_the_time(self):
        (self.ledgers / "items.jsonl").unlink()
        for event, more, first in (
            ("UserPromptSubmit", {}, "The person's message of this turn arrived at"),
            ("SessionStart", {"source": "compact"}, "The session was compacted"),
        ):
            with self.subTest(event=event):
                lines = self.context(event, "2031-01-01T18:15:00Z", **more).splitlines()
                self.assertTrue(lines[0].startswith(first), lines[0])
                failed = lines[1:] if event == "UserPromptSubmit" else lines[2:]
                self.assertTrue(failed[0].startswith("symphron: the projection failed"), failed)
                if event == "SessionStart":
                    self.assertTrue(lines[1].startswith("This projection was made at"), lines[1])

    def test_each_time_takes_the_offset_of_its_own_date(self):
        self.context("Stop", "2031-01-15T17:00:00Z", zone=SEASONAL)
        context = self.context("UserPromptSubmit", "2031-07-01T16:00:00Z", zone=SEASONAL)
        self.assertIn("arrived at 2031-07-01 12:00:00-04:00,", context)
        self.assertIn("Ledgers updated 2031-01-15 12:00:00-05:00.", context)

    def test_a_stamp_the_local_clock_cannot_show(self):
        (self.ledgers / "status").mkdir(parents=True)
        (self.ledgers / "status" / f"{SESSION}.json").write_text(
            json.dumps({"state": "done", "updated_at": "0001-01-01T00:00:00Z"}),
            encoding="utf-8",
        )
        context = self.context("UserPromptSubmit", "2031-01-01T18:15:00Z", zone=SEASONAL)
        self.assertEqual(context.splitlines()[1], "Ledgers updated 0001-01-01T00:00:00Z.")

    def test_a_compacted_session_says_when_the_projection_was_made(self):
        lines = self.context("SessionStart", "2031-01-01T18:15:00Z", source="compact").splitlines()
        self.assertIn("replaced", lines[0])
        self.assertEqual(
            lines[1],
            f"This projection was made at 2031-01-02 00:00:00{OFFSET}, this host's local time.",
        )

    def test_the_ledger_update_in_local_time(self):
        self.context("Stop", "2031-01-01T18:00:00Z")
        self.assertEqual(self.status()["updated_at"], "2031-01-01T18:00:00Z")
        context = self.context("UserPromptSubmit", "2031-01-01T18:15:00Z")
        self.assertIn(f"Ledgers updated 2031-01-01 23:45:00{OFFSET}.", context)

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
                f"A ledger update started at 2031-01-01 23:45:00{OFFSET} and has not finished",
            ),
        ):
            with self.subTest(state=status["state"]):
                path.write_text(json.dumps(status), encoding="utf-8")
                self.assertIn(said, self.context("UserPromptSubmit", "2031-01-01T18:15:00Z"))

    def test_a_status_time_the_hook_did_not_stamp(self):
        (self.ledgers / "status").mkdir(parents=True)
        (self.ledgers / "status" / f"{SESSION}.json").write_text(
            json.dumps({"state": "done", "updated_at": "yesterday evening"}),
            encoding="utf-8",
        )
        self.assertIn(
            "Ledgers updated yesterday evening.",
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


if __name__ == "__main__":
    unittest.main()
