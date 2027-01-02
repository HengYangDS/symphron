"""Eleventh audit: install fixes — a `hooks:` value whose line holds a colon, a tab-indented
`hooks:` key, shell keywords naming no program, and a store without the criteria columns."""

import tempfile
import unittest
from pathlib import Path

from hermes_store import session, store
from test_install_hermes import HermesHooks

from symphron.extraction import hermes_chats
from symphron.install import apply, check, entry_name


class HermesColonValue(HermesHooks):
    def test_a_hooks_value_that_is_a_flow_mapping_or_scalar_with_a_colon_is_refused(self):
        for body in (
            "hooks:\n  {pre_llm_call: []}\n",
            "hooks:\n  http://example\n",
            'hooks:\n  "a: b"\n',
            'hooks:\n  "a: b\n',
            "hooks:\n  other:[]\n",
            "hooks:\n  pre_llm_call:\n    - command: other\n  {post_llm_call: []}\n",
        ):
            with self.subTest(body=body):
                self.write(body)
                report = apply(self.home, self.state)
                hermes = next(item for item in report.agents if item.name == "hermes")
                self.assertIn("refused", hermes.status)
                self.assertEqual(self.text(), body)

    def test_a_tab_indented_hooks_key_is_refused(self):
        for text in (
            "\thooks:\n\t  pre_llm_call:\n\t    - command: other\n",
            "model: x\n\thooks:\n\t  pre_llm_call:\n\t    - command: other\n",
        ):
            with self.subTest(text=text):
                self.write(text)
                report = apply(self.home, self.state)
                hermes = next(item for item in report.agents if item.name == "hermes")
                self.assertIn("refused", hermes.status)
                self.assertIn("tabs", hermes.status)
                self.assertEqual(self.text(), text)


class ShellKeywords(unittest.TestCase):
    def test_case_for_in_and_esac_name_no_program(self):
        for command in (
            "case hunter2 in pre*) run ;; esac",
            "for hunter2 in a b; do tool; done",
            "in hunter2",
            "esac hunter2",
        ):
            with self.subTest(command=command):
                self.assertEqual(entry_name.program(command), "a command")


class StoreWithoutColumns(unittest.TestCase):
    def test_a_store_without_the_criteria_columns_has_no_chats(self):
        with tempfile.TemporaryDirectory() as folder:
            path = store(
                folder,
                [session("weixin", "sess-1", chat_type="dm", chat_id="peer-1", user_id="peer-1")],
                [{"content": "Keep it.", "session_id": "sess-1"}],
                drop_column="_compressed_summary",
            )
            self.assertEqual(hermes_chats(path), [])

    def test_the_check_reports_no_chats_fault_for_such_a_store(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            home, state = root / "home", root / "state"
            home.mkdir()
            (home / ".hermes").mkdir()
            store(
                home / ".hermes",
                [session("weixin", "sess-1", chat_type="dm", chat_id="peer-1", user_id="peer-1")],
                [{"content": "Keep it.", "session_id": "sess-1"}],
                drop_column="_compressed_summary",
            )
            report = check(home, state)
            self.assertIsNone(report.chats_fault)
            self.assertEqual(report.chats, ())
