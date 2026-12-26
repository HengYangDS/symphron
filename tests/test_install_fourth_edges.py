"""Install edge cases the fourth audit found."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from install_case import CLAUDE, CODEX_AGENTS, CODEX_HOOKS, HERMES_SOUL, InstallCase

from symphron.install import (
    ENTRIES,
    InstallFault,
    apply,
    check,
    check_result,
    convention_text,
    entry_name,
    fileio,
    hermes_hooks,
    install_run,
    plan,
    trust,
    uninstall,
)
from symphron.install import inspect as inspect_module

EVENTS = ENTRIES["hermes"]["events"]
COMMAND = "symphron hook hermes"


class CarrierReadError(InstallCase):
    def test_a_carrier_file_that_cannot_be_read_is_refused_and_the_others_are_written(self):
        (self.home / CLAUDE).unlink()
        (self.home / CLAUDE).mkdir()
        report = apply(self.home, self.state)
        statuses = {agent["name"]: agent["status"] for agent in report["agents"]}
        self.assertTrue(statuses["claude-code"].startswith("refused: "), statuses)
        self.assertEqual(statuses["codex"], "written")
        self.assertIn("symphron hook codex", self.commands(CODEX_HOOKS, "UserPromptSubmit"))


class HermesFlow(InstallCase):
    def path(self):
        return self.home / ".hermes" / "config.yaml"

    def test_a_flow_item_on_the_line_after_a_bare_dash_is_refused(self):
        text = (
            "hooks:\n  pre_llm_call:\n    -\n      {command: 'symphron hook hermes', timeout: 15}\n"
        )
        with self.assertRaises(InstallFault):
            hermes_hooks.states(text, self.path(), EVENTS, COMMAND, 15)

    def test_a_hooks_key_with_no_space_before_its_comment_is_not_a_mapping(self):
        for text in (
            "model: x\nhooks:# comment\n",
            "hooks:\n  pre_llm_call:# comment\n",
        ):
            with self.subTest(text=text):
                with self.assertRaises(InstallFault):
                    hermes_hooks.states(text, self.path(), EVENTS, COMMAND, 15)

    def test_a_field_given_twice_in_one_item_is_refused(self):
        text = (
            "hooks:\n  pre_llm_call:\n    - command: 'symphron hook hermes'\n"
            "      command: other-tool\n      timeout: 15\n"
        )
        with self.assertRaises(InstallFault):
            hermes_hooks.states(text, self.path(), EVENTS, COMMAND, 15)

    def test_an_item_with_an_unknown_field_is_stale(self):
        text = (
            "hooks:\n  pre_llm_call:\n    - command: 'symphron hook hermes'\n"
            "      timeout: 15\n      extra: 1\n"
        )
        found = hermes_hooks.states(text, self.path(), EVENTS, COMMAND, 15)
        self.assertEqual(found["pre_llm_call"], "stale")

    def test_text_after_a_quoted_command_is_refused(self):
        text = "hooks:\n  pre_llm_call:\n    - command: 'symphron hook hermes' extra\n"
        with self.assertRaises(InstallFault):
            hermes_hooks.states(text, self.path(), EVENTS, COMMAND, 15)


class ProgramNames(unittest.TestCase):
    def test_an_option_operand_is_never_named_as_the_program(self):
        self.assertEqual(entry_name.program("sudo -p hunter2 /usr/local/bin/myhook"), "myhook")
        self.assertEqual(entry_name.program("nice -n 10 /usr/bin/tool"), "tool")
        self.assertEqual(entry_name.program("env -u API_TOKEN /usr/bin/tool"), "tool")
        self.assertEqual(entry_name.program("cd -P /tmp/project && tool"), "tool")
        self.assertEqual(entry_name.program("timeout 5 tool"), "tool")
        self.assertEqual(entry_name.program("sudo -E /usr/bin/tool"), "tool")
        self.assertEqual(entry_name.program("sudo --unknown-value thing tool"), "a command")


class UnknownKind(InstallCase):
    def test_an_unknown_manifest_kind_is_refused_without_touching_the_file(self):
        apply(self.home, self.state)
        manifest = next((self.state / "install").glob("*/manifest.json"))
        data = json.loads(manifest.read_text(encoding="utf-8"))
        target = data["items"][0]
        target["kind"] = "mystery"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        path = self.home / CLAUDE
        path.write_text(path.read_text(encoding="utf-8") + " ", encoding="utf-8")
        before = path.read_bytes()
        report = uninstall(self.state)
        statuses = [item["status"] for item in report["files"]]
        self.assertTrue(
            any(status.startswith("refused: ") and "mystery" in status for status in statuses),
            statuses,
        )
        self.assertEqual(path.read_bytes(), before)


class WroteHash(unittest.TestCase):
    def test_wrote_hashes_the_bytes_given_not_what_the_file_holds_later(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            run = install_run.Run(root / "state")
            path = root / "file.md"
            path.write_text("before", encoding="utf-8")
            run.record(path, kind="block", agent="codex", added=[], data=b"before")
            path.write_text("changed elsewhere", encoding="utf-8")
            run.wrote(path, b"what the run wrote")
            manifest = json.loads((run.root / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(
                manifest["items"][0]["after_sha256"], fileio.sha256(b"what the run wrote")
            )


class BlockDrift(InstallCase):
    def test_an_uninstall_that_cannot_find_the_block_does_not_rewrite_the_file(self):
        apply(self.home, self.state, reply_form=self.reply())
        path = self.write(CODEX_AGENTS, "my own words\n")
        before = path.stat()
        report = uninstall(self.state)
        after = path.stat()
        status = next(item["status"] for item in report["files"] if item["file"] == str(path))
        self.assertEqual(status, "mismatch")
        self.assertEqual((after.st_ino, after.st_mtime_ns), (before.st_ino, before.st_mtime_ns))


class EmptyHooks(InstallCase):
    def test_an_empty_hooks_object_before_the_run_is_kept_by_uninstall(self):
        self.write(CLAUDE, {"hooks": {}, "outputStyle": "kept"})
        before = (self.home / CLAUDE).read_bytes()
        apply(self.home, self.state)
        uninstall(self.state)
        self.assertEqual((self.home / CLAUDE).read_bytes(), before)


class UnreadableSkills(InstallCase):
    def test_a_skills_folder_that_cannot_be_searched_is_unreadable(self):
        apply(self.home, self.state)
        folder = self.home / ".claude" / "skills"
        os.chmod(folder, 0o000)
        try:
            found = inspect_module.skill_states(self.home, "claude-code")
        finally:
            os.chmod(folder, 0o700)
        self.assertEqual(set(found.values()), {"unreadable"})


class CheckEdges(InstallCase):
    def test_a_record_fault_makes_chats_not_checkable(self):
        self.state.mkdir(parents=True, exist_ok=True)
        (self.state / "config.toml").write_text("[[record]\nname = 1\n", encoding="utf-8")
        report = check(self.home, self.state)
        self.assertEqual(report["chats"], [])
        self.assertIn("records cannot be read", report.get("chats_fault", ""))

    def test_the_reply_form_fix_names_the_block_files(self):
        apply(self.home, self.state)
        report = check(self.home, self.state)
        claude = next(agent for agent in report["agents"] if agent["name"] == "claude-code")
        fix = claude["reply_form_check"]["fix"]
        self.assertIn(str(self.home / CODEX_AGENTS), fix)
        self.assertIn(str(self.home / HERMES_SOUL), fix)
        self.assertIn("outputStyle", fix)

    def test_an_absent_block_names_the_install_and_waits(self):
        report = check(self.home, self.state, reply_form=self.reply())
        codex = next(agent for agent in report["agents"] if agent["name"] == "codex")
        verdict = codex["reply_form_check"]
        self.assertEqual(verdict["state"], "absent")
        self.assertIn("not installed", verdict["fix"])
        result = check_result(report)
        self.assertEqual(result.state, "waiting")
        self.assertIn("fix", [field.label for field in result.fields])


class TrustEdges(unittest.TestCase):
    def test_a_temporary_folder_that_cannot_be_made_is_unread(self):
        with mock.patch(
            "symphron.install.trust.tempfile.TemporaryDirectory",
            side_effect=OSError(28, "No space left"),
        ):
            found = trust.codex(Path("/nonexistent-home"), "/usr/bin/codex", ["Stop"], COMMAND)
        self.assertTrue(found["Stop"].startswith("unread: no temporary folder"), found)

    def test_a_disabled_entry_keeps_its_trust_state(self):
        source = "/tmp/home/.codex/hooks.json"
        reply = {
            "data": [
                {
                    "hooks": [
                        {
                            "eventName": "stop",
                            "sourcePath": source,
                            "trustStatus": "untrusted",
                            "enabled": False,
                            "command": COMMAND,
                        }
                    ]
                }
            ]
        }
        found = trust._codex_states(reply, Path(source), ["Stop"], COMMAND)
        self.assertEqual(found["Stop"], "disabled/untrusted")
        self.assertIsNotNone(trust.fix("codex", found))


if __name__ == "__main__":
    unittest.main()


class NonCanonicalBlock(InstallCase):
    def test_plan_and_apply_agree_on_a_block_with_extra_blank_lines(self):
        body = f"Speak plainly.\n\n{convention_text().strip()}"
        block = (
            f"<!-- symphron:reply-form:begin -->\n\n{body}\n\n<!-- symphron:reply-form:end -->\n"
        )
        path = self.write(CODEX_AGENTS, block)
        report = plan(self.home, reply_form=self.reply("Speak plainly.\n"))
        states = {agent["name"]: agent["reply_form"] for agent in report["agents"]}
        self.assertEqual(states["codex"], "would replace")
        result = apply(self.home, self.state, reply_form=self.reply("Speak plainly.\n"))
        status = next(a["status"] for a in result["agents"] if a["file"] == str(path))
        self.assertEqual(status, "written")
        self.assertIn(f"<!-- symphron:reply-form:begin -->\n{body}\n", path.read_text())
