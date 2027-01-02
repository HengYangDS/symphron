"""The Codex and Hermes history sets live in an append-only companion file beside the place."""

import json
import tempfile
import time
import unittest
from pathlib import Path

from codex_records import meta, said, turn
from hermes_store import SESSION, session, store

import symphron.delivery.sources as delivery_sources
from symphron.extraction import companion, read_codex, read_hermes
from symphron.record import Ledgers


def entries(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def codex(path, place=None, history=None):
    found = read_codex(path, place, history_path=history)
    companion.append_history(history, found.history_added)
    return found


def hermes(path, place=None, history=None):
    found = read_hermes(path, SESSION, place, history_path=history)
    companion.append_history(history, found.history_added)
    return found


class CodexHistoryCompanion(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.path, self.history = root / "rollout.jsonl", root / "place.history"
        self.path.write_text("", encoding="utf-8")

    def tearDown(self):
        self.folder.cleanup()

    def write(self, records, mode="w"):
        with open(self.path, mode, encoding="utf-8") as log:
            for group in records:
                for record in group if isinstance(group, list) else [group]:
                    log.write(json.dumps(record) + "\n")

    def test_the_history_sets_live_in_a_companion_file(self):
        self.write([meta(), turn("composer"), said("One.", "i-1")])
        first = codex(self.path, history=self.history)
        for key in ("message_ids", "item_ids", "triggers"):
            self.assertNotIn(key, first.place)
        self.assertIs(first.place["history"], True)
        self.assertEqual(
            entries(self.history),
            [
                ["message_ids", "m-i-1"],
                ["item_ids", "i-1"],
                ["triggers", "t-1", "composer"],
            ],
        )
        again = codex(self.path, first.place, self.history)
        self.assertEqual(len(entries(self.history)), 3)
        self.write([turn("composer", "t-2"), said("Two.", "i-2", "t-2")], mode="a")
        third = codex(self.path, again.place, self.history)
        self.assertEqual([m.text for m in third.messages], ["Two."])
        self.assertEqual(
            entries(self.history)[3:],
            [["message_ids", "m-i-2"], ["item_ids", "i-2"], ["triggers", "t-2", "composer"]],
        )

    def test_a_legacy_place_seeds_the_companion_file_once(self):
        self.write([meta(), turn("composer"), said("One.", "i-1")])
        old = read_codex(self.path)
        self.assertIn("message_ids", old.place)
        migrated = codex(self.path, old.place, self.history)
        self.assertNotIn("message_ids", migrated.place)
        self.assertIs(migrated.place["history"], True)
        seeded = entries(self.history)
        self.assertEqual(
            seeded,
            [["message_ids", "m-i-1"], ["item_ids", "i-1"], ["triggers", "t-1", "composer"]],
        )
        codex(self.path, migrated.place, self.history)
        self.assertEqual(entries(self.history), seeded)

    def test_a_cut_companion_line_is_ignored(self):
        self.history.write_text(
            '["message_ids", "m-i-1"]\n["message_ids", "m-\nnot json\n', encoding="utf-8"
        )
        self.assertEqual(companion.read_history(self.history), [["message_ids", "m-i-1"]])

    def test_the_source_keeps_the_sets_out_of_the_place(self):
        self.write([meta(), turn("composer"), said("One.", "i-1")])
        ledgers = Ledgers(Path(self.folder.name) / "records" / "invented")
        record = {"ledgers": ledgers}
        source = delivery_sources.CodexSource(self.path)
        source.update(record, "session", time.monotonic() + 30)
        where = ledgers.place("codex", self.path)
        place = json.loads(where.read_text(encoding="utf-8"))
        self.assertIs(place["history"], True)
        self.assertNotIn("message_ids", place)
        companion = where.with_suffix(".history")
        self.assertIn(["message_ids", "m-i-1"], entries(companion))
        lines = entries(companion)
        source.update(record, "session", time.monotonic() + 30)
        self.assertEqual(entries(companion), lines)


class HermesHistoryCompanion(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.history = Path(self.folder.name) / "place.history"
        self.path = store(
            self.folder.name,
            [session()],
            [{"content": "Rename the module.", "message_uid": "uid-a"}],
        )

    def tearDown(self):
        self.folder.cleanup()

    def test_said_lives_in_a_companion_file(self):
        first = hermes(self.path, history=self.history)
        self.assertNotIn("said", first.place)
        self.assertIs(first.place["history"], True)
        self.assertEqual(entries(self.history), [["said", "uid-a"]])
        second = hermes(self.path, first.place, self.history)
        self.assertEqual(entries(self.history), [["said", "uid-a"]])
        self.assertEqual(second.messages, [])

    def test_a_legacy_place_seeds_the_companion_file_once(self):
        old = read_hermes(self.path, SESSION)
        self.assertIn("uid-a", old.place["said"])
        migrated = hermes(self.path, old.place, self.history)
        self.assertNotIn("said", migrated.place)
        self.assertIs(migrated.place["history"], True)
        self.assertEqual(entries(self.history), [["said", "uid-a"]])
        hermes(self.path, migrated.place, self.history)
        self.assertEqual(entries(self.history), [["said", "uid-a"]])

    def test_an_old_place_without_said_rebuilds_the_companion_file(self):
        old = {"through": 1}
        rebuilt = hermes(self.path, old, self.history)
        self.assertEqual(entries(self.history), [["said", "uid-a"]])
        self.assertNotIn("said", rebuilt.place)
        self.assertEqual(rebuilt.messages, [])

    def test_the_source_keeps_said_out_of_the_place(self):
        ledgers = Ledgers(Path(self.folder.name) / "records" / "invented")
        record = {"ledgers": ledgers}
        source = delivery_sources.HermesSource(self.path)
        source.update(record, SESSION, time.monotonic() + 30)
        where = ledgers.place("hermes", self.path, SESSION)
        place = json.loads(where.read_text(encoding="utf-8"))
        self.assertIs(place["history"], True)
        self.assertNotIn("said", place)
        self.assertEqual(entries(where.with_suffix(".history")), [["said", "uid-a"]])
