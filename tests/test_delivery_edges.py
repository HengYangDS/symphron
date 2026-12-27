"""Edge cases in the projection and delivery layer that the third audit found."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_hook_later_prompt import LaterPromptCase

from symphron.delivery import session_state
from symphron.record import parse_body


class PromptWithAByteAPathCannotHold(LaterPromptCase):
    def test_a_prompt_naming_a_path_with_a_null_byte_still_brings_the_projection(self):
        text = self.ask(prompt="look at src/\x00x.py")
        self.assertIn("- T-1 ", text)


class IndentedGrammarField(unittest.TestCase):
    def test_an_indented_reading_opens_its_own_field(self):
        text = (
            "### D-1 · decision · active\n\n- Words: 「alpha」.\n  - Reading: A second reading.\n"
        )
        (item,) = parse_body(text)
        self.assertEqual(item.fields.get("Words"), "「alpha」.")
        self.assertEqual(item.fields.get("Reading"), "A second reading.")


class HeldWithABadPrompt(unittest.TestCase):
    def test_a_held_file_whose_prompt_is_not_text_starts_anew(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            path = session_state.held_path(home, "claude-code", "sess-1")
            path.parent.mkdir(parents=True)
            path.write_text(
                json.dumps(
                    {
                        "record": "invented",
                        "session": "sess-1",
                        "items": {},
                        "waiting": [],
                        "prompt": {},
                    }
                ),
                encoding="utf-8",
            )
            self.assertIsNone(session_state.held(home, "claude-code", "sess-1", "invented"))


class UnreadableRunningStatus(unittest.TestCase):
    def test_a_running_status_without_a_time_cannot_be_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "status.json"
            path.write_text(json.dumps({"state": "running"}), encoding="utf-8")
            record = {"ledgers": SimpleNamespace(status=lambda session: path)}
            said, _ = session_state.trouble(record, "sess-1", None, "2031-01-02T03:05:00Z")
        self.assertIn("cannot be read", said)


if __name__ == "__main__":
    unittest.main()
