"""Regression tests for the fifth audit's install and hook findings."""

import json
import os
import unittest

from install_case import CLAUDE, InstallCase

from symphron.install import (
    ENTRIES,
    InstallFault,
    apply,
    check_result,
    hermes_hooks,
    uninstall,
)
from symphron.install import report as report_shape

EVENTS = ENTRIES["hermes"]["events"]
COMMAND = "symphron hook hermes"


class HermesRootAndQuoting(InstallCase):
    def path(self):
        return self.home / ".hermes" / "config.yaml"

    def test_a_root_that_is_not_a_mapping_is_refused(self):
        for text in ("- one\n- two\n", "just a scalar\n", "{}", "- x\n"):
            with self.subTest(text=text), self.assertRaises(InstallFault):
                hermes_hooks.with_entries(text, self.path(), {}, COMMAND, 15)

    def test_quoted_tabs_and_escapes_read_as_yaml_reads_them(self):
        self.assertEqual(hermes_hooks._scalar("'a''b'", "x"), "a'b")
        self.assertEqual(hermes_hooks._scalar('"echo \\"hi\\""', "x"), 'echo "hi"')
        text = (
            "model: x\nhooks:\n  pre_llm_call:\n    - command: \"printf 'a\\tb'\"\n"
            "      args:\n        - one\n"
        )
        entries = hermes_hooks.states(text, self.path(), EVENTS, COMMAND, 15)
        self.assertEqual(set(entries), set(EVENTS))


class DriftUninstall(InstallCase):
    def test_a_preexisting_empty_event_key_is_kept_after_a_drifted_uninstall(self):
        self.write(CLAUDE, {"hooks": {"Stop": []}})
        apply(self.home, self.state)
        document = json.loads((self.home / CLAUDE).read_text(encoding="utf-8"))
        self.assertIn("Stop", document["hooks"])
        document["hooks"].setdefault("PreToolUse", []).append(
            {"hooks": [{"type": "command", "command": "other-tool"}]}
        )
        (self.home / CLAUDE).write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        report = uninstall(self.state, self.home)
        after = json.loads((self.home / CLAUDE).read_text(encoding="utf-8"))
        self.assertIn("Stop", after.get("hooks", {}))
        self.assertEqual(after["hooks"]["Stop"], [])
        self.assertTrue(report.files)


class ReportWaiting(InstallCase):
    def test_an_unreleased_run_sets_waiting(self):
        report = report_shape.CheckReport(
            runs=(report_shape.RunReport(name="run-1", manifest=False),)
        )
        result = check_result(report)
        self.assertEqual(result.state, "waiting")


class UnreadableState(InstallCase):
    def test_an_unreadable_state_entry_keeps_the_run_and_reports_it(self):
        if os.geteuid() == 0:
            self.skipTest("permission bits do not bind root")
        apply(self.home, self.state)
        runs = list((self.state / "install").iterdir())
        self.assertTrue(runs)
        (runs[0] / "manifest.json").chmod(0)
        try:
            report = uninstall(self.state, self.home)
        finally:
            (runs[0] / "manifest.json").chmod(0o600)
        self.assertTrue(any("interrupted" in each.status for each in report.files))


if __name__ == "__main__":
    unittest.main()
