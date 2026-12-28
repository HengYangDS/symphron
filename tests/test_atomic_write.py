"""The one writer that replaces a file the product keeps in one step."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from symphron import reading


class OneWriter(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def test_a_link_is_kept_and_its_target_is_written(self):
        target = self.root / "kept" / "config.toml"
        target.parent.mkdir()
        target.write_text("old\n", encoding="utf-8")
        link = self.root / "config.toml"
        link.symlink_to(target)
        reading.replace_file(link, b"new\n")
        self.assertTrue(link.is_symlink())
        self.assertEqual(target.read_text(encoding="utf-8"), "new\n")

    def test_an_existing_file_keeps_its_permission_bits(self):
        path = self.root / "config.toml"
        path.write_text("old\n", encoding="utf-8")
        path.chmod(0o640)
        reading.replace_file(path, b"new\n")
        self.assertEqual(path.stat().st_mode & 0o7777, 0o640)

    def test_a_new_file_is_private_to_its_owner(self):
        path = self.root / "status" / "s.json"
        reading.replace_file(path, b"{}\n")
        self.assertEqual(path.stat().st_mode & 0o7777, 0o600)

    def test_a_failed_replace_keeps_the_old_content_and_leaves_no_scratch(self):
        path = self.root / "declared.json"
        path.write_text("old\n", encoding="utf-8")
        with (
            mock.patch.object(os, "replace", side_effect=OSError("no room")),
            self.assertRaises(OSError),
        ):
            reading.replace_file(path, b"new\n")
        self.assertEqual(path.read_text(encoding="utf-8"), "old\n")
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["declared.json"])

    def test_an_explicit_mode_is_set_before_the_replace(self):
        path = self.root / "status" / "s.json"
        reading.replace_file(path, b"{}\n", 0o640)
        self.assertEqual(path.stat().st_mode & 0o7777, 0o640)

    def test_a_failed_mode_change_leaves_the_old_file(self):
        path = self.root / "declared.json"
        path.write_text("old\n", encoding="utf-8")
        with (
            mock.patch.object(os, "chmod", side_effect=OSError("refused")),
            self.assertRaises(OSError),
        ):
            reading.replace_file(path, b"new\n", 0o640)
        self.assertEqual(path.read_text(encoding="utf-8"), "old\n")
