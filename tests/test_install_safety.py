"""A failed rollback keeps its backup, and another tool's hook entry is named without a value; on
invented files only."""

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from symphron.install import InstallFault, apply, check, plan, uninstall
from symphron.install import entry_name as entry_name_module
from symphron.install import install as install_module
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


class ApplyFaults(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.home = Path(self.folder.name) / "home"
        self.state = Path(self.folder.name) / "state"
        (self.home / CLAUDE).parent.mkdir(parents=True, exist_ok=True)
        (self.home / CLAUDE).write_text(
            json.dumps({"hooks": {"Stop": None}}) + "\n", encoding="utf-8"
        )
        (self.home / CODEX_HOOKS).parent.mkdir(parents=True, exist_ok=True)
        (self.home / CODEX_HOOKS).write_text(
            json.dumps({"hooks": {"Stop": []}}) + "\n", encoding="utf-8"
        )

    def tearDown(self):
        self.folder.cleanup()

    def test_a_hook_event_that_is_not_a_list_is_refused_by_plan_check_and_apply(self):
        before = (self.home / CLAUDE).read_bytes()
        report = plan(self.home)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["status"], "refused")
        self.assertEqual(set(claude["entries"].values()), {"unknown"})
        report = check(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(set(claude["entries"].values()), {"unreadable"})
        report = apply(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertTrue(claude["status"].startswith("refused:"), claude["status"])
        self.assertEqual((self.home / CLAUDE).read_bytes(), before)
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        self.assertEqual(codex["status"], "written")

    def test_a_non_symphron_event_that_is_not_a_list_is_refused_too(self):
        (self.home / CLAUDE).write_text(
            json.dumps({"hooks": {"Stop": [], "Notification": None}}) + "\n", encoding="utf-8"
        )
        before = (self.home / CLAUDE).read_bytes()
        report = plan(self.home)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["status"], "refused")
        report = apply(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertTrue(claude["status"].startswith("refused:"), claude["status"])
        self.assertEqual((self.home / CLAUDE).read_bytes(), before)

    def test_a_hook_entry_without_a_command_is_refused_by_plan_check_and_apply(self):
        for entry in ("oops", {"command": 5}, {"type": "command"}):
            with self.subTest(entry=entry):
                (self.home / CLAUDE).write_text(
                    json.dumps({"hooks": {"Stop": [{"hooks": [entry]}]}}) + "\n",
                    encoding="utf-8",
                )
                before = (self.home / CLAUDE).read_bytes()
                report = plan(self.home)
                claude = next(a for a in report["agents"] if a["name"] == "claude-code")
                self.assertEqual(claude["status"], "refused")
                self.assertEqual(set(claude["entries"].values()), {"unknown"})
                report = check(self.home, self.state)
                claude = next(a for a in report["agents"] if a["name"] == "claude-code")
                self.assertEqual(set(claude["entries"].values()), {"unreadable"})
                report = apply(self.home, self.state)
                claude = next(a for a in report["agents"] if a["name"] == "claude-code")
                self.assertTrue(claude["status"].startswith("refused:"), claude["status"])
                self.assertEqual((self.home / CLAUDE).read_bytes(), before)

    def test_an_unexpected_error_part_way_restores_every_file(self):
        before = {path: (self.home / path).read_bytes() for path in (CLAUDE, CODEX_HOOKS)}
        original = install_module.atomic_text
        writes = []

        def failing(path, data):
            writes.append(Path(path))
            if Path(path) == self.home / CODEX_HOOKS:
                raise RuntimeError("a reader failed")
            return original(path, data)

        with (
            mock.patch.object(install_module, "atomic_text", side_effect=failing),
            self.assertRaises(InstallFault) as raised,
        ):
            apply(self.home, self.state)
        self.assertIn("the apply failed", str(raised.exception))
        self.assertIn("a reader failed", str(raised.exception))
        self.assertIsInstance(raised.exception.__cause__, RuntimeError)
        for path, data in before.items():
            self.assertEqual((self.home / path).read_bytes(), data, path)
        self.assertEqual(list((self.state / "install").iterdir()), [])


class UninstallFaults(unittest.TestCase):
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
        self.folder.cleanup()

    def test_one_item_that_raises_is_reported_and_the_others_are_processed(self):
        apply(self.home, self.state)
        run = next((self.state / "install").iterdir())
        manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
        broken, other = manifest["items"][0], manifest["items"][1]
        broken.pop("kind")
        Path(broken["file"]).write_text("{}\n", encoding="utf-8")
        (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        report = uninstall(self.state)
        statuses = {item["file"]: item["status"] for item in report["files"]}
        self.assertTrue(statuses[broken["file"]].startswith("refused:"), statuses)
        self.assertEqual(statuses[other["file"]], "restored")
        self.assertEqual([path.name for path in (self.state / "install").iterdir()], [run.name])

    def test_a_manifest_without_items_is_reported_as_interrupted(self):
        apply(self.home, self.state)
        run = next((self.state / "install").iterdir())
        (run / "manifest.json").write_text('{"run": "broken"}\n', encoding="utf-8")
        report = uninstall(self.state)
        self.assertTrue(
            any(
                item["file"].endswith("manifest.json") and "interrupted" in item["status"]
                for item in report["files"]
            ),
            report["files"],
        )


class FrozenTime:
    def time_ns(self):
        return 1766000000_123456789

    def gmtime(self, seconds=None):
        return time.gmtime(1766000000)

    def strftime(self, fmt, moment=None):
        return time.strftime(fmt, moment)


class RunNames(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.home = Path(self.folder.name) / "home"
        self.state = Path(self.folder.name) / "state"
        (self.home / CLAUDE).parent.mkdir(parents=True, exist_ok=True)
        (self.home / CLAUDE).write_text(json.dumps({"hooks": {}}) + "\n", encoding="utf-8")
        self.reply = Path(self.folder.name) / "reply.md"
        self.reply.write_text("Reply.\n", encoding="utf-8")

    def tearDown(self):
        self.folder.cleanup()

    def test_two_runs_in_one_process_and_moment_keep_two_directories(self):
        with mock.patch.object(install_run_module, "time", FrozenTime()):
            apply(self.home, self.state)
            apply(self.home, self.state, reply_form=self.reply)
        names = sorted(path.name for path in (self.state / "install").iterdir())
        self.assertEqual(len(names), 2, names)

    def test_a_run_name_that_is_taken_refuses_without_touching_it(self):
        with (
            mock.patch.object(install_run_module, "time", FrozenTime()),
            mock.patch.object(install_run_module.secrets, "token_hex", return_value="ab"),
        ):
            apply(self.home, self.state)
            run = next((self.state / "install").iterdir())
            before = (run / "manifest.json").read_bytes()
            settings = (self.home / CLAUDE).read_bytes()
            with self.assertRaises(InstallFault):
                apply(self.home, self.state, reply_form=self.reply)
        self.assertEqual((run / "manifest.json").read_bytes(), before)
        self.assertEqual((self.home / CLAUDE).read_bytes(), settings)
        self.assertEqual(len(list((self.state / "install").iterdir())), 1)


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

    def test_an_unnamable_first_word_never_names_a_later_argument(self):
        self.assertEqual(entry_name_module.program('"$TOOL" deploy-key-abc'), "a command")
        self.assertEqual(entry_name_module.program("$(echo secret-value )"), "a command")
        self.assertEqual(entry_name_module.program("$(cat ~/.token | tr -d x)"), "a command")

    def test_an_assignment_with_a_quoted_value_is_skipped(self):
        self.assertEqual(entry_name_module.program("KEY=\"'ab/cd'\" tool"), "tool")


if __name__ == "__main__":
    unittest.main()
