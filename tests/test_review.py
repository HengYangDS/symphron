"""Reviewing the judge's proposals in the terminal, on invented records only: the review command
end to end through `main`, with the stub sidecar from `test_judge_proposals`."""

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from test_judge_proposals import SESSION, JudgeCase, questions, user

from symphron.cli import main
from symphron.record import entries


class ReviewCase(JudgeCase):
    """Helpers shared by the review tests; holds no tests of its own."""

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


class Review(ReviewCase):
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


class Measures(ReviewCase):
    def listing(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = main(["proposals", *argv])
        return code, out.getvalue(), err.getvalue()

    def put_reviews(self, rows):
        from symphron.delivery import review as review_module
        from symphron.record import append

        batch = [
            {
                "kind": "review",
                "record": "invented",
                "agent": "claude-code",
                "session": SESSION,
                "message_id": f"m-{index}",
                "time": f"2031-01-02T03:04:0{index}.000Z",
                "sha256": "0" * 64,
                "at": "2031-01-02T04:00:00Z",
                "verdict": verdict,
                "level": None if verdict == "rejected" else "constraint",
                "reading": None if verdict == "rejected" else "r",
                "proposed": {"kind": "constraint", "reading": "r"},
                "level_changed": changed_level,
                "reading_changed": changed_reading,
                "seconds": seconds,
            }
            for index, (verdict, changed_level, changed_reading, seconds) in enumerate(rows, 1)
        ]
        append(self.ledgers / "reviews.jsonl", batch, key=review_module.review_key)

    def test_stats_after_a_review_with_a_card_left(self):
        self.two_cards()
        code, _, err = self.review(["2", "q"])
        self.assertEqual(code, 0, err)
        code, out, err = self.listing("--stats")
        self.assertEqual(code, 0, err)
        self.assertIn("accepted: 1", out)
        self.assertIn("rejected: 0", out)
        self.assertIn("level changed: 1 of 1 (100%)", out)
        self.assertIn("reading changed: 0 of 1 (0%)", out)
        self.assertIn("seconds per card: median", out)
        self.assertIn("waiting: 1 card, 0 abstentions", out)

    def test_stats_median_and_mean_seconds(self):
        self.put_reviews(
            [
                ("accepted", False, False, 1.0),
                ("accepted", True, True, 2.0),
                ("rejected", False, False, 4.0),
            ]
        )
        code, out, err = self.listing("--stats")
        self.assertEqual(code, 0, err)
        self.assertIn("accepted: 2", out)
        self.assertIn("rejected: 1", out)
        self.assertIn("level changed: 1 of 2 (50%)", out)
        self.assertIn("reading changed: 1 of 2 (50%)", out)
        self.assertIn("median 2.0", out)
        self.assertIn("mean 2.3", out)
        self.assertIn("waiting: 0 cards, 0 abstentions", out)

    def test_stats_with_no_reviews_says_so(self):
        code, out, err = self.listing("--stats")
        self.assertEqual(code, 0, err)
        self.assertIn("no review has been stored", out)

    def test_accepted_lists_only_cards_the_body_does_not_quote(self):
        self.two_cards()
        code, _, err = self.review(["", ""])
        self.assertEqual(code, 0, err)
        code, out, err = self.listing("--accepted")
        self.assertEqual(code, 0, err)
        self.assertIn("Also keep the CLI stable.", out)
        self.assertIn("constraint", out)
        self.assertIn("The public API stays unchanged.", out)
        self.assertNotIn("Keep the public API unchanged.", out)

    def test_projection_names_accepted_cards_waiting_for_the_body(self):
        self.two_cards()
        before = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("proposals --accepted", before)
        code, _, err = self.review(["", ""])
        self.assertEqual(code, 0, err)
        after = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("1 accepted card not yet in the body", after)
        self.assertIn("symphron proposals --accepted", after)

    def test_projection_has_no_line_when_the_accepted_card_is_quoted(self):
        self.two_cards()
        code, _, err = self.review(["s", ""])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.reviews()), 1)
        after = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("proposals --accepted", after)


if __name__ == "__main__":
    unittest.main()
