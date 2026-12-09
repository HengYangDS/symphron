"""The install command's Hermes entries: the YAML lines it writes into the `hooks:` block."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from symphron.install import apply, check, plan, uninstall

CONFIG = ".hermes/config.yaml"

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

OURS = "symphron hook hermes"

APPLIED = """\
model:
  default: invented
hooks:
  pre_llm_call:
    - command: 'other-tool pre'
      timeout: 3
    - command: 'symphron hook hermes'
      timeout: 15
  output_spill:
    max_chars: 1024
  post_llm_call:
    - command: 'symphron hook hermes'
      timeout: 15
terminal:
  timeout: 180
"""


class HermesHooks(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.home = Path(self.folder.name) / "home"
        self.state = Path(self.folder.name) / "state"
        self.home.mkdir()
        self.write(FOREIGN)

    def tearDown(self):
        self.folder.cleanup()

    def write(self, text, relative=CONFIG):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def text(self, relative=CONFIG):
        return (self.home / relative).read_text(encoding="utf-8")

    def digest(self, relative=CONFIG):
        return hashlib.sha256((self.home / relative).read_bytes()).hexdigest()

    def hermes(self, report):
        return next(agent for agent in report["agents"] if agent["name"] == "hermes")

    def test_the_apply_adds_beside_the_foreign_entry_and_creates_the_other_event(self):
        apply(self.home, self.state)
        text = self.text()
        self.assertIn("other-tool pre", text)
        self.assertEqual(text.count(OURS), 2)
        self.assertIn("post_llm_call:", text)

    def test_the_apply_leaves_every_other_line_as_it_was(self):
        before = self.text().splitlines()
        apply(self.home, self.state)
        after = self.text().splitlines()
        after = [line for line in after if OURS not in line]
        after = [line for line in after if line.strip() != "timeout: 15"]
        after = [line for line in after if line.strip() != "post_llm_call:"]
        self.assertEqual(after, before)

    def test_the_apply_writes_each_event_once(self):
        apply(self.home, self.state)
        apply(self.home, self.state)
        self.assertEqual(self.text().count(OURS), 2)

    def test_the_apply_creates_a_hooks_block_that_is_absent(self):
        self.write("model:\n  default: invented\n")
        apply(self.home, self.state)
        text = self.text()
        self.assertIn("hooks:", text)
        self.assertEqual(text.count(OURS), 2)
        self.assertTrue(text.startswith("model:\n  default: invented\n"))

    def test_the_plan_names_the_entries_and_writes_nothing(self):
        before = self.digest()
        report = plan(self.home, self.state)
        hermes = self.hermes(report)
        self.assertEqual(set(hermes["entries"].values()), {"missing"})
        self.assertEqual(self.digest(), before)

    def test_the_apply_refuses_a_hooks_value_that_is_not_a_mapping(self):
        self.write("hooks: []\n")
        report = apply(self.home, self.state)
        hermes = next(item for item in report["agents"] if item["name"] == "hermes")
        self.assertIn("refused", hermes["status"])
        self.assertEqual(self.text(), "hooks: []\n")

    def test_the_apply_refuses_an_event_that_is_not_a_list(self):
        self.write("hooks:\n  pre_llm_call: {}\n")
        report = apply(self.home, self.state)
        hermes = next(item for item in report["agents"] if item["name"] == "hermes")
        self.assertIn("refused", hermes["status"])
        self.assertEqual(self.text(), "hooks:\n  pre_llm_call: {}\n")

    def test_the_apply_refuses_two_hooks_keys(self):
        self.write("hooks:\n  pre_llm_call: []\nhooks:\n  post_llm_call: []\n")
        report = apply(self.home, self.state)
        hermes = next(item for item in report["agents"] if item["name"] == "hermes")
        self.assertIn("refused", hermes["status"])
        self.assertIn("more than one", hermes["status"])
        self.assertEqual(self.text(), "hooks:\n  pre_llm_call: []\nhooks:\n  post_llm_call: []\n")

    def test_the_apply_refuses_a_tab_indented_block(self):
        self.write("hooks:\n\tpre_llm_call:\n\t\t- command: 'other'\n")
        report = apply(self.home, self.state)
        hermes = next(item for item in report["agents"] if item["name"] == "hermes")
        self.assertIn("refused", hermes["status"])
        self.assertIn("tabs", hermes["status"])
        self.assertEqual(self.text(), "hooks:\n\tpre_llm_call:\n\t\t- command: 'other'\n")

    def test_the_uninstall_restores_the_recorded_bytes(self):
        apply(self.home, self.state)
        uninstall(self.state)
        self.assertEqual(self.text(), FOREIGN)

    def test_the_uninstall_after_a_drift_removes_only_ours(self):
        apply(self.home, self.state)
        path = self.home / CONFIG
        path.write_text(self.text().replace("timeout: 180", "timeout: 240"), encoding="utf-8")
        report = uninstall(self.state)
        self.assertNotIn(OURS, self.text())
        self.assertIn("timeout: 240", self.text())
        self.assertIn("other-tool pre", self.text())
        self.assertNotIn("post_llm_call:", self.text())
        self.assertTrue(any(item["status"] == "mismatch" for item in report["files"]))

    def test_the_apply_writes_the_expected_lines(self):
        apply(self.home, self.state)
        self.assertEqual(self.text(), APPLIED)

    def test_the_apply_refuses_an_event_that_is_a_block_mapping(self):
        self.write("hooks:\n  pre_llm_call:\n    something: x\n")
        report = apply(self.home, self.state)
        hermes = next(item for item in report["agents"] if item["name"] == "hermes")
        self.assertIn("refused", hermes["status"])
        self.assertEqual(self.text(), "hooks:\n  pre_llm_call:\n    something: x\n")

    def test_the_apply_refuses_a_hooks_block_sequence(self):
        self.write("model: x\nhooks:\n  - command: 'other'\n")
        report = apply(self.home, self.state)
        hermes = next(item for item in report["agents"] if item["name"] == "hermes")
        self.assertIn("refused", hermes["status"])
        self.assertEqual(self.text(), "model: x\nhooks:\n  - command: 'other'\n")

    def test_the_apply_refuses_a_hooks_plain_scalar(self):
        self.write("hooks:\n  just some text\n")
        report = apply(self.home, self.state)
        hermes = next(item for item in report["agents"] if item["name"] == "hermes")
        self.assertIn("refused", hermes["status"])
        self.assertEqual(self.text(), "hooks:\n  just some text\n")

    def test_the_apply_refuses_an_event_key_at_another_indent(self):
        self.write("hooks:\n    pre_llm_call:\n        - command: 'other'\n")
        report = apply(self.home, self.state)
        hermes = next(item for item in report["agents"] if item["name"] == "hermes")
        self.assertIn("refused", hermes["status"])
        self.assertEqual(self.text(), "hooks:\n    pre_llm_call:\n        - command: 'other'\n")

    def test_the_apply_refuses_a_duplicate_event(self):
        self.write("hooks:\n  pre_llm_call:\n  pre_llm_call:\n")
        report = apply(self.home, self.state)
        hermes = next(item for item in report["agents"] if item["name"] == "hermes")
        self.assertIn("refused", hermes["status"])
        self.assertIn("more than once", hermes["status"])
        self.assertEqual(self.text(), "hooks:\n  pre_llm_call:\n  pre_llm_call:\n")

    def test_the_apply_fills_an_event_with_an_empty_list(self):
        self.write("hooks:\n  pre_llm_call:\n  output_spill:\n    max_chars: 9\n")
        apply(self.home, self.state)
        text = self.text()
        self.assertLess(text.index(OURS), text.index("output_spill:"))
        self.assertIn("post_llm_call:", text)
        uninstall(self.state)
        self.assertEqual(
            self.text(), "hooks:\n  pre_llm_call:\n  output_spill:\n    max_chars: 9\n"
        )

    def test_the_apply_keeps_a_file_without_a_trailing_newline(self):
        original = (
            "model:\n  default: x\nhooks:\n  pre_llm_call:\n"
            "    - command: 'a'\n      timeout: 1\nterminal:\n  timeout: 2"
        )
        self.write(original)
        apply(self.home, self.state)
        self.assertIn("post_llm_call:", self.text())
        uninstall(self.state)
        self.assertEqual(self.text(), original)

    def test_the_apply_keeps_a_block_followed_by_a_top_level_key(self):
        original = (
            "hooks:\n  pre_llm_call:\n    - command: 'a'\n"
            "      timeout: 1\nterminal:\n  timeout: 2\n"
        )
        self.write(original)
        apply(self.home, self.state)
        text = self.text()
        self.assertLess(text.index("post_llm_call:"), text.index("terminal:"))
        uninstall(self.state)
        self.assertEqual(self.text(), original)

    def test_the_apply_leaves_a_flow_valued_neighbour_alone(self):
        original = (
            "hooks:\n  pre_llm_call:\n"
            "    - command: 'other'\n      timeout: 3\n"
            "  output_spill: {max_chars: 65536}\n"
        )
        self.write(original)
        apply(self.home, self.state)
        text = self.text()
        self.assertIn("output_spill: {max_chars: 65536}", text)
        self.assertEqual(text.count(OURS), 2)
        uninstall(self.state)
        self.assertEqual(self.text(), original)

    def test_the_uninstall_after_a_drift_keeps_a_comment_beside_our_entry(self):
        apply(self.home, self.state)
        drifted = APPLIED.replace(
            "      timeout: 15\n  output_spill:",
            "      timeout: 15\n    # person note\n  output_spill:",
        ).replace("timeout: 180", "timeout: 360")
        self.write(drifted)
        uninstall(self.state)
        text = self.text()
        self.assertIn("# person note", text)
        self.assertNotIn(OURS, text)
        self.assertNotIn("post_llm_call:", text)
        self.assertIn("timeout: 360", text)

    def test_the_uninstall_after_a_drift_leaves_no_hooks_key_it_created(self):
        original = "model:\n  default: invented\n"
        self.write(original)
        apply(self.home, self.state)
        self.write(self.text() + "# drift\n")
        uninstall(self.state)
        self.assertEqual(self.text(), original + "# drift\n")

    def test_the_check_reports_hermes_like_the_other_agents(self):
        report = check(self.home, self.state)
        hermes = self.hermes(report)
        self.assertEqual(set(hermes["entries"].values()), {"missing"})
        self.assertTrue(hermes.get("supported", True))
        apply(self.home, self.state)
        report = check(self.home, self.state)
        self.assertEqual(set(self.hermes(report)["entries"].values()), {"present"})
