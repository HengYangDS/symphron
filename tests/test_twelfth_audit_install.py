"""Twelfth audit: install fixes — the reply form is kept verbatim, the agent homes follow their
environment variables, and a removed block restores the file's original ending."""

import os
import unittest
from pathlib import Path
from unittest import mock

from install_case import InstallCase
from test_install import apply, uninstall

from symphron.install import inspect
from symphron.install import install as install_module


class ReplyFormVerbatim(unittest.TestCase):
    def test_a_reply_form_keeps_its_indentation(self):
        body = inspect.block_body("  - nested item\n")
        self.assertTrue(body.startswith("  - nested item\n\n"))
        block = install_module._with_block("", body)
        self.assertIn("\n  - nested item\n", block)


class AgentHomes(unittest.TestCase):
    def test_the_agent_homes_follow_their_variables(self):
        home = Path("/tmp/home")
        with mock.patch.dict(
            os.environ, {"CODEX_HOME": "/srv/codex", "HERMES_HOME": "/srv/hermes"}
        ):
            self.assertEqual(inspect.entry_path(home, "codex"), Path("/srv/codex/hooks.json"))
            self.assertEqual(inspect.block_path(home, "hermes"), Path("/srv/hermes/SOUL.md"))
            self.assertEqual(
                inspect.skill_path(home, "hermes", "symphron-record"),
                Path("/srv/hermes/skills/symphron-record/SKILL.md"),
            )
            self.assertEqual(install_module.target_home("/srv/codex/hooks.json", home), home)
            self.assertEqual(
                install_module.target_home("/srv/hermes/skills/symphron-record/SKILL.md", home),
                home,
            )


class BlockEnding(unittest.TestCase):
    def test_removing_a_block_restores_the_original_ending(self):
        for original in ("alpha", "alpha\n", "alpha\n\n"):
            with self.subTest(original=original):
                block = install_module._with_block(original, "body")
                self.assertEqual(
                    install_module._without_block(block, original[len(original.rstrip("\n")) :]),
                    original,
                )


class CreatedBlockEdit(InstallCase):
    def test_an_uninstall_keeps_a_created_block_file_the_person_edited(self):
        apply(self.home, self.state, reply_form=self.reply())
        path = self.home / ".codex" / "AGENTS.md"
        self.assertTrue(path.exists())
        path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        report = uninstall(self.state, self.home)
        self.assertTrue(path.exists())
        self.assertTrue(any(item.status == "mismatch" for item in report.files))
