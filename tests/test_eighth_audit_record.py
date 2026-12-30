"""Eighth audit: record core fixes — both-side redaction marks, init validating before it
declares, and an over-long marker version reported as a state fault."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from test_state import Ledgers, at, reading, said, shown

from symphron.cli import main
from symphron.record import ConfigFault, StateFault, redacted_matches

BODY = """### D-1 · decision · active

- Words: 「Keep the public API unchanged.」
"""


class BothSidesRedacted(unittest.TestCase):
    def test_marks_at_different_places_on_both_sides_still_match(self):
        self.assertTrue(
            redacted_matches("ask alpha [已遮:r1] two beta?", "ask alpha one [已遮:r2] beta?")
        )
        self.assertTrue(
            redacted_matches("ask alpha one [已遮:r2] beta?", "ask alpha [已遮:r1] two beta?")
        )

    def test_the_common_literals_must_still_line_up(self):
        self.assertFalse(
            redacted_matches("ask alpha [已遮:r1] two beta?", "ask alpha one [已遮:r2] gamma?")
        )

    def test_a_mark_around_a_literal_absorbs_it(self):
        self.assertTrue(redacted_matches("a[已遮:a]b", "ab"))
        self.assertTrue(redacted_matches("a[已遮:a][已遮:b]b", "ab"))


class InitChecksBeforeItDeclares(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.scope = root / "work"
        self.scope.mkdir()

    def tearDown(self):
        self.folder.cleanup()

    def init(self, body, extra=()):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(out),
        ):
            code = main(
                [
                    "record",
                    "init",
                    "--body",
                    str(body),
                    "--scope",
                    str(self.scope),
                    "--until",
                    "2099-12-31",
                    "--name",
                    "record",
                    *extra,
                ]
            )
        return code, out.getvalue()

    def test_a_starred_label_in_the_body_writes_no_declaration(self):
        body = self.scope / "body.md"
        body.write_text(BODY + "- Pri*ority: high\n", encoding="utf-8")
        code, out = self.init(body)
        self.assertEqual(code, 1, out)
        self.assertNotIn("declared", out)
        self.assertFalse((self.home / "config.toml").exists())
        self.assertFalse((self.home / "records").exists())

    def test_a_new_body_that_cannot_be_staged_writes_no_declaration(self):
        readonly = self.scope / "readonly"
        readonly.mkdir()
        readonly.chmod(0o500)
        try:
            body = readonly / "body.md"
            code, out = self.init(body, extra=["--new"])
            self.assertEqual(code, 1, out)
            self.assertNotIn("declared", out)
            self.assertFalse((self.home / "config.toml").exists())
            self.assertFalse((self.home / "records").exists())
        finally:
            readonly.chmod(0o700)


class LongMarkerVersion(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.ledgers.add(words=[said("Keep the old name.", 0, "rec-w1")], readings=[reading()])

    def tearDown(self):
        self.folder.cleanup()

    def test_an_over_long_version_is_a_state_fault(self):
        text = "Keep the old name? [D-1 v" + "9" * 5000 + "]"
        self.ledgers.add(
            questions=[shown(text, 2, "rec-q1", entry="D-1", version=1, control="AskUserQuestion")]
        )
        with self.assertRaises(StateFault):
            self.ledgers.state()


class InitWritesNothingWhenAdoptRefuses(unittest.TestCase):
    """The adopt step that refuses an item leaves no declaration behind."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.home = Path(self.folder.name) / "symphron"
        self.home.mkdir()
        self.ledgers = self.home / "records" / "record"

    def tearDown(self):
        self.folder.cleanup()

    def test_a_starred_label_is_refused(self):
        from symphron.record import declare

        body = Path(self.folder.name) / "body.md"
        body.write_text(BODY + "- Pri*ority: high\n", encoding="utf-8")
        scope = Path(self.folder.name) / "work"
        scope.mkdir()
        with self.assertRaises(ConfigFault):
            declare(
                self.home,
                body=str(body),
                scope=[str(scope)],
                until="2099-12-31",
                name="record",
            )
        self.assertFalse((self.home / "config.toml").exists())
        self.assertFalse(self.ledgers.exists())


class MessageStates(unittest.TestCase):
    def test_fixture_timestamps_are_valid(self):
        self.assertTrue(at(0))
        self.assertEqual(said("x", 1, "rec-x")["source"], "own")
