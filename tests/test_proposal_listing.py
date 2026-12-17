"""`symphron proposals` lists the judge's cards, its abstentions and the unrelated count, on
invented records only."""

import io
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from judge_case import JudgeCase

from symphron.cli import main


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
        code, _out, err = self.listing("--record", "missing")
        self.assertNotEqual(code, 0)
        self.assertIn("missing", err)

    def test_no_proposals_yet(self):
        code, out, _ = self.listing()
        self.assertEqual(code, 0)
        self.assertIn("no proposal", out.lower())


if __name__ == "__main__":
    unittest.main()
