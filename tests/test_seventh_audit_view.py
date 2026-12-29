"""Record view and item-write cases from the seventh audit, 2026-12-29; on invented records only."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_state import at, said

from symphron.record import (
    DestinationFault,
    ItemFault,
    LedgerFault,
    Ledgers,
    StateFault,
    adopt,
    append,
    destinations,
    item_write,
    project,
    view,
    word_key,
)
from symphron.record import chain as chain_module
from symphron.record import item_write as write_package
from symphron.record import record as record_module

BODY = """# Invented record

### G-1 · goal · active

- Words: 「keep my words」.
- Applies to: src

### D-1 · decision · active

- Words: 「先不换」.
"""


def write_rows(path, rows):
    prev = chain_module.GENESIS
    data = b""
    for row in rows:
        line = chain_module._line(prev, row)
        data += line
        prev = chain_module._digest(line)
    path.write_bytes(data)
    chain_module._write_head(path, len(rows), prev)


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        (self.root / ".git").mkdir()
        self.ledgers = Ledgers(self.root / "records" / "invented")
        self.ledgers.folder.mkdir(parents=True)
        self.body = self.root / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        adopt(self.ledgers, self.body, at(1))

    def word(self, timestamp=None):
        return said("keep the old name", 2, "rec-w1") | {"timestamp": timestamp or at(2)}


class Destinations(Base):
    def test_a_zone_less_timestamp_is_a_state_fault_not_a_type_error(self):
        write_rows(self.ledgers.words, [self.word("2026-12-19 08:00")])
        with self.assertRaises(StateFault):
            destinations.undestined(self.ledgers)
        with self.assertRaises(StateFault):
            destinations.listing(self.ledgers, at(3))

    def test_a_destination_writer_is_checked_like_an_item_writer(self):
        append(self.ledgers.words, [self.word()], key=word_key)
        for agent, session in ((" ", "s-1"), ("codex", "a b")):
            with self.subTest(agent=agent, session=session):
                with self.assertRaises(DestinationFault):
                    destinations.set_destination(
                        self.ledgers,
                        message="rec-w1",
                        item="G-1",
                        none=None,
                        agent=agent,
                        session=session,
                        now=at(3),
                    )


class Start(Base):
    def test_a_failed_staging_leaves_no_items_ledger(self):
        readonly = self.root / "readonly"
        readonly.mkdir()
        body = readonly / "record.md"
        body.write_text("", encoding="utf-8")
        readonly.chmod(0o555)
        self.addCleanup(lambda: readonly.chmod(0o755))
        ledgers = Ledgers(self.root / "records" / "other")
        with self.assertRaises(ItemFault):
            item_write.start(ledgers, body)
        self.assertFalse(ledgers.items.exists())
        self.assertFalse(ledgers.items.with_name(ledgers.items.name + ".head").exists())


class Discard(Base):
    def test_a_failed_commit_read_keeps_the_backup_and_ledgers(self):
        append(self.ledgers.items, [], key=lambda entry: None)
        original = self.ledgers.original
        original.chmod(0o644)
        original.write_text("original body", encoding="utf-8")
        before = self.body.read_bytes()
        with mock.patch.object(
            record_module, "committed_entries", side_effect=LedgerFault(Path("x"), 1, "bad")
        ):
            write_package.transaction._discard_before_commit(
                self.ledgers, original, self.body, b"old"
            )
        self.assertTrue(original.exists())
        self.assertTrue(self.ledgers.items.exists())
        self.assertEqual(self.body.read_bytes(), before)


class View(Base):
    def test_an_unusable_cwd_selects_an_item_with_applies(self):
        for cwd in ("~nosuchuser", "/tmp/a\x00b"):
            with self.subTest(cwd=cwd):
                result = project(self.body, self.ledgers, budget=4000, cwd=cwd)
                lines = [line for line in result.text.splitlines() if line.startswith("- ")]
                self.assertTrue(any("G-1" in line for line in lines), result.text)

    def test_a_repeated_field_label_is_refused(self):
        text = "### G-1 · goal · active\n\n- Words: 「a」.\n- Carrier: one\n- Carrier: two\n"
        with self.assertRaises(view.BodyFault):
            view.parse_body(text)

    def test_a_tilde_fence_inside_a_backtick_block_does_not_hide_later_items(self):
        text = (
            "### G-1 · goal · active\n\n- Words: 「a」.\n\n"
            "```\n~~~\n```\n\n### D-1 · decision · active\n\n- Words: 「b」.\n"
        )
        found = [item.id for item in view.parse_body(text)]
        self.assertEqual(found, ["G-1", "D-1"])


if __name__ == "__main__":
    unittest.main()
