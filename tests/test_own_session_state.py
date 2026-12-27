"""The held state of what a session was told: one value owns its shape, file and every-turn rule."""

import json
import tempfile
import unittest
from pathlib import Path

from symphron.delivery import session_state


class ToldState(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.path = session_state.held_path(self.home, "a", "s")

    def write(self, kept: dict):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(kept) + "\n", encoding="utf-8")

    def test_a_told_value_round_trips_and_keeps_the_file_keys(self):
        told = session_state.Told(
            record="r",
            items={"m-1": ["own", "yes"]},
            unread="one byte is left",
            waiting=["q-1"],
            shown=["m-1"],
            prompt="2031-01-02T03:04:05.000Z",
        )
        session_state.hold(self.home, "a", "s", told)
        found = session_state.held(self.home, "a", "s", "r")

        self.assertEqual(found, told)
        kept = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(
            set(kept),
            {"record", "items", "unread", "waiting", "shown", "prompt", "session"},
        )
        self.assertEqual(kept["session"], "s")

    def test_a_held_file_written_by_the_old_dict_writer_is_read_back(self):
        self.write(
            {
                "record": "r",
                "items": {"m-1": ["own", None]},
                "unread": "",
                "waiting": None,
                "session": "s",
            }
        )
        found = session_state.held(self.home, "a", "s", "r")

        self.assertEqual(
            found,
            session_state.Told(record="r", items={"m-1": ["own", None]}, unread="", waiting=None),
        )

    def test_a_malformed_field_returns_none(self):
        for name, kept in {
            "mark": {"record": "r", "items": {"m-1": ["own"]}, "session": "s"},
            "shown": {"record": "r", "items": {}, "shown": "m-1", "session": "s"},
            "waiting": {"record": "r", "items": {}, "waiting": [1], "session": "s"},
            "prompt": {"record": "r", "items": {}, "prompt": 7, "session": "s"},
            "unread": {"record": "r", "items": {}, "unread": 7, "session": "s"},
        }.items():
            with self.subTest(field=name):
                self.path.unlink(missing_ok=True)
                self.write(kept)
                self.assertIsNone(session_state.held(self.home, "a", "s", "r"))

    def test_every_turn_keeps_only_the_prompt(self):
        told = session_state.Told(
            record="r",
            items={"m-1": ["own", "yes"]},
            unread="left",
            waiting=["q-1"],
            shown=["m-1"],
            prompt="2031-01-02T03:04:05.000Z",
        )
        session_state.hold(self.home, "a", "s", told)

        found = session_state.held(self.home, "a", "s", "r", every_turn=True)

        self.assertEqual(found, session_state.Told(record="r", items=None, prompt=told.prompt))
        self.assertIsNone(session_state.held(self.home, "a", "s", "other", every_turn=True))


if __name__ == "__main__":
    unittest.main()
