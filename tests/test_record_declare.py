"""The adoption note `declared.json` is replaced in one step; a failed write keeps the old note."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.record import registry as registry_module

BODY = """### D-1 · decision · active

- Words: 「Keep the public API unchanged.」
"""


class Note(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.body = root / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        self.scope = root / "work"
        self.scope.mkdir()
        self.ledgers = self.home / "records" / "record"
        self.note = self.ledgers / "declared.json"

    def tearDown(self):
        self.folder.cleanup()

    def init(self):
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
                    str(self.body),
                    "--scope",
                    str(self.scope),
                    "--until",
                    "2099-12-31",
                ]
            )
        return code, out.getvalue()

    def test_a_note_that_cannot_be_replaced_keeps_the_previous_one(self):
        self.ledgers.mkdir(parents=True)
        self.note.write_text('{"body": "previous"}\n', encoding="utf-8")
        replace = os.replace
        attempted = []

        def failing(source, target):
            if Path(target) == self.note:
                attempted.append(Path(target))
                raise OSError("no room for the note")
            return replace(source, target)

        with mock.patch.object(registry_module.os, "replace", side_effect=failing):
            code, out = self.init()
        self.assertTrue(attempted, "the note was written in place instead of being replaced")
        self.assertNotEqual(code, 0)
        self.assertIn("declared", out)
        self.assertEqual(self.note.read_text(encoding="utf-8"), '{"body": "previous"}\n')
        leftovers = [p.name for p in self.ledgers.iterdir() if p.name.endswith(".tmp")]
        self.assertEqual(leftovers, [])
