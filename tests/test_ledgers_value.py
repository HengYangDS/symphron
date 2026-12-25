"""The Ledgers value: one record's ledger folder, its typed members and its two reads."""

import tempfile
import unittest
from pathlib import Path

from test_state import said

from symphron.record import Ledgers, append, parse_body, word_key


class LedgerValue(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.ledgers = Ledgers(self.root / "ledgers")

    def test_every_member_names_a_file_in_the_folder(self):
        folder = self.root / "ledgers"
        self.assertEqual(self.ledgers.words, folder / "words.jsonl")
        self.assertEqual(self.ledgers.questions, folder / "questions.jsonl")
        self.assertEqual(self.ledgers.readings, folder / "readings.jsonl")
        self.assertEqual(self.ledgers.items, folder / "items.jsonl")
        self.assertEqual(self.ledgers.original, folder / "body.before-items.md")
        self.assertEqual(self.ledgers.destinations, folder / "destinations.jsonl")
        self.assertEqual(self.ledgers.destination_mark, folder / "destinations.json")
        self.assertEqual(self.ledgers.declared, folder / "declared.json")
        self.assertEqual(self.ledgers.deliveries, folder / "deliveries.jsonl")
        self.assertEqual(self.ledgers.status("s-1"), folder / "status" / "s-1.json")

    def test_a_value_already_built_is_the_same_folder(self):
        self.assertEqual(Ledgers(self.ledgers), self.ledgers)

    def test_the_cursor_and_place_paths_are_named_from_the_file(self):
        file = self.root / "session.jsonl"
        cursors = self.root / "ledgers" / "cursors"
        self.assertEqual(self.ledgers.cursor(file).parent, cursors)
        self.assertEqual(self.ledgers.place("codex", file).parent, cursors / "codex")
        self.assertEqual(self.ledgers.place("hermes", file, "s-1").name, "s-1.json")
        self.assertNotEqual(
            self.ledgers.cursor(file), self.ledgers.cursor(file.with_suffix(".log"))
        )

    def test_agreement_and_quotes_read_the_ledgers(self):
        append(self.ledgers.words, [said("Keep the old name.", 0, "rec-w1")], key=word_key)
        items = parse_body("### D-1 · decision · active\n\n- Words: 「Keep the old name.」\n")

        found = self.ledgers.verify_quotes(items)

        self.assertEqual(found, {("D-1", "Keep the old name."): ("rec-w1", None)})
        self.assertEqual(self.ledgers.agreement(), {})


if __name__ == "__main__":
    unittest.main()
