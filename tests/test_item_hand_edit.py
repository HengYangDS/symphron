"""A body edited by hand: the refusal it causes, and what `record render` keeps of it."""

import hashlib
from unittest import mock

from test_item_commands import Base

from symphron.record import ItemFault, entries, ledger_path, render_body


class HandEdit(Base):
    def test_a_hand_edit_stops_the_next_command_and_names_the_line(self):
        self.add(id="T-1")
        edited = self.body.read_text(encoding="utf-8").replace("「do it」", "「change it」")
        self.body.write_text(edited, encoding="utf-8")
        lines = len(list(entries(ledger_path(self.ledgers))))
        with self.assertRaises(ItemFault) as raised:
            self.add(id="T-2")
        said = str(raised.exception)
        self.assertIn("line", said)
        self.assertLess(said.index("symphron record render"), said.index("`symphron item`"))
        self.assertEqual(len(list(entries(ledger_path(self.ledgers)))), lines)
        self.assertEqual(self.body.read_text(encoding="utf-8"), edited)

    def test_render_writes_the_body_from_the_ledger_after_a_hand_edit(self):
        self.add(id="T-1")
        expected = self.body.read_text(encoding="utf-8")
        edited = expected.replace("「do it」", "「change it」").encode("utf-8") + b"\xff"
        self.body.write_bytes(edited)
        count, kept = render_body(self.ledgers, self.body)
        self.assertEqual(count, 1)
        self.assertEqual(self.body.read_text(encoding="utf-8"), expected)
        digest = hashlib.sha256(edited).hexdigest()[:12]
        self.assertEqual(kept, self.ledgers / f"body.replaced-{digest}.md")
        self.assertEqual(kept.read_bytes(), edited)

    def test_render_keeps_nothing_when_the_body_is_equal_or_missing(self):
        self.add(id="T-1")
        expected = self.body.read_text(encoding="utf-8")
        self.assertEqual(render_body(self.ledgers, self.body), (1, None))
        self.body.unlink()
        self.assertEqual(render_body(self.ledgers, self.body), (1, None))
        self.assertEqual(self.body.read_text(encoding="utf-8"), expected)
        self.assertEqual(list(self.ledgers.glob("body.replaced-*")), [])

    def test_render_leaves_the_body_when_the_copy_cannot_be_written(self):
        self.add(id="T-1")
        self.body.write_text("mine\n", encoding="utf-8")
        digest = hashlib.sha256(b"mine\n").hexdigest()[:12]
        (self.ledgers / f"body.replaced-{digest}.md").mkdir()
        with self.assertRaises(ItemFault) as raised:
            render_body(self.ledgers, self.body)
        self.assertIn("cannot be kept", str(raised.exception))
        self.assertEqual(self.body.read_text(encoding="utf-8"), "mine\n")
        left = [path for path in self.body.parent.iterdir() if "tmp" in path.name]
        self.assertEqual(left, [], "the scratch file is removed")

    def test_a_render_that_fails_after_keeping_names_the_kept_file(self):
        self.add(id="T-1")
        self.body.write_text("mine\n", encoding="utf-8")
        with (
            mock.patch(
                "symphron.record.item_commands.update_declared",
                side_effect=ItemFault("the declaration note cannot be written"),
            ),
            self.assertRaises(ItemFault) as raised,
        ):
            render_body(self.ledgers, self.body)
        (kept,) = self.ledgers.glob("body.replaced-*.md")
        self.assertIn(f"the edited body is kept at {kept}", str(raised.exception))
        self.assertEqual(raised.exception.impact, "the ledger and the body hold the new version")

    def test_a_missing_body_stops_the_next_command(self):
        self.add(id="T-1")
        self.body.unlink()
        with self.assertRaises(ItemFault) as raised:
            self.add(id="T-2")
        self.assertIn("missing", str(raised.exception))
        self.assertFalse(self.body.exists())
