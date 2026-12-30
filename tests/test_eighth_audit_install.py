"""Eighth audit: install fixes — CRLF comparison, unreadable carriers, pruning outside the home,
a Hermes created event left by a comment, and redirections before a foreign program."""

import json
import unittest

from install_case import CODEX_AGENTS, HERMES_SOUL, InstallCase

from symphron.install import apply, check, entry_name, uninstall

FOREIGN = """\
model:
  default: invented
hooks:
  pre_llm_call:
    - command: 'other-tool pre'
      timeout: 3
  output_spill:
    max_chars: 1024
terminal:
  timeout: 180
"""


class CrlfCheck(InstallCase):
    def test_a_crlf_carrier_matches_its_lf_source_after_apply(self):
        self.write(CODEX_AGENTS, "hello\r\nworld\r\n")
        reply = self.reply()
        apply(self.home, self.state, reply_form=reply)
        report = check(self.home, self.state, reply_form=reply)
        codex = next(agent for agent in report.agents if agent.name == "codex")
        self.assertEqual(codex.reply_form_check.state, "matching")


class UnreadableCarrier(InstallCase):
    def test_an_unreadable_carrier_is_not_verified_and_others_still_write(self):
        self.write(HERMES_SOUL, "keep\n")
        hermes = self.home / ".hermes"
        hermes.chmod(0o000)
        try:
            report = check(self.home, self.state, reply_form=self.reply())
            agent = next(a for a in report.agents if a.name == "hermes")
            self.assertEqual(agent.reply_form_check.state, "not verified")
            self.assertIn("cannot be read", agent.reply_form_check.fix)
            applied = apply(self.home, self.state, reply_form=self.reply())
            hermes_result = next(r for r in applied.agents if r.name == "hermes")
            self.assertIn("refused", hermes_result.status)
            claude = next(a for a in applied.agents if a.name == "claude-code")
            self.assertNotIn("refused", claude.status)
        finally:
            hermes.chmod(0o700)


class PruneOutside(InstallCase):
    def test_a_refused_manifest_item_does_not_prune_a_folder_outside_the_home(self):
        apply(self.home, self.state)
        outside = self.home.parent / "empty-victim"
        outside.mkdir()
        run = self.state / "install" / self.runs()[0]
        manifest = run / "manifest.json"
        document = json.loads(manifest.read_text(encoding="utf-8"))
        document["items"].append(
            {
                "file": str(outside / "x"),
                "kind": "skill",
                "folders": [str(outside)],
                "added": [],
            }
        )
        manifest.write_text(json.dumps(document), encoding="utf-8")
        report = uninstall(self.state, self.home)
        self.assertTrue(any("refused" in item.status for item in report.files))
        self.assertTrue(outside.exists())


class HermesDriftComment(InstallCase):
    def test_uninstall_drops_a_created_event_whose_only_rest_is_a_comment(self):
        config = ".hermes/config.yaml"
        self.write(config, FOREIGN)
        apply(self.home, self.state)
        path = self.home / config
        text = path.read_text(encoding="utf-8")
        self.assertIn("post_llm_call:", text)
        drifted = text.replace(
            "  post_llm_call:\n", "  post_llm_call:\n    # keep this note\n"
        ).replace("timeout: 180", "timeout: 360")
        path.write_text(drifted, encoding="utf-8")
        uninstall(self.state, self.home)
        result = path.read_text(encoding="utf-8")
        self.assertNotIn("post_llm_call", result)
        self.assertIn("timeout: 360", result)


class Redirection(InstallCase):
    def test_a_redirection_before_the_program_is_skipped(self):
        self.assertEqual(entry_name.program("2>/dev/null curl https://example"), "curl")
        self.assertEqual(entry_name.program(">/tmp/log tool"), "tool")
        self.assertEqual(entry_name.program("2> /tmp/log curl https://example"), "curl")
        self.assertEqual(entry_name.program("2>> out cmd"), "cmd")
        self.assertEqual(entry_name.program("<< EOF cat"), "cat")
        self.assertEqual(entry_name.program(">& /tmp/log curl"), "curl")
        self.assertEqual(entry_name.program("2>& 1 curl"), "curl")
        self.assertEqual(entry_name.program("<& 0 tool"), "tool")


if __name__ == "__main__":
    unittest.main()
