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
            mock.patch("symphron.record.item_commands.append", side_effect=flaky),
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


if __name__ == "__main__":
    unittest.main()
