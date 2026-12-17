"""A failed rollback keeps its backup, and another tool's hook entry is named without a value; on
invented files only."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from symphron.install import InstallFault, apply
from symphron.install import entry_name as entry_name_module
from symphron.install import install_run as install_run_module

CLAUDE = ".claude/settings.json"
CODEX_HOOKS = ".codex/hooks.json"


class RollbackBackup(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.home = Path(self.folder.name) / "home"
        self.state = Path(self.folder.name) / "state"
        (self.home / CLAUDE).parent.mkdir(parents=True, exist_ok=True)
        (self.home / CLAUDE).write_text(json.dumps({"hooks": {}}) + "\n", encoding="utf-8")
        (self.home / CODEX_HOOKS).parent.mkdir(parents=True, exist_ok=True)
        (self.home / CODEX_HOOKS).write_text(
            json.dumps({"hooks": {"Stop": []}}) + "\n", encoding="utf-8"
        )

    def tearDown(self):
        (self.home / ".codex").chmod(0o755)
        self.folder.cleanup()

    def test_a_failed_restore_keeps_the_run_directory_and_its_backup(self):
        settings = self.home / CLAUDE
        before = settings.read_bytes()
        original = install_run_module.atomic_bytes

        def failing(path, data, mode):
            if Path(path) == settings:
                raise OSError("No space left on device")
            return original(path, data, mode)

        (self.home / ".codex").chmod(0o555)
        with (
            mock.patch.object(install_run_module, "atomic_bytes", side_effect=failing),
            self.assertRaises(InstallFault) as raised,
        ):
            apply(self.home, self.state)
        self.assertIn(str(settings), str(raised.exception))
        runs = list((self.state / "install").iterdir())
        self.assertEqual(len(runs), 1)
        backups = [path for path in runs[0].iterdir() if path.name.startswith("before-")]
        self.assertIn(before, [path.read_bytes() for path in backups])


class EntryNames(unittest.TestCase):
    def test_a_secret_value_is_not_part_of_the_name(self):
        self.assertEqual(
            entry_name_module.program("GH_TOKEN=ghp_invented1111 $(cat ~/x)"), "GH_TOKEN"
        )

    def test_a_variable_before_a_program_names_the_program(self):
        self.assertEqual(entry_name_module.program('FOO="a b" bar --flag'), "bar")

    def test_a_quoted_program_path_with_spaces_is_named_by_its_last_segment(self):
        self.assertEqual(
            entry_name_module.program('"/Applications/My App.app/Contents/MacOS/tool" --flag'),
            "tool",
        )

    def test_a_line_that_cannot_be_tokenized_names_no_word_of_a_value(self):
        self.assertEqual(entry_name_module.program("TOKEN='abc def' tool \"unclosed"), "TOKEN")
        self.assertEqual(entry_name_module.program('FOO="a b'), "FOO")
        self.assertEqual(
            entry_name_module.program('"/Applications/My App/tool" "unclosed'), "a command"
        )

    def test_a_line_that_names_no_program_yields_the_placeholder(self):
        self.assertEqual(entry_name_module.program("$(echo secret-value)"), "a command")
        self.assertEqual(entry_name_module.program(""), "a command")


if __name__ == "__main__":
    unittest.main()
