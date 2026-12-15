"""Reviewing the judge's proposals in the terminal, on invented records only: the review command
end to end through `main`, with the stub sidecar from `test_judge_proposals`."""

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from test_judge_proposals import JudgeCase, questions, user

from symphron.cli import main
from symphron.record import entries


class Review(JudgeCase):
    def review(self, answers, *argv):
        """Run `symphron proposals review` giving `answers` (one string per prompt, in order);
        return (exit code, printed output, error output)."""
        given = iter(answers)
        out, err = io.StringIO(), io.StringIO()

        def ask(prompt=""):
            try:
                answer = next(given)
            except StopIteration:
                raise EOFError from None  # input() ends this way at the end of a pipe
            print(prompt + answer)
            return answer

        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            with mock.patch("builtins.input", ask):
                code = main(["proposals", "review", *argv])
        return code, out.getvalue(), err.getvalue()

    def reviews(self):
        path = self.ledgers / "reviews.jsonl"
        return list(entries(path)) if path.exists() else []

    def calls(self):
        path = self.bin / "calls"
        return len(path.read_text().splitlines()) if path.exists() else 0

    def two_cards(self):
        """Two messages, each at the end of its own turn, so the judge proposes for both."""
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text("Noted.")),
                user("Keep the public API unchanged.", "u-1"),
            ]
        )
        self.run_hook("Stop")
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text("Noted.")),
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-2", questions.text("Noted.")),
                user("Also keep the CLI stable.", "u-2"),
            ]
        )
        self.run_hook("Stop")
        self.assertEqual(len(self.proposals()), 2)

    def test_accepting_a_card_as_proposed(self):
        self.two_cards()
        code, out, err = self.review(["", "q"])
        self.assertEqual(code, 0, err)
        self.assertIn("Also keep the CLI stable.", out)
        stored = self.reviews()
        self.assertEqual(len(stored), 1)
        entry = stored[0]
        self.assertEqual(entry["kind"], "review")
        self.assertEqual(entry["message_id"], "u-2")
        self.assertEqual(entry["verdict"], "accepted")
        self.assertEqual(entry["level"], "constraint")
        self.assertEqual(entry["reading"], "The public API stays unchanged.")
        self.assertEqual(
            entry["proposed"], {"kind": "constraint", "reading": "The public API stays unchanged."}
        )
        self.assertFalse(entry["level_changed"])
        self.assertFalse(entry["reading_changed"])
        self.assertIsInstance(entry["seconds"], float)

    def test_changing_the_level_by_its_number(self):
        self.two_cards()
        code, _, err = self.review(["2"])
        self.assertEqual(code, 0, err)
        entry = self.reviews()[0]
        self.assertEqual(entry["verdict"], "accepted")
        self.assertEqual(entry["level"], "task")
        self.assertTrue(entry["level_changed"])
        self.assertFalse(entry["reading_changed"])
        self.assertEqual(entry["reading"], "The public API stays unchanged.")

    def test_rewriting_the_reading(self):
        self.two_cards()
        code, _, err = self.review(["e", "The public API keeps its fields."])
        self.assertEqual(code, 0, err)
        entry = self.reviews()[0]
        self.assertEqual(entry["verdict"], "accepted")
        self.assertEqual(entry["reading"], "The public API keeps its fields.")
        self.assertTrue(entry["reading_changed"])
        self.assertFalse(entry["level_changed"])
        self.assertEqual(entry["level"], "constraint")

    def test_changing_a_level_then_the_reading(self):
        self.two_cards()
        code, _, err = self.review(["5e", "Decide the API shape."])
        self.assertEqual(code, 0, err)
        entry = self.reviews()[0]
        self.assertEqual(entry["level"], "decision")
        self.assertEqual(entry["reading"], "Decide the API shape.")
        self.assertTrue(entry["level_changed"])
        self.assertTrue(entry["reading_changed"])

    def test_an_empty_reading_line_keeps_the_old_reading(self):
        self.two_cards()
        code, _, err = self.review(["5e", ""])
        self.assertEqual(code, 0, err)
        entry = self.reviews()[0]
        self.assertEqual(entry["level"], "decision")
        self.assertEqual(entry["reading"], "The public API stays unchanged.")
        self.assertFalse(entry["reading_changed"])

    def test_rejecting_a_card(self):
        self.two_cards()
        code, _, err = self.review(["r"])
        self.assertEqual(code, 0, err)
        entry = self.reviews()[0]
        self.assertEqual(entry["verdict"], "rejected")
        self.assertIsNone(entry["level"])
        self.assertIsNone(entry["reading"])

    def test_skip_stores_nothing_and_quit_stops(self):
        self.two_cards()
        code, out, err = self.review(["s", "q"])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.reviews(), [])
        self.assertIn("Also keep the CLI stable.", out)
        # both cards come back next time
        code, out, err = self.review(["", ""])
        self.assertEqual(code, 0, err)
        self.assertIn("Also keep the CLI stable.", out)
        self.assertEqual(len(self.reviews()), 2)

    def test_a_reviewed_message_is_not_shown_again(self):
        self.two_cards()
        code, out, err = self.review(["", "q"])
        self.assertEqual(code, 0, err)
        self.assertIn("Also keep the CLI stable.", out)
        code, out, err = self.review(["q"])
        self.assertEqual(code, 0, err)
        self.assertNotIn("Also keep the CLI stable.", out)
        self.assertIn("Keep the public API unchanged.", out)

    def test_an_abstention_for_the_model_not_ready_is_judged_again(self):
        self.mode("not_ready")
        self.write_transcript([user("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        self.assertEqual(len(self.proposals()), 1)
        self.assertIn("model not loaded", self.proposals()[0]["answer"]["abstain_reason"])
        before = self.calls()
        self.mode("proposal")
        code, _, err = self.review([""])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.calls(), before + 1)
        stored = self.proposals()
        self.assertEqual(len(stored), 2)
        self.assertEqual(stored[-1]["kind"], "rejudge")
        self.assertEqual(stored[-1]["answer"]["kind"], "constraint")
        self.assertEqual(self.reviews()[0]["verdict"], "accepted")

    def test_an_abstention_for_another_reason_is_not_judged_again(self):
        self.stub.write_text(
            f"#!{sys.executable}\nimport json, sys\njson.load(sys.stdin)\n"
            'print(json.dumps({"kind": "ambiguous", "target": None, "reading": None,'
            '"language": "unknown", "confidence": 0.0, "evidence_span": "",'
            '"abstain_reason": "output is not JSON"}))\n',
            encoding="utf-8",
        )
        self.write_transcript([user("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        before = self.calls()
        code, out, err = self.review([])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.calls(), before)
        self.assertEqual(len(self.proposals()), 1)
        self.assertIn("waiting", out.lower())


if __name__ == "__main__":
    unittest.main()
