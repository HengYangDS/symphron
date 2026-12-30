"""Record core cases from the seventh audit, 2026-12-29; on invented ledgers only."""

import datetime as dt
import tempfile
import unittest
from pathlib import Path

from symphron.record import Ledgers, StateFault, withdrawals
from symphron.record import chain as chain_module
from symphron.record import config as config_module
from symphron.record import items as record_items


def write_rows(path, rows):
    """Write `rows` as one committed ledger at `path`."""
    prev = chain_module.GENESIS
    data = b""
    for row in rows:
        line = chain_module._line(prev, row)
        data += line
        prev = chain_module._digest(line)
    path.write_bytes(data)
    chain_module._write_head(path, len(rows), prev)


def words_row(message_id):
    return {
        "kind": "words",
        "agent": "claude-code",
        "session": "sess-invented",
        "message_id": message_id,
        "timestamp": "2031-01-02T03:01:00.000Z",
        "source": "own",
        "text": "Keep the old name.",
        "sha256": "0" * 64,
        "evidence": "invented",
        "redacted": 0,
    }


def item_row(**extra):
    return {
        "kind": "item",
        "id": "T-1",
        "version": 1,
        "level": "task",
        "state": "active",
        "fields": {"Words": "do it"},
        "action": "create",
        "at": "2031-01-02T03:01:00.000Z",
        "by": {"person": True},
    } | extra


class SeventhAudit(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.ledgers = Ledgers(Path(self.folder.name) / "record")
        self.ledgers.folder.mkdir(parents=True)

    def test_an_unhashable_message_id_is_refused_not_a_type_error(self):
        write_rows(self.ledgers.words, [words_row(["x"])])
        live = withdrawals.Live(self.ledgers)
        self.assertEqual(len(live.indexed("words")), 1)
        with self.assertRaises(StateFault):
            self.ledgers.agreement()

    def test_an_items_row_without_its_kind_is_refused(self):
        row = item_row()
        del row["kind"]
        write_rows(self.ledgers.items, [row])
        with self.assertRaises(record_items.ItemFault) as raised:
            record_items.load(self.ledgers)
        self.assertIn("has no kind", str(raised.exception))

    def test_a_colon_label_already_in_a_ledger_is_accepted(self):
        row = item_row(fields={"G-1, NOTE 2026-11-26 12:55": "value"})
        self.assertEqual(
            record_items.checked(row, "line 1")["fields"],
            {"G-1, NOTE 2026-11-26 12:55": "value"},
        )

    def test_a_field_label_with_a_line_break_is_refused(self):
        row = item_row(fields={"Words\n### T-9": "value"})
        with self.assertRaises(record_items.ItemFault) as raised:
            record_items.checked(row, "line 1")
        self.assertIn("line break", str(raised.exception))

    def test_a_field_label_with_a_star_is_refused(self):
        for label in ("**Words**", "**Words", "*Words*", "Note*", "a*b"):
            with self.subTest(label=label):
                row = item_row(fields={label: "value"})
                with self.assertRaises(record_items.ItemFault) as raised:
                    record_items.checked(row, "line 1")
                self.assertIn("star", str(raised.exception))

    def test_a_field_label_the_body_reads_as_a_grammar_field_is_refused(self):
        for label in ("Reading: x", "Words of something", "Relations（a）"):
            with self.subTest(label=label):
                row = item_row(fields={label: "value"})
                with self.assertRaises(record_items.ItemFault):
                    record_items.checked(row, "line 1")

    def test_import_accepts_a_body_with_a_colon_label(self):
        body = "### G-1 · goal · active\n\n- Words: 「a」.\n- G-1, NOTE 2026-11-26 12:55: value\n"
        path = Path(self.folder.name) / "body.md"
        path.write_text(body, encoding="utf-8")
        self.ledgers = Ledgers(Path(self.folder.name) / "other")
        self.ledgers.folder.mkdir(parents=True)
        from symphron.record import adopt

        adopt(self.ledgers, path, "2031-01-02T03:01:00.000Z")
        loaded = record_items.load(self.ledgers)
        self.assertEqual(
            loaded["G-1"]["fields"],
            {"Words": "「a」.", "G-1, NOTE 2026-11-26 12": "55: value"},
        )

    def test_a_field_value_with_a_line_break_is_refused(self):
        row = item_row(fields={"Words": "a\n### T-9 · task · active"})
        with self.assertRaises(record_items.ItemFault) as raised:
            record_items.checked(row, "line 1")
        self.assertIn("line break", str(raised.exception))

    def test_a_reading_row_without_its_time_or_hash_is_refused(self):
        for row in (
            {"kind": "reading", "entry": "T-1", "version": 1, "text": "a"},
            {
                "kind": "reading",
                "entry": "T-1",
                "version": 1,
                "text": "a",
                "sha256": "0" * 64,
                "written_at": "2031-01-02T03:01:00.000Z",
            },
        ):
            with self.subTest(row=row):
                with self.assertRaises(record_items.ItemFault):
                    record_items.latest_readings([row])

    def test_an_inline_record_array_is_refused(self):
        text = 'record = [{name = "invented", body = "/b", scope = ["/s"], until = "2099-01-01"}]\n'
        with self.assertRaises(config_module.ConfigFault) as raised:
            config_module.records(Path(self.folder.name), dt.date(2031, 1, 2), text)
        self.assertIn("inline array", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
