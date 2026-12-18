"""The message the judge picks from the words ledger, across sessions and over a rewritten
record, and a sidecar answer whose kind is not text; on invented records only."""

import json
import sys
import unittest

import test_judge_proposals as judge_tests

from symphron.delivery import handle

SESSION = judge_tests.SESSION
OTHER = "session-b"


class JudgePick(judge_tests.JudgeCase):
    def write_other(self, records):
        path = self.transcript.parent / f"{OTHER}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        return path

    def other_hook(self, path):
        payload = {
            "hook_event_name": "Stop",
            "session_id": OTHER,
            "transcript_path": str(path),
            "cwd": "/tmp",
        }
        return handle(payload, self.home, today="2031-01-02")

    def calls(self):
        return (self.bin / "calls").read_text(encoding="utf-8").count("call")

    def test_a_message_stored_by_another_sessions_turn_end_is_judged_at_its_own(self):
        self.configure(sessions=(SESSION, OTHER))
        self.write_transcript([judge_tests.user("Keep the public API unchanged.", "a-1")])
        other = self.write_other(
            [judge_tests.user("Use the blue template.", "b-1", sessionId=OTHER)]
        )
        self.run_hook("Stop")
        self.assertEqual(
            [(p["session"], p["message_id"]) for p in self.proposals()], [(SESSION, "a-1")]
        )
        self.other_hook(other)
        by_session = {p["session"]: p for p in self.proposals()}
        self.assertEqual(sorted(by_session), sorted([SESSION, OTHER]))
        self.assertEqual(by_session[OTHER]["message_id"], "b-1")
        self.assertEqual(by_session[OTHER]["answer"]["kind"], "constraint")
        self.assertEqual(self.calls(), 2)

    def test_a_later_stop_does_not_run_the_sidecar_again_for_a_proposed_message(self):
        self.write_transcript([judge_tests.user("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        self.assertEqual(self.calls(), 1)
        # rewritten with a record in front, so the bytes at the cursor no longer match and the
        # record is read again from its start
        self.write_transcript(
            [
                judge_tests.questions.assistant("a-0", judge_tests.questions.text("Earlier turn.")),
                judge_tests.user("Keep the public API unchanged.", "u-1"),
            ]
        )
        self.run_hook("Stop")
        self.assertEqual(self.calls(), 1)
        self.assertEqual(len(self.proposals()), 1)

    def test_a_latest_word_missing_a_field_the_judge_needs_is_a_failure_not_skipped(self):
        from symphron.record import append

        self.write_transcript([judge_tests.user("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        self.assertEqual(self.calls(), 1)
        broken = {
            "kind": "words",
            "source": "own",
            "text": "Use the blue template.",
            "sha256": "0" * 64,
            "agent": "claude-code",
            "session": SESSION,
            "message_id": "u-2",
            "timestamp": "2031-01-02T03:04:09.000Z",
            "redacted": 0,
        }
        append(self.ledgers / "words.jsonl", [broken])
        self.run_hook("Stop")
        status = json.loads((self.ledgers / "status" / f"{SESSION}.json").read_text())
        self.assertIn("proposal_error", status)
        self.assertEqual(len(self.proposals()), 1)
        self.assertEqual(self.calls(), 1)

    def test_a_kind_that_is_not_text_is_an_abstention_and_the_update_stays_done(self):
        self.stub.write_text(
            f"#!{sys.executable}\n"
            "import json, sys\n"
            "json.loads(sys.stdin.read())\n"
            "print(json.dumps({'kind': ['task'], 'target': None, 'reading': 'A reading.',\n"
            "  'language': 'en', 'confidence': 0.9, 'evidence_span': '',\n"
            "  'abstain_reason': None}))\n",
            encoding="utf-8",
        )
        self.write_transcript([judge_tests.user("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        entry = self.proposals()[0]
        self.assertEqual(entry["answer"]["kind"], "ambiguous")
        self.assertIn("unknown kind", entry["answer"]["abstain_reason"])
        status = json.loads((self.ledgers / "status" / f"{SESSION}.json").read_text())
        self.assertEqual(set(status), {"state", "updated_at", "behind", "missing", "waiting"})
        self.assertEqual(status["state"], "done")


if __name__ == "__main__":
    unittest.main()
