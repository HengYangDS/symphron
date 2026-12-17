"""The adoption note `declared.json` is replaced in one step; a failed write keeps the old note."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main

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

    def init(self, extra=(), scope=None, until="2099-12-31", body=None):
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
                    str(body or self.body),
                    "--scope",
                    str(scope or self.scope),
                    "--until",
                    until,
                    *extra,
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

        with mock.patch.object(os, "replace", side_effect=failing):
            code, out = self.init()
        self.assertTrue(attempted, "the note was written in place instead of being replaced")
        self.assertNotEqual(code, 0)
        self.assertIn("declared", out)
        self.assertEqual(self.note.read_text(encoding="utf-8"), '{"body": "previous"}\n')
        leftovers = [p.name for p in self.ledgers.iterdir() if p.name.endswith(".tmp")]
        self.assertEqual(leftovers, [])

    def test_init_refuses_a_configuration_it_would_break_before_writing_anything(self):
        held = self.home / "records" / "new"
        config = self.home / "config.toml"
        config.write_text(
            f'[[record]]\nname = "old"\nbody = "{self.body}"\n'
            f'scope = ["{self.scope}"]\nledgers = "{held}"\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        before = config.read_bytes()
        outside = self.home.parent / "outside"
        outside.mkdir()
        code, out = self.init(extra=["--name", "new"], scope=outside)
        self.assertNotEqual(code, 0)
        self.assertIn("share the ledgers", out)
        self.assertIn("'old'", out)
        self.assertIn("'new'", out)
        self.assertEqual(config.read_bytes(), before)
        self.assertFalse(held.exists())
        held.mkdir(parents=True)
        note = held / "declared.json"
        note.write_text('{"body": "previous"}\n', encoding="utf-8")
        code, out = self.init(extra=["--name", "new"], scope=outside)
        self.assertNotEqual(code, 0)
        self.assertEqual(config.read_bytes(), before)
        self.assertEqual(note.read_text(encoding="utf-8"), '{"body": "previous"}\n')

    def test_init_refuses_a_session_a_record_in_force_serves_even_when_the_new_one_ended(self):
        config = self.home / "config.toml"
        config.write_text(
            f'[[record]]\nname = "old"\nbody = "{self.body}"\n'
            'sessions = ["sess-1"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        before = config.read_bytes()
        outside = self.home.parent / "outside"
        outside.mkdir()
        code, out = self.init(
            extra=["--session", "sess-1", "--name", "new"], scope=outside, until="2020-01-01"
        )
        self.assertNotEqual(code, 0)
        self.assertIn("'old' already serves sess-1", out)
        self.assertEqual(config.read_bytes(), before)

    def test_init_refuses_a_session_a_record_in_force_lists_as_a_conversation(self):
        config = self.home / "config.toml"
        config.write_text(
            f'[[record]]\nname = "old"\nbody = "{self.body}"\n'
            'conversations = ["sess-1"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        before = config.read_bytes()
        outside = self.home.parent / "outside"
        outside.mkdir()
        code, out = self.init(extra=["--session", "sess-1", "--name", "new"], scope=outside)
        self.assertNotEqual(code, 0)
        self.assertIn("'old' already serves sess-1", out)
        self.assertEqual(config.read_bytes(), before)

    def test_init_refuses_a_conversation_a_record_in_force_lists_as_a_session(self):
        config = self.home / "config.toml"
        config.write_text(
            f'[[record]]\nname = "old"\nbody = "{self.body}"\n'
            'sessions = ["conv-1"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        before = config.read_bytes()
        outside = self.home.parent / "outside"
        outside.mkdir()
        code, out = self.init(extra=["--conversation", "conv-1", "--name", "new"], scope=outside)
        self.assertNotEqual(code, 0)
        self.assertIn("'old' already serves conv-1", out)
        self.assertEqual(config.read_bytes(), before)

    def test_init_reports_a_configuration_it_cannot_read(self):
        (self.home / "config.toml").write_bytes(b"\xff\xfe[[record]]\n")
        code, out = self.init()
        self.assertEqual(code, 1)
        self.assertIn("cannot be read", out)

    def test_init_refuses_a_body_path_with_an_unknown_user(self):
        code, out = self.init(body="~zz_nosuchuser_zz/record.md")
        self.assertEqual(code, 1, out)
        self.assertIn("not a valid path", out)
        self.assertFalse((self.home / "config.toml").exists())

    def test_init_refuses_a_scope_with_an_unknown_user(self):
        code, out = self.init(scope="~zz_nosuchuser_zz/dir")
        self.assertEqual(code, 1, out)
        self.assertIn("not a valid path", out)
        self.assertFalse((self.home / "config.toml").exists())

    def test_init_reports_a_body_it_cannot_read(self):
        self.body.chmod(0)
        try:
            code, out = self.init()
        finally:
            self.body.chmod(0o644)
        self.assertEqual(code, 1, out)
        self.assertIn("cannot be read", out)
        self.assertFalse((self.home / "config.toml").exists())
        self.assertFalse((self.home / "records").exists())

    def test_init_writes_nothing_when_the_declaration_cannot_be_encoded(self):
        path = os.fsdecode(os.path.join(os.fsencode(self.home.parent), b"record-\xff.md"))
        with (
            mock.patch.object(Path, "is_file", return_value=True),
            mock.patch.object(Path, "read_bytes", return_value=self.body.read_bytes()),
        ):
            code, out = self.init(extra=["--name", "record"], body=path)
        self.assertEqual(code, 1, out)
        self.assertIn("cannot be written", out)
        self.assertFalse((self.home / "config.toml").exists())
        self.assertFalse((self.home / "records").exists())
