"""Review notes on eighth-audit-fixes: the both-sides redaction matcher's cost, the Claude Code
criteria declaring sidechain user records, and a repeated `--json` with no command."""

import io
import os
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import test_extract_claude_code as claude_code

from symphron.cli import main
from symphron.extraction import primitives
from symphron.record import redacted_matches


class RedactionCost(unittest.TestCase):
    def test_long_texts_with_marks_at_different_places_stay_fast(self):
        stored = "x" * 2000 + "[已遮:r1]" + "y" * 2000
        raw = "[已遮:r1]" + "x" * 2000 + "y" * 2000
        started = time.monotonic()
        self.assertTrue(redacted_matches(stored, raw))
        self.assertLess(time.monotonic() - started, 0.2)

    def test_a_long_run_with_short_marked_literals_and_mismatched_ends_stays_fast(self):
        mark = "[已遮:r1]"
        stored = "a" * 2000 + mark + ("a" + mark) * 5 + "b"
        raw = mark + "a" * 2000 + ("a" + mark) * 5 + "c"
        started = time.monotonic()
        self.assertFalse(redacted_matches(stored, raw))
        self.assertLess(time.monotonic() - started, 0.2)

    def test_adjacent_wildcards_and_empty_literals_are_total(self):
        from symphron.record import redact

        self.assertTrue(redact._compatible(["a", None, None, "b"], ["ab"]))
        self.assertTrue(redact._compatible(["", None, "ab"], ["ab"]))
        self.assertFalse(redact._compatible(["a", None, None, "b"], ["ac"]))


class SidechainCriteria(unittest.TestCase):
    def test_sidechain_user_records_are_declared_in_the_criteria(self):
        criteria = primitives.criteria("claude-code")
        self.assertIn("isSidechain", criteria["user_unshown_flags"])

    def test_the_reader_reads_sidechain_from_the_criteria(self):
        record = claude_code.user("Research the parser.", "u-sub", isSidechain=True)
        self.assertEqual(claude_code.run_on([record]).messages, [])
        override = primitives.criteria("claude-code") | {"user_unshown_flags": []}
        with mock.patch("symphron.extraction.primitives.criteria", return_value=override):
            result = claude_code.run_on([record])
        self.assertEqual([m.text for m in result.messages], ["Research the parser."])


class RepeatedJson(unittest.TestCase):
    def test_a_repeated_json_with_no_command_is_invalid_arguments(self):
        home = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(home, ignore_errors=True))
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(home)}):
            with redirect_stdout(out):
                code = main(["--json", "--json"])
        self.assertEqual(code, 2)
        self.assertIn("invalid arguments", out.getvalue())
        self.assertNotIn("unknown command", out.getvalue())


if __name__ == "__main__":
    unittest.main()
