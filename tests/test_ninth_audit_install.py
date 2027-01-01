"""Regression tests for the ninth audit's install findings."""

import json
import unittest

from install_case import CLAUDE, CODEX_AGENTS, CODEX_HOOKS, InstallCase

from symphron.install import apply, check, uninstall

HERMES_CONFIG = ".hermes/config.yaml"

FLUSH = """\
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


class SymlinkIntroducedAfterApply(InstallCase):
    def test_uninstall_leaves_a_link_introduced_after_apply_and_its_target_alone(self):
        apply(self.home, self.state, reply_form=self.reply())
        path = self.home / CODEX_AGENTS
        outside = self.home.parent / "dotfiles"
        outside.mkdir()
        moved = outside / "AGENTS.md"
        original = path.read_bytes()
        moved.write_bytes(original)
        path.unlink()
        path.symlink_to(moved)
        report = uninstall(self.state, self.home)
        item = next(f for f in report.files if f.file == str(path))
        self.assertEqual(item.status, "mismatch")
        self.assertTrue(path.is_symlink())
        self.assertEqual(moved.read_bytes(), original)

    def test_uninstall_leaves_a_link_introduced_over_a_modified_file_and_its_target(self):
        apply(self.home, self.state)
        path = self.home / CODEX_HOOKS
        outside = self.home.parent / "outside-hooks.json"
        installed = path.read_bytes()
        outside.write_bytes(installed)
        path.unlink()
        path.symlink_to(outside)
        report = uninstall(self.state, self.home)
        item = next(f for f in report.files if f.file == str(path))
        self.assertEqual(item.status, "mismatch")
        self.assertTrue(path.is_symlink())
        self.assertEqual(outside.read_bytes(), installed)

    def test_a_manifest_written_before_the_link_key_keeps_following_the_link(self):
        path = self.home / CODEX_HOOKS
        before = path.read_bytes()
        apply(self.home, self.state)
        outside = self.home.parent / "outside-hooks.json"
        installed = path.read_bytes()
        outside.write_bytes(installed)
        path.unlink()
        path.symlink_to(outside)
        manifest = self.state / "install" / self.runs()[0] / "manifest.json"
        document = json.loads(manifest.read_text(encoding="utf-8"))
        for item in document["items"]:
            item.pop("link", None)
            item.pop("real", None)
        manifest.write_text(json.dumps(document), encoding="utf-8")
        report = uninstall(self.state, self.home)
        item = next(f for f in report.files if f.file == str(path))
        self.assertEqual(item.status, "restored")
        self.assertTrue(path.is_symlink())
        self.assertEqual(outside.read_bytes(), before)

    def test_an_old_manifest_refuses_a_link_in_place_of_a_file_the_run_created(self):
        apply(self.home, self.state, reply_form=self.reply())
        path = self.home / CODEX_AGENTS
        outside = self.home.parent / "outside-agents.md"
        installed = path.read_bytes()
        outside.write_bytes(installed)
        path.unlink()
        path.symlink_to(outside)
        manifest = self.state / "install" / self.runs()[0] / "manifest.json"
        document = json.loads(manifest.read_text(encoding="utf-8"))
        for item in document["items"]:
            item.pop("link", None)
            item.pop("real", None)
        manifest.write_text(json.dumps(document), encoding="utf-8")
        report = uninstall(self.state, self.home)
        item = next(f for f in report.files if f.file == str(path))
        self.assertEqual(item.status, "mismatch")
        self.assertTrue(path.is_symlink())
        self.assertEqual(outside.read_bytes(), installed)


class LoneSurrogate(InstallCase):
    def test_a_hooks_file_with_an_escaped_lone_surrogate_applies(self):
        self.write(CLAUDE, '{"note": "\\ud800", "hooks": {}}\n')
        report = apply(self.home, self.state)
        claude = next(r for r in report.agents if r.name == "claude-code")
        self.assertEqual(claude.status, "written")
        text = (self.home / CLAUDE).read_text(encoding="utf-8")
        self.assertIn("\\ud800", text)
        document = json.loads(text)
        self.assertEqual(document["note"], "\ud800")
        self.assertTrue(document["hooks"])

    def test_a_drifted_hooks_file_with_a_lone_surrogate_uninstalls(self):
        self.write(CLAUDE, '{"note": "\\ud800", "hooks": {}}\n')
        apply(self.home, self.state)
        document = json.loads((self.home / CLAUDE).read_text(encoding="utf-8"))
        document["outputStyle"] = "someone-else"
        self.write(CLAUDE, json.dumps(document))
        report = uninstall(self.state, self.home)
        item = next(f for f in report.files if f.file == str(self.home / CLAUDE))
        self.assertNotIn("refused", item.status)
        kept = json.loads((self.home / CLAUDE).read_text(encoding="utf-8"))
        self.assertEqual(kept["note"], "\ud800")
        self.assertEqual(kept["outputStyle"], "someone-else")
        self.assertFalse(kept.get("hooks"))


class AbsentReplyFormSourceDigest(InstallCase):
    def test_the_absent_verdict_hashes_the_source_with_crlf_folded(self):
        self.write(CODEX_AGENTS, "hello\n")
        reply = self.reply("Speak plainly.\r\nSecond line.\r\n")
        before = check(self.home, self.state, reply_form=reply)
        codex = next(a for a in before.agents if a.name == "codex")
        self.assertEqual(codex.reply_form_check.state, "absent")
        apply(self.home, self.state, reply_form=reply)
        after = check(self.home, self.state, reply_form=reply)
        codex_after = next(a for a in after.agents if a.name == "codex")
        self.assertEqual(codex_after.reply_form_check.state, "matching")
        self.assertEqual(codex_after.reply_form_check.source, codex.reply_form_check.source)


class HermesTwoSpaceList(InstallCase):
    def test_apply_reads_and_extends_a_block_list_at_the_event_key_indent(self):
        self.write(HERMES_CONFIG, FLUSH)
        report = apply(self.home, self.state)
        hermes = next(r for r in report.agents if r.name == "hermes")
        self.assertEqual(hermes.status, "written")
        text = (self.home / HERMES_CONFIG).read_text(encoding="utf-8")
        self.assertIn(
            "  pre_llm_call:\n"
            "  - command: 'other-tool pre'\n"
            "    timeout: 3\n"
            "  - command: 'symphron hook hermes'\n"
            "    timeout: 15\n",
            text,
        )
        self.assertIn("  post_llm_call:\n", text)
        uninstall(self.state, self.home)
        self.assertEqual((self.home / HERMES_CONFIG).read_text(encoding="utf-8"), FLUSH)


if __name__ == "__main__":
    unittest.main()
