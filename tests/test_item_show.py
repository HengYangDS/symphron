"""`symphron item show`: one item whole, so that nobody reads a long body for it."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from test_state import at, said, shown

from symphron.cli import main
from symphron.record import Ledgers, adopt, append, paths

ITEM = """### T-1 · task · active

- Words: 「Go on.」
- Reading: The test of the last page is written next. Then the export.
- Carrier: notes.md
- Plan: none (no plan file)"""
STANDS = "The reading: not restated.\nNot found among the stored messages: 「Go on.」"
BODY = f"### D-1 · decision · active\n\n- Words: 「No.」\n\n{ITEM}\n"


class ItemShow(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home, body = Path(folder.name) / "home", Path(folder.name) / "record.md"
        home.mkdir()
        body.write_text(BODY, encoding="utf-8")
        self.ledgers = Ledgers(home / "records" / "invented")
        adopt(self.ledgers, body, "2031-01-02T03:00:00Z")
        (home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{body}"\nscope = ["{folder.name}"]\n'
            'until = "2099-12-31"\n',
            encoding="utf-8",
        )
        patched = mock.patch.dict("os.environ", {"SYMPHRON_HOME": str(home)})
        patched.start()
        self.addCleanup(patched.stop)

    def run_cli(self, *more):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["item", "show", "--record", "invented", *more])
        return code, out.getvalue()

    def test_one_item_is_printed_as_the_body_writes_it(self):
        shown = f"{ITEM}\n\n{STANDS}"
        self.assertEqual(self.run_cli("--id", "T-1"), (0, f"symphron item show: ok\n{shown}\n"))
        code, out = self.run_cli("--id", "T-1", "--json")
        self.assertEqual((code, json.loads(out)["item"]), (0, shown))

    def test_words_that_were_found_and_an_item_without_a_reading(self):
        append(self.ledgers / "words.jsonl", [said("No.", 0, "r-1")])
        shown = self.run_cli("--id", "D-1")[1]
        self.assertTrue(
            shown.endswith(f"- Words: 「No.」\n\nSaid {paths.local_minute(at(0))}: 「No.」\n")
        )

    def test_words_that_stand_in_several_messages_name_the_first_and_the_last(self):
        rows = [
            said("No.", 20, "r-4", source="pending"),
            said("No.", 9, "r-2"),
            said("No. Not now.", 0, "r-1"),
            said("No.", 4, "r-3"),
        ]
        append(self.ledgers / "words.jsonl", rows)
        between = f"{paths.local_minute(at(0))} and {paths.local_minute(at(9))}"
        said_in = f"Said in 3 messages between {between}: 「No.」"
        self.assertIn(said_in, self.run_cli("--id", "D-1")[1])

    def test_an_item_is_printed_though_its_standing_cannot_be_told(self):
        (self.ledgers / "questions.jsonl").unlink(missing_ok=True)
        append(self.ledgers / "questions.jsonl", [{"kind": "odd"}])
        code, out = self.run_cli("--id", "T-1")
        self.assertEqual(code, 0)
        self.assertIn(ITEM, out)
        self.assertIn("How it stands cannot be told: ", out)

    def test_an_item_is_printed_though_the_readings_ledger_cannot_be_read(self):
        (self.ledgers / "readings.jsonl").write_text("not a ledger line\n", encoding="utf-8")
        code, out = self.run_cli("--id", "T-1")
        self.assertEqual(code, 0, out)
        self.assertIn("- Words: 「Go on.」", out)
        self.assertIn("How it stands cannot be told: ", out)

    def test_a_reading_that_no_longer_stands_says_so(self):
        reading = "The test of the last page is written next. Then the export."
        ask = [shown(f"I read this as: {reading}", 1, "a-1", kind="restatement")]
        append(self.ledgers / "questions.jsonl", ask)
        self.assertIn("The reading: awaiting answer.", self.run_cli("--id", "T-1")[1])

    def test_an_item_the_record_does_not_hold_is_refused(self):
        code, out = self.run_cli("--id", "T-9")
        self.assertEqual(code, 1)
        self.assertIn("no item T-9 in the record", out)


if __name__ == "__main__":
    unittest.main()
