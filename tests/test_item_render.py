"""The body a write produces equals the text the ledger read back generates, for import and
change; on invented records and ledgers only."""

import unittest

from test_item_commands import NOW, Base

from symphron.record import (
    Reading,
    adopt,
    append,
    change,
    latest_texts,
    ledger_path,
    load,
    reading_entry,
    reading_key,
    render,
)

BODY = (
    "# Invented record\n\n### G-1 · goal · active\n\n"
    "- Words: 「keep my words」\n- Plan: none (no plan file)\n- Context: said at noon\n"
    "- Carrier: the guide\n"
)


class Render(Base):
    def setUp(self):
        super().setUp()
        ledger_path(self.ledgers).unlink()  # adopt only takes a record without an items ledger

    def test_adopt_writes_the_text_the_ledger_generates(self):
        self.body.write_text(BODY, encoding="utf-8")
        adopt(self.ledgers, self.body, NOW)
        self.assertEqual(
            self.body.read_text(encoding="utf-8"),
            render(load(self.ledgers), latest_texts(self.ledgers)),
        )

    def test_change_writes_the_text_the_ledger_generates(self):
        self.body.write_text(BODY, encoding="utf-8")
        adopt(self.ledgers, self.body, NOW)
        made = change(
            self.ledgers, self.body, id="G-1", fields=["History=active"], by=self.by, now=NOW
        )
        self.assertEqual(made["version"], 2)
        self.assertEqual(
            self.body.read_text(encoding="utf-8"),
            render(load(self.ledgers), latest_texts(self.ledgers)),
        )

    def test_adopt_keeps_a_reading_already_in_the_readings_ledger(self):
        append(
            self.ledgers / "readings.jsonl",
            [reading_entry(Reading("G-1", 1, "stored reading", NOW))],
            key=reading_key,
        )
        self.body.write_text(
            "# Invented record\n\n### G-1 · goal · active\n\n"
            "- Words: 「keep my words」\n- Plan: none (no plan file)\n",
            encoding="utf-8",
        )
        adopt(self.ledgers, self.body, NOW)
        text = self.body.read_text(encoding="utf-8")
        self.assertIn("- Reading: stored reading", text)
        self.assertEqual(text, render(load(self.ledgers), latest_texts(self.ledgers)))


if __name__ == "__main__":
    unittest.main()
