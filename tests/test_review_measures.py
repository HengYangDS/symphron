"""The review's measures and accepted cards on invented records: `--stats`, `--accepted` and the
line the projection carries for accepted cards the body does not quote."""

import io
import os
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from test_judge_proposals import SESSION, questions, user
from test_review import ReviewCase

from symphron.cli import main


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

    def test_stats_before_any_review_counts_what_waits(self):
        self.two_cards()
        code, out, err = self.listing("--stats")
        self.assertEqual(code, 0, err)
        self.assertIn("accepted: 0", out)
        self.assertIn("waiting: 2 cards, 0 abstentions", out)

    def test_stats_median_of_an_even_count_averages_the_middle_two(self):
        self.put_reviews(
            [
                ("accepted", False, False, 1.0),
                ("accepted", False, False, 2.0),
                ("rejected", False, False, 5.0),
                ("rejected", False, False, 8.0),
            ]
        )
        code, out, err = self.listing("--stats")
        self.assertEqual(code, 0, err)
        self.assertIn("median 3.5", out)
        self.assertIn("mean 4.0 (4)", out)

    def test_stats_counts_abstentions_still_waiting(self):
        self.mode("no_reading")
        self.write_transcript([user("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        self.assertEqual(self.proposals()[0]["answer"]["kind"], "ambiguous")
        code, out, err = self.listing("--stats")
        self.assertEqual(code, 0, err)
        self.assertIn("waiting: 0 cards, 1 abstentions", out)

    def test_accepted_lists_only_cards_the_body_does_not_quote(self):
        self.two_cards()
        code, _, err = self.review(["", ""])
        self.assertEqual(code, 0, err)
        code, out, err = self.listing("--accepted")
        self.assertEqual(code, 0, err)
        self.assertEqual(
            out,
            "invented:\n"
            "  constraint: The public API stays unchanged.\n"
            "    message: 'Also keep the CLI stable.'\n",
        )

    def notes(self, context):
        """The status lines a projection carries between its ledger line and its record."""
        lines = context.splitlines()
        start = next(i for i, line in enumerate(lines) if line.startswith("Ledgers updated "))
        end = next(i for i, line in enumerate(lines) if line.startswith("Record "))
        return lines[start + 1 : end]

    def test_projection_names_accepted_cards_waiting_for_the_body(self):
        self.two_cards()
        before = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(self.notes(before), [])
        code, _, err = self.review(["", ""])
        self.assertEqual(code, 0, err)
        after = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(
            self.notes(after),
            [
                "1 accepted card not yet in the body; `symphron proposals --accepted` lists them"
                " to write."
            ],
        )

    def test_projection_has_no_line_when_the_accepted_card_is_quoted(self):
        self.two_cards()
        code, _, err = self.review(["s", ""])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.reviews()), 1)
        after = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(self.notes(after), [])

    def test_accepted_keeps_a_card_whose_quote_two_messages_share(self):
        """The longer message keeps a quote the shorter one also holds, since the quote names
        neither; the shorter message is part of the longer one, so the quote clears it."""
        self.body.write_text(
            "### D-1 · decision · active\n\n"
            "- Words: 「Publish the draft」\n"
            "- Reading: The draft is published on acceptance.\n",
            encoding="utf-8",
        )
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text("Noted.")),
                user("Publish the draft after the checks.", "u-1"),
            ]
        )
        self.run_hook("Stop")
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text("Noted.")),
                user("Publish the draft after the checks.", "u-1"),
                questions.assistant("a-2", questions.text("Noted.")),
                user("Publish the draft", "u-2"),
            ]
        )
        self.run_hook("Stop")
        code, _, err = self.review(["", ""])
        self.assertEqual(code, 0, err)
        code, out, err = self.listing("--accepted")
        self.assertEqual(code, 0, err)
        self.assertEqual(
            out,
            "invented:\n"
            "  constraint: The public API stays unchanged.\n"
            "    message: 'Publish the draft after the checks.'\n",
        )

    def test_a_repeated_message_is_cleared_by_a_quote_in_it(self):
        self.body.write_text(
            "### D-1 · decision · active\n\n"
            "- Words: 「Publish the draft」\n"
            "- Reading: The draft is published on acceptance.\n",
            encoding="utf-8",
        )
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text("Noted.")),
                user("Publish the draft.", "u-1"),
            ]
        )
        self.run_hook("Stop")
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text("Noted.")),
                user("Publish the draft.", "u-1"),
                questions.assistant("a-2", questions.text("Noted.")),
                user("Publish the draft.", "u-2"),
            ]
        )
        self.run_hook("Stop")
        code, _, err = self.review(["", ""])
        self.assertEqual(code, 0, err)
        code, out, err = self.listing("--accepted")
        self.assertEqual(code, 0, err)
        self.assertIn("no accepted card is waiting", out)

    def test_a_card_whose_message_is_not_stored_stays_waiting(self):
        self.two_cards()
        code, _, err = self.review(["", ""])
        self.assertEqual(code, 0, err)
        (self.ledgers / "words.jsonl").unlink()
        code, out, err = self.listing("--accepted")
        self.assertEqual(code, 0, err)
        self.assertEqual(out.count("message: not stored"), 2)

    def test_a_damaged_reviews_ledger_is_reported_in_each_mode(self):
        self.two_cards()
        code, _, err = self.review(["", ""])
        self.assertEqual(code, 0, err)
        path = self.ledgers / "reviews.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        lines[0] = '{"kind": "review"}\n'
        path.write_text("".join(lines), encoding="utf-8")
        for mode in ("--stats", "--accepted"):
            with self.subTest(mode=mode):
                code, out, err = self.listing(mode)
                self.assertEqual((code, out), (1, ""))
                self.assertEqual(err, f"symphron proposals: {path}: line 1 is not a ledger entry\n")

    def test_a_rejudged_message_is_listed_once(self):
        self.mode("not_ready")
        self.write_transcript([user("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        self.mode("proposal")
        code, _, err = self.review([""])
        self.assertEqual(code, 0, err)
        code, out, err = self.listing()
        self.assertEqual(code, 0, err)
        self.assertEqual(
            out,
            "invented:\n"
            "[invented] 'Keep the public API unchanged.'\n"
            "  constraint (confidence 0.80)\n"
            "  reading: The public API stays unchanged.\n"
            "  evidence: API unchanged\n"
            "unrelated: 0\n",
        )

    def test_a_missing_body_is_reported_not_raised(self):
        self.two_cards()
        code, _, err = self.review(["", ""])
        self.assertEqual(code, 0, err)
        self.body.unlink()
        code, out, err = self.listing("--accepted")
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(
            err.startswith(f"symphron proposals: {self.body.resolve()} cannot be read ("), err
        )

    def test_the_projection_shows_a_reviews_ledger_it_cannot_read(self):
        self.two_cards()
        code, _, err = self.review(["", ""])
        self.assertEqual(code, 0, err)
        path = self.ledgers / "reviews.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        lines[0] = '{"kind": "review"}\n'
        path.write_text("".join(lines), encoding="utf-8")
        context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("cannot be checked", context)
