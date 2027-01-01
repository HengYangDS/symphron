"""The adoption note `declared.json` is replaced in one step; a failed write keeps the old note."""

import hashlib
import io
import json
import os
import stat
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.record import Ledgers, items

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
        self.ledgers = Ledgers(self.home / "records" / "record")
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

    def test_an_init_that_fails_after_declaring_says_the_record_is_declared(self):
        replace = os.replace

        def failing(source, target):
            if Path(target) == self.body:
                raise OSError("no room for the body")
            return replace(source, target)

        with mock.patch.object(os, "replace", side_effect=failing):
            code, out = self.init()
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("symphron record init: refused\n"), out)
        self.assertIn("impact  the ledger holds the new version", out)
        self.assertNotIn("the record was not changed", out)
        self.assertIn("record", (self.home / "config.toml").read_text(encoding="utf-8"))

    def test_a_note_that_cannot_be_replaced_keeps_the_previous_one(self):
        self.ledgers.folder.mkdir(parents=True)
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
        self.assertEqual(code, 1)
        self.assertIn("declared", out)
        self.assertEqual(self.note.read_text(encoding="utf-8"), '{"body": "previous"}\n')
        leftovers = [p.name for p in self.ledgers.folder.iterdir() if p.name.endswith(".tmp")]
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
        self.assertEqual(code, 1)
        self.assertIn("share the ledgers", out)
        self.assertIn("'old'", out)
        self.assertIn("'new'", out)
        self.assertEqual(config.read_bytes(), before)
        self.assertFalse(held.exists())
        held.mkdir(parents=True)
        note = held / "declared.json"
        note.write_text('{"body": "previous"}\n', encoding="utf-8")
        code, out = self.init(extra=["--name", "new"], scope=outside)
        self.assertEqual(code, 1)
        self.assertEqual(config.read_bytes(), before)
        self.assertEqual(note.read_text(encoding="utf-8"), '{"body": "previous"}\n')

    def test_init_refuses_a_session_a_record_in_force_serves_even_when_the_new_one_ended(
        self,
    ):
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
            extra=["--session", "sess-1", "--name", "new"],
            scope=outside,
            until="2020-01-01",
        )
        self.assertEqual(code, 1)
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
        self.assertEqual(code, 1)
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
        self.assertEqual(code, 1)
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

    def test_init_imports_an_existing_body_into_the_ledger(self):
        code, out = self.init()
        self.assertEqual(code, 0, out)
        from symphron.record import load, render

        original = BODY.encode("utf-8")
        self.assertEqual(self.ledgers.original.read_bytes(), original)
        self.assertEqual(stat.S_IMODE(self.ledgers.original.stat().st_mode) & 0o222, 0)
        items = load(self.ledgers)
        self.assertEqual(list(items), ["D-1"])
        self.assertEqual(items["D-1"]["by"], {"rule": "import", "version": 1})
        expected = render(items, {})
        self.assertEqual(self.body.read_text(encoding="utf-8"), expected)
        self.assertTrue(self.body.read_text(encoding="utf-8").startswith("<!-- Generated"))
        note = json.loads(self.note.read_text(encoding="utf-8"))
        self.assertEqual(note["body"], "sha256:" + hashlib.sha256(expected.encode()).hexdigest())
        self.assertTrue(self.ledgers.items.exists())

    def test_init_new_creates_an_empty_ledger_and_generated_body(self):
        fresh = self.body.parent / "new.md"
        code, out = self.init(extra=["--new", "--name", "record"], body=fresh)
        self.assertEqual(code, 0, out)
        from symphron.record import load, render

        self.assertEqual(self.ledgers.items.read_bytes(), b"")
        self.assertEqual(load(self.ledgers), {})
        self.assertEqual(fresh.read_text(encoding="utf-8"), render({}, {}))
        self.assertIn(str(fresh), (self.home / "config.toml").read_text(encoding="utf-8"))

    def test_init_refuses_a_damaged_readings_ledger_before_writing_anything(self):
        self.ledgers.folder.mkdir(parents=True)
        self.ledgers.readings.write_text("not a ledger line\n", encoding="utf-8")
        code, out = self.init()
        self.assertEqual(code, 1, out)
        self.assertTrue(out.startswith("symphron record init: refused\n"), out)
        self.assertNotIn("Traceback", out)
        self.assertFalse((self.home / "config.toml").exists())
        self.assertFalse(self.ledgers.items.exists())

    def test_init_refuses_a_missing_body_without_new(self):
        fresh = self.body.parent / "new.md"
        code, out = self.init(extra=["--name", "record"], body=fresh)
        self.assertEqual(code, 1)
        self.assertIn(str(fresh), out)
        self.assertFalse((self.home / "config.toml").exists())
        self.assertFalse(self.ledgers.folder.exists())

    def test_init_refuses_new_over_an_existing_body(self):
        before = self.body.read_bytes()
        code, out = self.init(extra=["--new", "--name", "record"])
        self.assertEqual(code, 1)
        self.assertIn(str(self.body), out)
        self.assertEqual(self.body.read_bytes(), before)
        self.assertFalse((self.home / "config.toml").exists())
        self.assertFalse(self.ledgers.folder.exists())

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

    def test_an_init_that_fails_while_adopting_says_the_record_is_declared(self):
        with mock.patch("symphron.record.registry.adopt", side_effect=OSError("disk full")):
            code, out = self.init()
        self.assertEqual(code, 1, out)
        self.assertIn("impact  the record is declared", out)
        self.assertNotIn("Traceback", out)
        self.assertIn("record", (self.home / "config.toml").read_text(encoding="utf-8"))

    def test_an_init_that_fails_while_adopting_keeps_the_inner_impact(self):
        inner = "the item was changed; its reading was not recorded"
        with mock.patch(
            "symphron.record.registry.adopt", side_effect=items.ItemFault("disk full", impact=inner)
        ):
            code, out = self.init()
        self.assertEqual(code, 1, out)
        self.assertIn(f"impact  {inner}", out)

    def test_init_stores_the_resolved_body_path_of_a_symlink(self):
        from symphron.record import paths

        link = self.body.parent / "link.md"
        link.symlink_to(self.body)
        code, out = self.init(extra=["--name", "record"], body=link)
        self.assertEqual(code, 0, out)
        text = (self.home / "config.toml").read_text(encoding="utf-8")
        self.assertIn(f'body = "{paths.real(str(link))}"', text)
