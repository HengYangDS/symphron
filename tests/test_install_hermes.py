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
  on_session_end:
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
        self.assertEqual(text.count(OURS), 3)
        self.assertIn("post_llm_call:", text)

    def test_a_second_symphron_entry_is_reported_stale_and_replaced(self):
        twice = APPLIED.replace(
            "    - command: 'symphron hook hermes'\n      timeout: 15\n  output_spill:",
            "    - command: 'symphron hook hermes'\n      timeout: 5\n"
            "    - command: 'symphron hook hermes'\n      timeout: 15\n  output_spill:",
        )
        self.assertNotEqual(twice, APPLIED)
        self.write(twice)
        self.assertEqual(self.hermes(plan(self.home))["entries"]["pre_llm_call"], "stale")
        apply(self.home, self.state)
        self.assertEqual(self.text(), APPLIED)

    def test_the_apply_leaves_every_other_line_as_it_was(self):
        before = self.text().splitlines()
        apply(self.home, self.state)
        after = self.text().splitlines()
        after = [line for line in after if OURS not in line]
        after = [line for line in after if line.strip() != "timeout: 15"]
        after = [x for x in after if x.strip() not in ("post_llm_call:", "on_session_end:")]
        self.assertEqual(after, before)

    def test_the_apply_writes_each_event_once(self):
        apply(self.home, self.state)
        apply(self.home, self.state)
        self.assertEqual(self.text().count(OURS), 3)

    def test_the_apply_creates_a_hooks_block_that_is_absent(self):
        self.write("model:\n  default: invented\n")
        apply(self.home, self.state)
        text = self.text()
        self.assertIn("hooks:", text)
        self.assertEqual(text.count(OURS), 3)
        self.assertTrue(text.startswith("model:\n  default: invented\n"))

    def test_the_plan_names_the_entries_and_writes_nothing(self):
        before = self.digest()
        report = plan(self.home)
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
        self.assertEqual(self.text(), FOREIGN.replace("timeout: 180", "timeout: 240"))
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
        self.assertEqual(text.count(OURS), 3)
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
        self.assertEqual(
            self.text(),
            FOREIGN.replace(
                "      timeout: 3\n  output_spill:",
                "      timeout: 3\n    # person note\n  output_spill:",
            ).replace("timeout: 180", "timeout: 360"),
        )

    def test_the_uninstall_after_a_drift_removes_a_comment_indented_under_our_entry(self):
        apply(self.home, self.state)
        drifted = APPLIED.replace(
            "      timeout: 15\n  output_spill:",
            "      timeout: 15\n      # note about ours\n  output_spill:",
        ).replace("timeout: 180", "timeout: 360")
        self.write(drifted)
        uninstall(self.state)
        self.assertEqual(self.text(), FOREIGN.replace("timeout: 180", "timeout: 360"))

    def test_a_new_event_lands_after_a_comment_trailing_the_last_item(self):
        original = (
            "hooks:\n  pre_llm_call:\n"
            "    - command: 'symphron hook hermes'\n      timeout: 15\n"
            "      # note about pre\n"
        )
        self.write(original)
        apply(self.home, self.state)
        text = self.text()
        self.assertLess(text.index("# note about pre"), text.index("post_llm_call:"))
        uninstall(self.state)
        self.assertEqual(self.text(), original)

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

    def test_a_comment_at_column_zero_does_not_end_the_hooks_block(self):
        original = (
            "hooks:\n# person note\n  pre_llm_call:\n"
            "    - command: 'symphron hook hermes'\n      timeout: 15\n"
        )
        self.write(original)
        self.assertEqual(self.hermes(plan(self.home))["entries"]["pre_llm_call"], "present")
        apply(self.home, self.state)
        text = self.text()
        self.assertEqual(text.count(OURS), 3)
        self.assertIn("post_llm_call:", text)
        self.assertTrue(text.startswith(original))
        uninstall(self.state)
        self.assertEqual(self.text(), original)

    def test_a_quoted_event_key_is_recognized(self):
        original = (
            'hooks:\n  "pre_llm_call":\n'
            "    - command: 'symphron hook hermes'\n      timeout: 15\n"
        )
        self.write(original)
        self.assertEqual(self.hermes(plan(self.home))["entries"]["pre_llm_call"], "present")
        apply(self.home, self.state)
        self.assertEqual(self.text().count(OURS), 3)
        self.assertIn('"pre_llm_call":', self.text())
        uninstall(self.state)
        self.assertEqual(self.text(), original)

    def test_the_check_names_another_tool_under_a_quoted_event_key(self):
        self.write("hooks:\n  \"pre_llm_call\":\n    - command: 'other-tool think'\n")
        hermes = self.hermes(check(self.home, self.state))
        self.assertEqual(hermes["other_entries"]["pre_llm_call"], "other-tool")

    def test_an_entry_whose_command_is_not_first_is_present(self):
        self.write(
            "hooks:\n  pre_llm_call:\n    - timeout: 15\n      command: 'symphron hook hermes'\n"
        )
        self.assertEqual(self.hermes(plan(self.home))["entries"]["pre_llm_call"], "present")
        apply(self.home, self.state)
        self.assertEqual(self.text().count(OURS), 3)

    def test_a_hand_edited_entry_whose_command_is_not_first_is_removed_whole(self):
        self.write("hooks:\n  pre_llm_call:\n    - command: 'other-tool pre'\n      timeout: 3\n")
        apply(self.home, self.state)
        written = "    - command: 'symphron hook hermes'\n      timeout: 15\n"
        edited = "    - timeout: 15\n      command: 'symphron hook hermes'\n      extra: kept-out\n"
        text = self.text()
        self.assertIn(written, text)
        self.write(text.replace(written, edited, 1) + "terminal:\n  timeout: 9\n")
        report = uninstall(self.state)
        self.assertEqual(
            self.text(),
            "hooks:\n  pre_llm_call:\n    - command: 'other-tool pre'\n      timeout: 3\n"
            "terminal:\n  timeout: 9\n",
        )
        self.assertTrue(any(item["status"] == "mismatch" for item in report["files"]))

    def test_the_apply_refuses_a_list_at_another_indent(self):
        original = "hooks:\n  pre_llm_call:\n   - command: 'other'\n"
        self.write(original)
        hermes = self.hermes(apply(self.home, self.state))
        self.assertIn("refused", hermes["status"])
        self.assertEqual(self.text(), original)

    def test_the_apply_refuses_a_text_line_at_item_indent_with_trailing_space(self):
        original = "hooks:\n  pre_llm_call:\n    - command: 'other'\n    text: x   \n"
        self.write(original)
        hermes = self.hermes(apply(self.home, self.state))
        self.assertIn("refused", hermes["status"])
        self.assertEqual(self.text(), original)

    def test_an_entry_with_another_timeout_is_stale_and_refreshed(self):
        original = (
            "hooks:\n  pre_llm_call:\n"
            "    - command: 'other-tool pre'\n      timeout: 3\n"
            "    - command: 'symphron hook hermes'\n      timeout: 1\n"
        )
        self.write(original)
        hermes = self.hermes(plan(self.home))
        missing = {"post_llm_call": "missing", "on_session_end": "missing"}
        self.assertEqual(hermes["entries"], {"pre_llm_call": "stale"} | missing)
        apply(self.home, self.state)
        self.assertEqual(
            self.text(),
            "hooks:\n  pre_llm_call:\n"
            "    - command: 'other-tool pre'\n      timeout: 3\n"
            "    - command: 'symphron hook hermes'\n      timeout: 15\n"
            "  post_llm_call:\n"
            "    - command: 'symphron hook hermes'\n      timeout: 15\n"
            "  on_session_end:\n"
            "    - command: 'symphron hook hermes'\n      timeout: 15\n",
        )
        uninstall(self.state)
        self.assertEqual(self.text(), original)

    def test_an_entry_without_a_timeout_is_stale(self):
        self.write("hooks:\n  pre_llm_call:\n    - command: 'symphron hook hermes'\n")
        hermes = self.hermes(plan(self.home))
        self.assertEqual(hermes["entries"]["pre_llm_call"], "stale")
