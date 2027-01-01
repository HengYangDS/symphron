"""Ninth audit: record core fixes — typed rejection after two versions restated, the adopt
backup's fsync, a changed line naming a departed relation, and quoted TOML keys."""

import datetime as dt
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_state import Ledgers, at, reading, said, shown

from symphron.record import (
    adopt,
    changes,
    config,
    held_items,
    read,
    read_record,
    registry,
    set_state,
)


class TwoVersionRejection(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.ledgers = Ledgers(self.folder.name)
        self.ledgers.add(
            words=[said("Keep one.", 0, "rec-w1"), said("Keep two.", 0, "rec-w2")],
            readings=[
                reading(text="Keep one."),
                reading(entry="D-2", version=1, text="Keep two.", quotes=("rec-w2",)),
            ],
        )

    def test_a_typed_rejection_blocks_both_versions_restated_in_one_turn(self):
        self.ledgers.add(
            questions=[
                shown(
                    "我这样理解：Keep one. [D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                    position=0,
                ),
                shown(
                    "我这样理解：Keep two. [D-2 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-2",
                    version=1,
                    position=1,
                ),
            ],
            words=[
                said("不认可", 3, "rec-t1"),
                *[said(f"another {n}", 4 + n, f"rec-x{n}") for n in range(6)],
            ],
        )
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "awaiting answer")
        self.assertEqual(states[("D-2", 1)].state, "awaiting answer")

    def test_a_typed_rejection_still_blocks_a_bound_version_beside_an_unbound_restatement(self):
        self.ledgers.add(
            questions=[
                shown(
                    "我这样理解：Keep one. [D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                    position=0,
                ),
                shown("我这样理解：unrelated", 2, "rec-r1", kind="restatement", position=1),
            ],
            words=[
                said("不认可", 3, "rec-t1"),
                *[said(f"another {n}", 4 + n, f"rec-x{n}") for n in range(6)],
            ],
        )
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "awaiting answer")

    def test_a_typed_confirmation_beside_an_unbound_restatement_confirms_no_version(self):
        self.ledgers.add(
            questions=[
                shown(
                    "我这样理解：Keep one. [D-1 v1]",
                    2,
                    "rec-r1",
                    kind="restatement",
                    entry="D-1",
                    version=1,
                    position=0,
                ),
                shown("我这样理解：unrelated", 2, "rec-r1", kind="restatement", position=1),
            ],
            words=[said("认可", 3, "rec-t1")],
        )
        states = self.ledgers.state()
        self.assertEqual(states[("D-1", 1)].state, "awaiting answer")


class BackupSynced(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        (root / ".git").mkdir()
        self.ledgers = Ledgers(root / "records" / "invented")
        self.body = root / "record.md"
        self.body.write_text("### D-1 · decision · active\n\n- Words: 「w」.\n", encoding="utf-8")

    def test_adopt_fsyncs_the_original_backup_before_committing(self):
        calls = []
        real = os.fsync

        def spy(descriptor):
            try:
                calls.append(os.fstat(descriptor).st_ino)
            except OSError:
                calls.append(None)
            return real(descriptor)

        with mock.patch("os.fsync", spy):
            adopt(self.ledgers, self.body, at(0))
        self.assertIn(os.stat(self.ledgers.original).st_ino, calls)


BODY = """### T-1 · task · active

- Words: 「one」.

### T-2 · task · active

- Words: 「two」.
- Relations: serves T-1
"""


class ChangedLineRelations(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        (root / ".git").mkdir()
        self.ledgers = Ledgers(root / "records" / "invented")
        self.body = root / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        adopt(self.ledgers, self.body, at(0))

    def test_a_changed_line_does_not_name_a_relation_that_departed_in_the_same_turn(self):
        before = read_record(self.body, self.ledgers)
        held = held_items(before)
        set_state(self.ledgers, self.body, id="T-1", state="done", by={"person": True}, now=at(5))
        read(self.ledgers, self.body, id="T-2", text="new two", by={"person": True}, now=at(6))
        after = read_record(self.body, self.ledgers)
        lines, gone, _, _ = changes(after, held, beside={item.id for item in before.shown})
        self.assertTrue(lines, (lines, gone))
        self.assertNotIn("serves T-1", "\n".join(lines))


class QuotedConfigKeys(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.scope = root / "work"
        self.scope.mkdir()
        self.body = root / "body.md"
        self.body.write_text(BODY, encoding="utf-8")

    def test_a_quoted_inline_record_is_refused(self):
        config.path_of(self.home).write_text(
            f'"record" = [{{name = "invented", body = "{self.body}", '
            f'scope = ["{self.scope}"], until = "2099-12-31"}}]\n',
            encoding="utf-8",
        )
        with self.assertRaises(config.ConfigFault):
            config.records(self.home, dt.date(2026, 12, 31))

    def test_a_quoted_record_table_and_name_can_be_extended(self):
        config.path_of(self.home).write_text(
            f'[["record"]]\n"name" = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.scope}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        registry.extend(self.home, name="invented", until="2100-06-30")
        text = config.path_of(self.home).read_text(encoding="utf-8")
        self.assertNotIn("2099-12-31", text)
        self.assertIn('until = "2100-06-30"', text)

    def test_extend_ignores_an_until_line_inside_a_multiline_string(self):
        config.path_of(self.home).write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.scope}"]\nuntil = "2099-12-31"\n'
            f'note = """\nuntil = "2000-01-01"\n"""\n',
            encoding="utf-8",
        )
        registry.extend(self.home, name="invented", until="2100-06-30")
        text = config.path_of(self.home).read_text(encoding="utf-8")
        self.assertNotIn("2099-12-31", text)
        self.assertIn('until = "2100-06-30"', text)
        self.assertIn('until = "2000-01-01"', text)

    def test_extend_finds_until_after_a_nested_array(self):
        config.path_of(self.home).write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.scope}"]\nmatrix = [\n  [1, 2],\n]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        registry.extend(self.home, name="invented", until="2100-06-30")
        text = config.path_of(self.home).read_text(encoding="utf-8")
        self.assertIn('until = "2100-06-30"', text)

    def test_an_inline_record_after_a_nested_array_is_refused(self):
        config.path_of(self.home).write_text(
            f'matrix = [\n  [1, 2],\n]\nrecord = [{{name = "invented", body = "{self.body}", '
            f'scope = ["{self.scope}"], until = "2099-12-31"}}]\n',
            encoding="utf-8",
        )
        with self.assertRaises(config.ConfigFault):
            config.records(self.home, dt.date(2026, 12, 31))

    def test_a_record_key_inside_a_multiline_string_is_not_an_inline_record(self):
        config.path_of(self.home).write_text(
            f'note = """\nrecord = "x"\n"""\n[[record]]\nname = "invented"\n'
            f'body = "{self.body}"\nscope = ["{self.scope}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        found = config.records(self.home, dt.date(2026, 12, 31))
        self.assertEqual([item["name"] for item in found], ["invented"])


if __name__ == "__main__":
    unittest.main()
