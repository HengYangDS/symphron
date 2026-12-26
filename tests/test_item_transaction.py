"""An import that fails after its first append puts the body back in step with the ledger, as an
item command already does."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from symphron.record import (
    ItemFault,
    Ledgers,
    add,
    adopt,
    append,
    latest_texts,
    load,
    render,
)

NOW = "2031-01-02T03:00:00Z"
BODY = "### T-1 · task · active\n\n- Words: 「Go on.」\n- Reading: ship it.\n"


class AdoptRecovery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ledgers = Ledgers(Path(folder.name) / "records" / "invented")
        self.ledgers.folder.mkdir(parents=True)
        self.body = Path(folder.name) / "record.md"
        self.body.write_text(BODY, encoding="utf-8")

    def test_an_import_that_fails_after_the_first_append_puts_the_body_in_step(self):
        real = append

        def flaky(path, *args, **kwargs):
            if Path(path).name == "readings.jsonl":
                raise ItemFault("the readings ledger cannot be written")
            return real(path, *args, **kwargs)

        with (
            mock.patch("symphron.record.item_write.transaction.append", side_effect=flaky),
            self.assertRaises(ItemFault) as raised,
        ):
            adopt(self.ledgers, self.body, NOW)
        self.assertIn("cannot be written", str(raised.exception))
        self.assertIn("T-1", load(self.ledgers))
        expected = render(load(self.ledgers), latest_texts(self.ledgers))
        self.assertEqual(self.body.read_text(encoding="utf-8"), expected)
        declared = json.loads((self.ledgers / "declared.json").read_text(encoding="utf-8"))
        current = "sha256:" + hashlib.sha256(self.body.read_bytes()).hexdigest()
        self.assertEqual(declared["body"], current)

    def test_an_import_that_fails_at_its_first_append_leaves_the_body_as_it_was(self):
        def full(path, *args, **kwargs):
            if Path(path).name == "items.jsonl":
                raise OSError("disk full")
            raise AssertionError("no ledger after the first is written")

        with (
            mock.patch("symphron.record.item_write.transaction.append", side_effect=full),
            self.assertRaises(OSError),
        ):
            adopt(self.ledgers, self.body, NOW)
        self.assertEqual(self.body.read_text(encoding="utf-8"), BODY)
        self.assertFalse((self.ledgers / "items.jsonl").exists())
        self.assertFalse((self.ledgers / "declared.json").exists())


class WriteRecovery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ledgers = Ledgers(Path(folder.name) / "records" / "invented")
        self.ledgers.folder.mkdir(parents=True)
        self.body = Path(folder.name) / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        adopt(self.ledgers, self.body, NOW)

    def test_a_body_replacement_failure_after_the_append_keeps_the_ledger_version(self):
        real_replace = __import__("os").replace

        def replace_only_body_fails(source, target):
            if Path(target).resolve() == self.body.resolve():
                raise OSError("disk full")
            return real_replace(source, target)

        with (
            mock.patch(
                "symphron.record.item_write.transaction.os.replace",
                side_effect=replace_only_body_fails,
            ),
            self.assertRaises(ItemFault) as raised,
        ):
            add(
                self.ledgers,
                self.body,
                id="T-2",
                level="task",
                fields=["Carrier=notes.md", "Plan=none yet", "Words=「next」"],
                by={"person": True},
                now=NOW,
            )
        self.assertIn("T-2", load(self.ledgers))
        self.assertIn("run `symphron record render", str(raised.exception))
        self.assertEqual(raised.exception.impact, "the ledger holds the new version")

    def test_a_readings_append_failure_rolls_the_body_forward(self):
        real = append

        def flaky(path, *args, **kwargs):
            if Path(path).name == "readings.jsonl":
                raise ItemFault("the readings ledger cannot be written")
            return real(path, *args, **kwargs)

        with (
            mock.patch("symphron.record.item_write.transaction.append", side_effect=flaky),
            self.assertRaises(ItemFault) as raised,
        ):
            add(
                self.ledgers,
                self.body,
                id="T-2",
                level="task",
                fields=["Carrier=notes.md", "Plan=none yet", "Words=「next」"],
                reading="next",
                by={"person": True},
                now=NOW,
            )
        self.assertIn("T-2", load(self.ledgers))
        expected = render(load(self.ledgers), latest_texts(self.ledgers))
        self.assertEqual(self.body.read_text(encoding="utf-8"), expected)
        self.assertEqual(
            raised.exception.impact, "the item was changed; its reading was not recorded"
        )


if __name__ == "__main__":
    unittest.main()
