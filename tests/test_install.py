"""The install command's plan and apply over invented configuration files."""

import unittest
from pathlib import Path
from unittest import mock

from install_case import CLAUDE, CODEX_AGENTS, CODEX_HOOKS, HERMES_SOUL, REPLY, InstallCase

from symphron.install import InstallFault, apply, convention_text, plan, uninstall
from symphron.install import install as install_module


class Install(InstallCase):
    # The plan.

    def test_the_plan_changes_nothing_and_names_each_agent(self):
        before = self.digest(CLAUDE), self.digest(CODEX_HOOKS)
        report = plan(self.home)
        self.assertEqual((self.digest(CLAUDE), self.digest(CODEX_HOOKS)), before)
        names = [agent["name"] for agent in report["agents"]]
        self.assertEqual(names, ["claude-code", "codex", "hermes"])

    def test_the_plan_reports_an_absent_agent(self):
        report = plan(self.home)
        hermes = next(a for a in report["agents"] if a["name"] == "hermes")
        self.assertFalse(hermes["present"])

    def test_the_plan_names_the_carriers_a_reply_form_would_touch(self):
        report = plan(self.home, reply_form=self.reply())
        states = {agent["name"]: agent["reply_form"] for agent in report["agents"]}
        self.assertEqual(states["codex"], "would create")
        self.assertEqual(states["hermes"], "would create")

    def test_the_plan_refuses_a_reply_form_that_cannot_be_read(self):
        missing = Path(self.folder.name) / "missing.md"
        with self.assertRaises(InstallFault):
            plan(self.home, reply_form=missing)
        self.assertFalse((self.home / CODEX_AGENTS).exists())

    def test_the_plan_reports_a_refused_hooks_file_as_unknown(self):
        self.write(CODEX_HOOKS, "{not json")
        report = plan(self.home)
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        self.assertEqual(set(codex["entries"].values()), {"unknown"})

    # The apply.

    def test_the_apply_adds_entries_beside_other_tools(self):
        before = self.read(CLAUDE)["hooks"]["PreToolUse"]
        apply(self.home, self.state)
        self.assertIn("symphron hook claude-code", self.commands(CLAUDE, "UserPromptSubmit"))
        self.assertIn("other-tool prompt", self.commands(CLAUDE, "UserPromptSubmit"))
        self.assertEqual(self.read(CLAUDE)["outputStyle"], "kept")
        self.assertEqual(self.read(CLAUDE)["hooks"]["PreToolUse"], before)
        self.assertIn("symphron hook codex", self.commands(CODEX_HOOKS, "UserPromptSubmit"))

    def test_the_apply_creates_a_hooks_key_that_is_absent(self):
        self.write(CLAUDE, {"model": "kept"})
        apply(self.home, self.state)
        self.assertIn("symphron hook claude-code", self.commands(CLAUDE, "UserPromptSubmit"))
        self.assertEqual(self.read(CLAUDE)["model"], "kept")

    def test_the_apply_writes_each_event_once(self):
        apply(self.home, self.state)
        apply(self.home, self.state)
        for event in ("UserPromptSubmit", "SessionStart", "Stop", "StopFailure", "Interrupt"):
            self.assertEqual(
                self.commands(CLAUDE, event).count("symphron hook claude-code"), 1, event
            )

    def test_an_entry_under_an_older_matcher_is_reported_and_replaced(self):
        document = self.read(CLAUDE)
        document["hooks"]["SessionStart"] = [
            {
                "matcher": "resume|compact",
                "hooks": [
                    {"type": "command", "command": "symphron hook claude-code", "timeout": 10}
                ],
            }
        ]
        self.write(CLAUDE, document)
        report = plan(self.home)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["entries"]["SessionStart"], "stale")
        apply(self.home, self.state)
        groups = [
            group
            for group in self.read(CLAUDE)["hooks"]["SessionStart"]
            if any(
                entry.get("command") == "symphron hook claude-code"
                for entry in group.get("hooks", [])
            )
        ]
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["matcher"], "startup|resume|compact|fork|clear")

    def test_the_apply_keeps_the_file_mode(self):
        path = self.home / CLAUDE
        path.chmod(0o600)
        apply(self.home, self.state)
        self.assertEqual(path.stat().st_mode & 0o7777, 0o600)

    def test_the_apply_keeps_a_symbolic_link(self):
        target = Path(self.folder.name) / "dotfiles" / "settings.json"
        target.parent.mkdir()
        target.write_text((self.home / CLAUDE).read_text(encoding="utf-8"), encoding="utf-8")
        (self.home / CLAUDE).unlink()
        (self.home / CLAUDE).symlink_to(target)
        apply(self.home, self.state)
        self.assertTrue((self.home / CLAUDE).is_symlink())
        self.assertIn("symphron hook claude-code", target.read_text(encoding="utf-8"))

    def test_a_configuration_that_cannot_be_read_is_named_and_the_rest_still_written(self):
        self.write(CODEX_HOOKS, "{not json\n")
        report = apply(self.home, self.state)
        codex = next(a for a in report["agents"] if a["name"] == "codex")
        self.assertIn("refused", codex["status"])
        self.assertIn("symphron hook claude-code", self.commands(CLAUDE, "UserPromptSubmit"))

    def test_a_configuration_that_is_not_utf8_is_refused(self):
        (self.home / CLAUDE).write_bytes(b"\xff\xfe{}")
        report = apply(self.home, self.state)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertIn("refused", claude["status"])
        self.assertEqual((self.home / CLAUDE).read_bytes(), b"\xff\xfe{}")

    def test_a_configuration_past_the_depth_limit_is_refused(self):
        document = '{"hooks": {}, "deep": ' + "[" * 1000 + "0" + "]" * 1000 + "}"
        (self.home / CLAUDE).write_text(document, encoding="utf-8")

        report = apply(self.home, self.state)

        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertIn("refused", claude["status"])

    def test_a_failed_run_restores_every_file(self):
        directory = self.home / ".codex"
        before = (self.digest(CLAUDE), self.digest(CODEX_HOOKS))
        directory.chmod(0o555)
        try:
            with self.assertRaises(InstallFault):
                apply(self.home, self.state)
        finally:
            directory.chmod(0o755)
        self.assertEqual((self.digest(CLAUDE), self.digest(CODEX_HOOKS)), before)
        self.assertEqual(self.runs(), [])

    def test_a_failure_while_writing_a_block_restores_every_file(self):
        hermes = self.home / ".hermes"
        hermes.mkdir()
        before = (
            self.digest(CLAUDE),
            self.digest(CODEX_HOOKS),
            (self.home / CODEX_AGENTS).exists(),
        )
        hermes.chmod(0o555)
        try:
            with self.assertRaises(InstallFault):
                apply(self.home, self.state, reply_form=self.reply())
        finally:
            hermes.chmod(0o755)
        self.assertEqual(
            (
                self.digest(CLAUDE),
                self.digest(CODEX_HOOKS),
                (self.home / CODEX_AGENTS).exists(),
            ),
            before,
        )
        self.assertEqual(self.runs(), [])

    def test_the_reply_form_is_one_block_in_the_carriers_that_hold_text(self):
        apply(self.home, self.state, reply_form=self.reply())
        for relative in (CODEX_AGENTS, HERMES_SOUL):
            text = (self.home / relative).read_text(encoding="utf-8")
            self.assertIn(
                "<!-- symphron:reply-form:begin -->\n"
                f"{REPLY.strip()}\n\n{convention_text().strip()}\n"
                "<!-- symphron:reply-form:end -->\n",
                text,
            )
            self.assertEqual(text.count("symphron:reply-form:begin"), 1)

    def test_the_reply_form_block_is_replaced_in_place(self):
        apply(self.home, self.state, reply_form=self.reply())
        apply(self.home, self.state, reply_form=self.reply("A second reply form.\n"))
        self.assertEqual(
            (self.home / CODEX_AGENTS).read_text(encoding="utf-8"),
            "<!-- symphron:reply-form:begin -->\n"
            f"A second reply form.\n\n{convention_text().strip()}\n"
            "<!-- symphron:reply-form:end -->\n",
        )

    def test_a_marker_inside_the_reply_form_is_refused(self):
        with self.assertRaises(InstallFault):
            apply(
                self.home,
                self.state,
                reply_form=self.reply("x\n<!-- symphron:reply-form:begin -->\n"),
            )

    def test_a_broken_block_is_refused_and_changes_nothing(self):
        broken = self.write(CODEX_AGENTS, "<!-- symphron:reply-form:begin -->\nno end\n")
        before = broken.read_bytes()
        report = apply(self.home, self.state, reply_form=self.reply())
        codex = [a for a in report["agents"] if a["file"] == str(broken)]
        self.assertIn("refused", codex[0]["status"])
        self.assertEqual(broken.read_bytes(), before)

    def test_no_block_is_written_without_a_reply_form_file(self):
        apply(self.home, self.state)
        self.assertFalse((self.home / HERMES_SOUL).exists())
        self.assertFalse((self.home / CODEX_AGENTS).exists())

    def test_an_entry_with_another_timeout_is_reported_stale_and_refreshed(self):
        document = self.read(CLAUDE)
        document["hooks"]["UserPromptSubmit"] = [
            {"hooks": [{"type": "command", "command": "symphron hook claude-code", "timeout": 1}]}
        ]
        self.write(CLAUDE, document)
        report = plan(self.home)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["entries"]["UserPromptSubmit"], "stale")
        apply(self.home, self.state)
        entries = [
            entry
            for group in self.read(CLAUDE)["hooks"]["UserPromptSubmit"]
            for entry in group.get("hooks", [])
            if entry.get("command") == "symphron hook claude-code"
        ]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["timeout"], install_module.TIMEOUT)

    def own(self, event, document):
        return [
            entry
            for group in document["hooks"][event]
            for entry in group.get("hooks", [])
            if entry.get("command") == "symphron hook claude-code"
        ]

    def test_a_second_entry_with_another_timeout_is_reported_stale_and_replaced(self):
        apply(self.home, self.state)
        document = self.read(CLAUDE)
        current = self.own("Stop", document)[0]
        document["hooks"]["Stop"] = [
            {"hooks": [{"type": "command", "command": "other-tool stop"}]},
            {"hooks": [current]},
            {"hooks": [dict(current, timeout=1)]},
        ]
        self.write(CLAUDE, document)
        claude = next(a for a in plan(self.home)["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["entries"]["Stop"], "stale")
        apply(self.home, self.state)
        after = self.read(CLAUDE)
        self.assertEqual(self.own("Stop", after), [current])
        self.assertEqual(
            [entry["command"] for entry in after["hooks"]["Stop"][0]["hooks"]],
            ["other-tool stop"],
        )

    def test_a_second_entry_under_another_matcher_is_reported_stale_and_replaced(self):
        apply(self.home, self.state)
        document = self.read(CLAUDE)
        current = self.own("SessionStart", document)[0]
        document["hooks"]["SessionStart"].append({"matcher": "startup", "hooks": [dict(current)]})
        self.write(CLAUDE, document)
        claude = next(a for a in plan(self.home)["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["entries"]["SessionStart"], "stale")
        apply(self.home, self.state)
        after = self.read(CLAUDE)
        self.assertEqual(self.own("SessionStart", after), [current])
        self.assertEqual(
            [group.get("matcher") for group in after["hooks"]["SessionStart"]],
            [install_module.ENTRIES["claude-code"]["events"]["SessionStart"]],
        )

    def test_an_entry_without_its_type_is_reported_stale_and_refreshed(self):
        document = self.read(CLAUDE)
        document["hooks"]["Stop"] = [
            {"hooks": [{"command": "symphron hook claude-code", "timeout": install_module.TIMEOUT}]}
        ]
        self.write(CLAUDE, document)
        report = plan(self.home)
        claude = next(a for a in report["agents"] if a["name"] == "claude-code")
        self.assertEqual(claude["entries"]["Stop"], "stale")
        apply(self.home, self.state)
        entries = [
            entry
            for group in self.read(CLAUDE)["hooks"]["Stop"]
            for entry in group.get("hooks", [])
            if entry.get("command") == "symphron hook claude-code"
        ]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["type"], "command")
        self.assertEqual(entries[0]["timeout"], install_module.TIMEOUT)

    def test_the_plan_reports_an_existing_carrier_without_a_block_as_would_write(self):
        self.write(CODEX_AGENTS, "Existing instructions.\n")
        report = plan(self.home, reply_form=self.reply())
        states = {agent["name"]: agent["reply_form"] for agent in report["agents"]}
        self.assertEqual(states["codex"], "would write")
        self.assertEqual(states["hermes"], "would create")

    def test_the_block_follows_one_blank_line_and_removal_leaves_no_residue(self):
        self.write(CODEX_AGENTS, "Existing instructions.\n")
        apply(self.home, self.state, reply_form=self.reply())
        path = self.home / CODEX_AGENTS
        self.assertEqual(
            path.read_text(encoding="utf-8"),
            "Existing instructions.\n\n<!-- symphron:reply-form:begin -->\n"
            f"{REPLY.strip()}\n\n{convention_text().strip()}\n"
            "<!-- symphron:reply-form:end -->\n",
        )
        path.write_text(path.read_text(encoding="utf-8") + "\nMore text.\n", encoding="utf-8")
        uninstall(self.state)
        self.assertEqual(path.read_text(encoding="utf-8"), "Existing instructions.\nMore text.\n")

    def test_removal_ends_a_remainder_without_a_newline_with_one(self):
        self.write(CODEX_AGENTS, "Existing instructions.\n")
        apply(self.home, self.state, reply_form=self.reply())
        path = self.home / CODEX_AGENTS
        path.write_text(path.read_text(encoding="utf-8") + "Tail without newline", encoding="utf-8")
        uninstall(self.state)
        self.assertEqual(
            path.read_text(encoding="utf-8"), "Existing instructions.\nTail without newline\n"
        )

    def test_removal_from_a_crlf_file_leaves_no_stray_blank_line(self):
        self.write(CODEX_AGENTS, "Line1\r\nLine2\r\n")
        apply(self.home, self.state, reply_form=self.reply())
        path = self.home / CODEX_AGENTS
        path.write_bytes(path.read_bytes() + b"\r\nMore\r\n")
        uninstall(self.state)
        self.assertEqual(path.read_bytes(), b"Line1\r\nLine2\nMore\r\n")

    def test_block_helpers_handle_empty_and_reversed_markers(self):
        begin, end = install_module.BEGIN, install_module.END
        block = f"{begin}\nbody\n{end}"
        self.assertEqual(install_module._with_block("", "body\n"), block + "\n")
        self.assertEqual(
            install_module._with_block("Text\n\n\n", "body"), "Text\n\n" + block + "\n"
        )
        self.assertEqual(
            install_module._with_block(f"head {block} tail", "new"),
            f"head {begin}\nnew\n{end} tail",
        )
        self.assertEqual(install_module._without_block("plain\n"), "plain\n")
        self.assertEqual(install_module._without_block(block), "")
        self.assertEqual(install_module._without_block(f"head\n{block}\ntail"), "head\ntail\n")
        for broken in (f"{end}\n{begin}", f"{begin} twice {begin}{end}"):
            with self.subTest(text=broken):
                with self.assertRaises(InstallFault):
                    install_module._with_block(broken, "body")
                with self.assertRaises(InstallFault):
                    install_module._without_block(broken)

    def test_a_failed_run_keeps_a_dangling_symbolic_link(self):
        soul = self.home / HERMES_SOUL
        soul.parent.mkdir()
        target = Path(self.folder.name) / "dotfiles" / "SOUL.md"
        target.parent.mkdir()
        soul.symlink_to(target)
        original = install_module.atomic_text

        def failing(path, data):
            if Path(path) == soul:
                raise OSError("No space left on device")
            return original(path, data)

        with (
            mock.patch.object(install_module, "atomic_text", side_effect=failing),
            self.assertRaises(InstallFault),
        ):
            apply(self.home, self.state, reply_form=self.reply())
        self.assertTrue(soul.is_symlink())
        self.assertFalse(target.exists())
        self.assertEqual(self.runs(), [])

    def test_the_uninstall_of_a_created_file_behind_a_link_removes_its_target(self):
        soul = self.home / HERMES_SOUL
        soul.parent.mkdir()
        target = Path(self.folder.name) / "dotfiles" / "SOUL.md"
        target.parent.mkdir()
        soul.symlink_to(target)
        apply(self.home, self.state, reply_form=self.reply())
        self.assertTrue(target.exists())
        uninstall(self.state)
        self.assertFalse(target.exists())
        self.assertTrue(soul.is_symlink())
        self.assertEqual(self.runs(), [])


if __name__ == "__main__":
    unittest.main()
