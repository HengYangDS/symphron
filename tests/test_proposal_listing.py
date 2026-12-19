"""`symphron proposals` lists the judge's cards, its abstentions and the unrelated count, on
invented records only."""

import hashlib
import io
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from judge_case import SESSION, JudgeCase

from symphron.cli import main
from symphron.record import append


class ProposalListing(JudgeCase):
    def listing(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = main(["proposals", *argv])
        return code, out.getvalue(), err.getvalue()

    def test_cards_abstentions_and_the_unrelated_count(self):
        self.run_hook("Stop")
        code, out, _ = self.listing()
        self.assertEqual(code, 0)
        self.assertIn("Keep the public API unchanged.", out)
        self.assertIn("constraint", out)
        self.assertIn("The public API stays unchanged.", out)
        self.assertIn("0.8", out)
        self.assertIn("unrelated: 0", out)

    def test_an_abstention_is_a_line_with_its_reason(self):
        self.stub.unlink()
        self.run_hook("Stop")
        code, out, _ = self.listing()
        self.assertEqual(code, 0)
        self.assertIn("abstain", out.lower())

    def test_an_unrelated_answer_is_counted(self):
        self.stub.write_text(
            f"#!{sys.executable}\nimport json, sys\njson.load(sys.stdin)\n"
            'print(json.dumps({"kind":"unrelated","target":None,"reading":None,'
            '"language":"en","confidence":0.9,"evidence_span":"","abstain_reason":None}))\n',
            encoding="utf-8",
        )
        self.run_hook("Stop")
        code, out, _ = self.listing()
        self.assertEqual(code, 0)
        self.assertIn("unrelated: 1", out)

    def test_record_and_limit(self):
        self.run_hook("Stop")
        code, out, _ = self.listing("--record", "invented", "--limit", "0")
        self.assertEqual(code, 0)
        self.assertEqual(out, "unrelated: 0\n")
        code, out, err = self.listing("--record", "missing")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(err, "symphron proposals: no record named missing\n")

    def test_no_proposals_yet(self):
        code, out, _ = self.listing()
        self.assertEqual(code, 0)
        self.assertIn("no proposal", out.lower())

    def test_a_damaged_proposals_ledger_is_reported_on_one_line(self):
        self.run_hook("Stop")
        path = self.ledgers / "proposals.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        lines[0] = '{"kind": "proposal"}\n'
        path.write_text("".join(lines), encoding="utf-8")
        code, out, err = self.listing()
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(err, f"symphron proposals: {path}: line 1 is not a ledger entry\n")

    def test_a_limit_applies_to_each_record(self):
        second = self.home / "records" / "second"
        (self.home / "config.toml").write_text(
            (self.home / "config.toml").read_text(encoding="utf-8")
            + f'\n[[record]]\nname = "second"\nbody = "{self.body}"\n'
            'sessions = ["another-session"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        for name, session, ledgers in (
            ("invented", SESSION, self.ledgers),
            ("second", "another-session", second),
        ):
            words, proposals = [], []
            for number in (1, 2):
                text = f"{name} message {number}"
                digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
                at = f"2031-01-02T03:04:0{number}.000Z"
                words.append(
                    {
                        "kind": "words",
                        "agent": "claude-code",
                        "session": session,
                        "message_id": f"m-{number}",
                        "timestamp": at,
                        "source": "own",
                        "text": text,
                        "sha256": digest,
                        "redacted": 0,
                    }
                )
                proposals.append(
                    {
                        "kind": "proposal",
                        "record": name,
                        "agent": "claude-code",
                        "session": session,
                        "message_id": f"m-{number}",
                        "time": at,
                        "sha256": digest,
                        "at": at,
                        "answer": {
                            "kind": "constraint",
                            "target": None,
                            "reading": f"reading {name} {number}",
                            "language": "en",
                            "confidence": 0.8,
                            "evidence_span": "",
                            "abstain_reason": None,
                        },
                    }
                )
            append(ledgers / "words.jsonl", words)
            append(ledgers / "proposals.jsonl", proposals)
        code, out, err = self.listing("--limit", "1")
        self.assertEqual(code, 0, err)
        self.assertEqual(
            out,
            "invented:\n"
            "[invented] 'invented message 1'\n"
            "  constraint (confidence 0.80)\n"
            "  reading: reading invented 1\n"
            "second:\n"
            "[second] 'second message 1'\n"
            "  constraint (confidence 0.80)\n"
            "  reading: reading second 1\n"
            "unrelated: 0\n",
        )


if __name__ == "__main__":
    unittest.main()
