"""Reviewing the judge's proposals in the terminal, on invented records only: the review command
end to end through `main`, with the stub sidecar from `test_judge_proposals`."""

import hashlib
import io
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from test_judge_proposals import SESSION, JudgeCase, questions, user

from symphron.cli import main
from symphron.delivery import judge as judge_module
from symphron.delivery import review as review_module
from symphron.extraction import conventions
from symphron.record import append, entries, word_key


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
        self.assertEqual(
            out,
            "[invented] 'Keep the public API unchanged.'\n"
            "  proposed: constraint — The public API stays unchanged.\n"
            "  evidence: API unchanged\n"
            "  levels: 1 goal  2 task  3 question  4 constraint  5 decision\n"
            "  Enter accepts · a number changes the level · e rewrites the reading · r rejects · "
            "s skips · q quits\n"
            "> q\n"
            "0 verdict(s) stored; 1 card(s) left for the next review.\n",
        )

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

    def test_a_rejudge_uses_the_review_time_limit(self):
        self.mode("not_ready")
        self.write_transcript([user("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        seen = []

        def judge(home, record, session, message, transcript, *, limit=None):
            seen.append(limit)
            return {
                "kind": "constraint",
                "target": None,
                "reading": "r",
                "language": "en",
                "confidence": 0.8,
                "evidence_span": "",
                "abstain_reason": None,
            }

        with mock.patch.object(review_module, "judge_message", judge):
            code, _, err = self.review([""])
        self.assertEqual(code, 0, err)
        self.assertEqual(seen, [float(conventions()["judge"]["review_timeout_seconds"])])

    def test_ctrl_c_while_judging_again_stops_cleanly(self):
        self.mode("not_ready")
        self.write_transcript([user("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        with mock.patch.object(review_module, "judge_message", side_effect=KeyboardInterrupt):
            code, out, err = self.review([])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            out,
            "[invented] judging again 1 message (limit 120 s):\n"
            "  interrupted; the remaining messages stay for the next review\n"
            "waiting: 1 abstention(s) not shown\n",
        )

    def test_no_judge_configured_is_stated_once_and_the_rest_stay(self):
        self.mode("not_ready")
        self.two_cards()
        with mock.patch.object(review_module, "judge_message", return_value=None) as judged:
            code, out, err = self.review([])
        self.assertEqual(code, 0, err)
        self.assertEqual(judged.call_count, 1)
        self.assertEqual(out.count("no judge is configured"), 1)
        self.assertEqual(len(self.proposals()), 2)

    def test_a_message_answered_by_buttons_is_found(self):
        """A control that is not a form keeps its question raw in the words ledger, while the
        words key nulls it; the card must still find its message."""
        text = "Yes, publish"
        word = {
            "kind": "words",
            "source": "control",
            "text": text,
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "agent": "claude-code",
            "session": SESSION,
            "message_id": "u-9",
            "timestamp": "2031-01-02T03:04:05.000Z",
            "evidence": "buttons",
            "control": "mcp__ccd_turn__wrap_up",
            "question": "Publish the draft?",
        }
        proposal = {
            "kind": "proposal",
            "record": "invented",
            "agent": "claude-code",
            "session": SESSION,
            "message_id": "u-9",
            "time": "2031-01-02T03:04:05.000Z",
            "question": "Publish the draft?",
            "sha256": word["sha256"],
            "at": "2031-01-02T03:05:00Z",
            "answer": {
                "kind": "constraint",
                "target": None,
                "reading": "The draft is published.",
                "language": "en",
                "confidence": 0.8,
                "evidence_span": "",
                "abstain_reason": None,
            },
        }
        self.ledgers.mkdir(parents=True, exist_ok=True)
        append(self.ledgers / "words.jsonl", [word], key=word_key)
        append(self.ledgers / "proposals.jsonl", [proposal], key=judge_module.proposal_key)
        code, out, err = self.review([""])
        self.assertEqual(code, 0, err)
        self.assertIn("Yes, publish", out)
        stored = self.reviews()
        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0]["message_id"], "u-9")
        self.assertEqual(stored[0]["verdict"], "accepted")

    def test_ctrl_c_stops_the_review_without_a_traceback(self):
        self.two_cards()

        def stop(prompt=""):
            raise KeyboardInterrupt

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            with mock.patch("builtins.input", stop):
                code = main(["proposals", "review"])
        self.assertEqual(code, 0, err.getvalue())
        self.assertIn("left for the next review", out.getvalue())

    def test_quitting_shows_no_card_of_a_later_record_and_counts_it_left(self):
        second = self.home.parent / "second.md"
        second.write_text("# The second record\n", encoding="utf-8")
        self.configure(
            extra=(
                f'\n[[record]]\nname = "other"\nbody = "{second}"\n'
                f'sessions = ["another-session"]\nuntil = "2099-12-31"\n'
            )
        )
        self.two_cards()
        other = self.home / "records" / "other"
        other.mkdir(parents=True)
        text = "Ship the second record."
        word = {
            "kind": "words",
            "source": "own",
            "text": text,
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "agent": "claude-code",
            "session": "another-session",
            "message_id": "u-7",
            "timestamp": "2031-01-02T03:04:05.000Z",
            "evidence": "typed",
        }
        proposal = {
            "kind": "proposal",
            "record": "other",
            "agent": "claude-code",
            "session": "another-session",
            "message_id": "u-7",
            "time": "2031-01-02T03:04:05.000Z",
            "sha256": word["sha256"],
            "at": "2031-01-02T03:05:00Z",
            "answer": {
                "kind": "task",
                "target": None,
                "reading": "The second record ships.",
                "language": "en",
                "confidence": 0.8,
                "evidence_span": "",
                "abstain_reason": None,
            },
        }
        append(other / "words.jsonl", [word], key=word_key)
        append(other / "proposals.jsonl", [proposal], key=judge_module.proposal_key)
        code, out, err = self.review(["q"])
        self.assertEqual(code, 0, err)
        self.assertEqual(
            out,
            "[invented] 'Also keep the CLI stable.'\n"
            "  proposed: constraint — The public API stays unchanged.\n"
            "  evidence: API unchanged\n"
            "  levels: 1 goal  2 task  3 question  4 constraint  5 decision\n"
            "  Enter accepts · a number changes the level · e rewrites the reading · r rejects · "
            "s skips · q quits\n"
            "> q\n"
            "0 verdict(s) stored; 3 card(s) left for the next review.\n",
        )
        self.assertEqual(self.reviews(), [])

    def test_a_stored_card_without_a_reading_is_not_shown(self):
        """An older proposal may name a level and no reading; nothing can be accepted from it,
        so it waits unshown as an abstention does."""
        text = "Keep the public API unchanged."
        word = {
            "kind": "words",
            "source": "own",
            "text": text,
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "agent": "claude-code",
            "session": SESSION,
            "message_id": "u-8",
            "timestamp": "2031-01-02T03:04:05.000Z",
            "evidence": "typed",
        }
        proposal = {
            "kind": "proposal",
            "record": "invented",
            "agent": "claude-code",
            "session": SESSION,
            "message_id": "u-8",
            "time": "2031-01-02T03:04:05.000Z",
            "sha256": word["sha256"],
            "at": "2031-01-02T03:05:00Z",
            "answer": {
                "kind": "task",
                "target": None,
                "reading": None,
                "language": "en",
                "confidence": 0.9,
                "evidence_span": "",
                "abstain_reason": None,
            },
        }
        self.ledgers.mkdir(parents=True, exist_ok=True)
        append(self.ledgers / "words.jsonl", [word], key=word_key)
        append(self.ledgers / "proposals.jsonl", [proposal], key=judge_module.proposal_key)
        code, out, err = self.review([])
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "waiting: 1 abstention(s) not shown\n")
        self.assertEqual(self.reviews(), [])

    def test_a_verdict_stored_meanwhile_is_left_as_stored(self):
        self.two_cards()
        latest = self.proposals()[-1]
        written = []

        def ask(prompt=""):
            if not written:
                append(
                    self.ledgers / "reviews.jsonl",
                    [
                        {
                            "kind": "review",
                            "record": "invented",
                            "agent": latest["agent"],
                            "session": latest["session"],
                            "message_id": latest["message_id"],
                            "time": latest["time"],
                            "sha256": latest["sha256"],
                            "at": "2031-01-02T03:06:00Z",
                            "verdict": "rejected",
                            "level": None,
                            "reading": None,
                            "proposed": {"kind": "constraint", "reading": "r"},
                            "level_changed": False,
                            "reading_changed": False,
                            "seconds": 1.0,
                        }
                    ],
                    key=review_module.review_key,
                )
                written.append(1)
            print(prompt)
            return ""

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            with mock.patch("builtins.input", ask):
                code = main(["proposals", "review"])
        self.assertEqual(code, 0, err.getvalue())
        self.assertIn("different verdict", out.getvalue())
        stored = {entry["message_id"]: entry["verdict"] for entry in self.reviews()}
        self.assertEqual(stored["u-2"], "rejected")
        self.assertEqual(stored["u-1"], "accepted")


if __name__ == "__main__":
    unittest.main()
