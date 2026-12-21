"""An item's applicability: the --applies and --everywhere flags, the Applies to line of the
generated body, item list, and the checks on an item entry. Invented records and ledgers only."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.record import (
    ItemFault,
    add,
    adopt,
    append,
    change,
    entries,
    ledger_path,
    load,
    parse_body,
    render,
    split,
)

NOW = "2026-12-19T08:00:00Z"
BY = {"person": True}


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.ledgers = root / "records" / "record"
        self.ledgers.mkdir(parents=True)
        self.body = root / "record.md"
        self.body.write_text(render({}, {}), encoding="utf-8")
        ledger_path(self.ledgers).write_text("", encoding="utf-8")

    def tearDown(self):
        self.folder.cleanup()

    def add(self, ident="T-1", **kw):
        args = {
            "id": ident,
            "level": "task",
            "fields": ["Words=「do it」", "Carrier=notes/plan.md", "Plan=none (no plan file)"],
            "by": BY,
            "now": NOW,
        }
        args.update(kw)
        return add(self.ledgers, self.body, **args)

    def snapshot(self):
        return (
            ledger_path(self.ledgers).read_bytes(),
            self.body.read_bytes(),
        )


class Applies(Base):
    def test_add_stores_the_patterns_and_the_body_shows_them(self):
        self.add(applies=["src", "docs"])
        self.assertEqual(load(self.ledgers)["T-1"]["applies"], ["src", "docs"])
        text = self.body.read_text(encoding="utf-8")
        self.assertIn("- Applies to: src, docs\n", text)
        self.assertEqual(parse_body(text)[0].fields["Applies to"], "src, docs")

    def test_patterns_are_normalized(self):
        self.add(applies=["./src/", "docs/../docs/a.md"])
        self.assertEqual(load(self.ledgers)["T-1"]["applies"], ["src", "docs/a.md"])

    def test_a_refused_pattern_writes_nothing(self):
        for pattern in ("", "   ", "a,b", "a\nb", "~/notes", "~"):
            with self.subTest(pattern=pattern):
                before = self.snapshot()
                with self.assertRaises(ItemFault) as caught:
                    self.add(applies=[pattern])
                self.assertIn("pattern", str(caught.exception))
                self.assertEqual(self.snapshot(), before)

    def test_applies_cannot_be_given_as_a_field(self):
        before = self.snapshot()
        with self.assertRaises(ItemFault) as caught:
            self.add(fields=["Words=「do it」", "Carrier=notes/plan.md", "Applies to=src"])
        self.assertIn("--applies", str(caught.exception))
        self.assertEqual(self.snapshot(), before)
        self.add()
        with self.assertRaises(ItemFault) as caught:
            change(
                self.ledgers,
                self.body,
                id="T-1",
                fields=["Applies to=src"],
                by=BY,
                now=NOW,
            )
        self.assertIn("--applies", str(caught.exception))
        self.assertNotIn("applies", load(self.ledgers)["T-1"])

    def test_change_replaces_and_everywhere_clears(self):
        self.add(applies=["src"])
        changed = change(self.ledgers, self.body, id="T-1", applies=["docs"], by=BY, now=NOW)
        self.assertEqual((changed["version"], changed["applies"]), (2, ["docs"]))
        text = self.body.read_text(encoding="utf-8")
        self.assertIn("- Applies to: docs\n", text)
        cleared = change(self.ledgers, self.body, id="T-1", everywhere=True, by=BY, now=NOW)
        self.assertEqual(cleared["version"], 3)
        self.assertNotIn("applies", cleared)
        self.assertNotIn("Applies to", self.body.read_text(encoding="utf-8"))
        self.assertEqual(
            [entry.get("applies") for entry in entries(ledger_path(self.ledgers))],
            [["src"], ["docs"], None],
        )

    def test_both_flags_or_no_change_is_refused(self):
        self.add(applies=["src"])
        self.add("T-2")
        before = self.snapshot()
        with self.assertRaises(ItemFault):
            change(
                self.ledgers,
                self.body,
                id="T-1",
                applies=["docs"],
                everywhere=True,
                by=BY,
                now=NOW,
            )
        with self.assertRaises(ItemFault) as caught:
            change(self.ledgers, self.body, id="T-1", applies=["src"], by=BY, now=NOW)
        self.assertIn("already holds", str(caught.exception))
        with self.assertRaises(ItemFault) as caught:
            change(self.ledgers, self.body, id="T-2", everywhere=True, by=BY, now=NOW)
        self.assertIn("already holds", str(caught.exception))
        self.assertEqual(self.snapshot(), before)

    def test_add_with_both_flags_is_refused(self):
        before = self.snapshot()
        with self.assertRaises(ItemFault):
            self.add(applies=["src"], everywhere=True)
        self.assertEqual(self.snapshot(), before)

    def test_another_change_keeps_applies(self):
        self.add(applies=["src"])
        changed = change(
            self.ledgers,
            self.body,
            id="T-1",
            fields=["Carrier=other.md"],
            by=BY,
            now=NOW,
        )
        self.assertEqual((changed["version"], changed["applies"]), (2, ["src"]))

    def test_split_children_inherit_applies(self):
        self.add(applies=["src"])
        children = split(self.ledgers, self.body, id="T-1", into=["T-2", "T-3"], by=BY, now=NOW)
        self.assertEqual(
            [(entry["id"], entry.get("applies")) for entry in children],
            [("T-2", ["src"]), ("T-3", ["src"]), ("T-1", ["src"])],
        )
        text = self.body.read_text(encoding="utf-8")
        self.assertEqual(text.count("- Applies to: src\n"), 3)

    def test_adopt_reads_applies_from_the_body(self):
        original = (
            "# Invented record\n\n### G-1 · goal · active\n\n- Words: 「keep it」.\n"
            "- Reading: keep it.\n- Applies to: src, docs\n- Plan: none (no plan file)\n"
        )
        self.body.write_text(original, encoding="utf-8")
        ledger_path(self.ledgers).unlink()
        adopt(self.ledgers, self.body, NOW)
        entry = load(self.ledgers)["G-1"]
        self.assertEqual(entry["applies"], ["src", "docs"])
        self.assertNotIn("Applies to", entry["fields"])
        self.assertIn("- Applies to: src, docs\n", self.body.read_text(encoding="utf-8"))

    def test_add_everywhere_stores_no_applies(self):
        entry = self.add(everywhere=True)
        self.assertNotIn("applies", entry)
        self.assertNotIn("Applies to", self.body.read_text(encoding="utf-8"))

    def test_adopt_normalizes_a_relative_pattern(self):
        original = (
            "# Invented record\n\n### G-1 · goal · active\n\n- Words: 「keep it」.\n"
            "- Reading: keep it.\n- Applies to: ./src/, docs/../docs/a.md\n"
            "- Plan: none (no plan file)\n"
        )
        self.body.write_text(original, encoding="utf-8")
        ledger_path(self.ledgers).unlink()
        adopt(self.ledgers, self.body, NOW)
        self.assertEqual(load(self.ledgers)["G-1"]["applies"], ["src", "docs/a.md"])

    def test_adopt_refuses_an_empty_or_invalid_applies_without_writing(self):
        for value in ("", "~/notes"):
            with self.subTest(value=value):
                original = (
                    "# Invented record\n\n### G-1 · goal · active\n\n- Words: 「keep it」.\n"
                    f"- Reading: keep it.\n- Applies to: {value}\n- Plan: none (no plan file)\n"
                )
                self.body.write_text(original, encoding="utf-8")
                ledger_path(self.ledgers).unlink(missing_ok=True)
                head = ledger_path(self.ledgers).with_name("items.jsonl.head")
                head.unlink(missing_ok=True)
                with self.assertRaises(ItemFault):
                    adopt(self.ledgers, self.body, NOW)
                self.assertFalse(ledger_path(self.ledgers).exists())
                self.assertEqual(self.body.read_text(encoding="utf-8"), original)

    def test_a_malformed_applies_entry_stops_the_load(self):
        good = {
            "kind": "item",
            "id": "T-1",
            "version": 1,
            "level": "task",
            "state": "active",
            "fields": {},
            "action": "create",
            "at": NOW,
            "by": BY,
        }
        for bad in ("src", [], [1], [""], ["a,b"], ["~/x"], None):
            with self.subTest(applies=bad):
                entry = good | {"applies": bad}
                for path in (
                    ledger_path(self.ledgers),
                    ledger_path(self.ledgers).with_name("items.jsonl.head"),
                ):
                    path.unlink(missing_ok=True)
                append(ledger_path(self.ledgers), [entry])
                with self.assertRaises(ItemFault) as caught:
                    load(self.ledgers)
                self.assertIn("T-1", str(caught.exception))


class ItemListCli(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.body = root / "record.md"
        self.body.write_text(render({}, {}), encoding="utf-8")
        inside = root / "work"
        inside.mkdir()
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{inside}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        self.ledgers = self.home / "records" / "invented"
        ledger_path(self.ledgers).parent.mkdir(parents=True, exist_ok=True)
        ledger_path(self.ledgers).write_text("", encoding="utf-8")

    def tearDown(self):
        self.folder.cleanup()

    def run_cli(self, *arguments):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(out),
        ):
            code = main(list(arguments))
        return code, out.getvalue()

    def add_args(self, ident, *extra):
        return (
            "item",
            "add",
            "--record",
            "invented",
            "--id",
            ident,
            "--level",
            "task",
            "--field",
            "Words=「do it」",
            "--field",
            "Carrier=notes/plan.md",
            "--field",
            "Plan=none (no plan file)",
            *extra,
        )

    def test_applies_and_everywhere_through_the_cli(self):
        code, out = self.run_cli(*self.add_args("T-1", "--applies", "src", "--applies", "docs"))
        self.assertEqual((code, out), (0, "symphron item add: ok\nitem  T-1 v1 create (active)\n"))
        self.assertEqual(load(self.ledgers)["T-1"]["applies"], ["src", "docs"])
        code, out = self.run_cli(
            "item", "change", "--record", "invented", "--id", "T-1", "--everywhere"
        )
        self.assertEqual(
            (code, out), (0, "symphron item change: ok\nitem  T-1 v2 change (active)\n")
        )
        self.assertNotIn("applies", load(self.ledgers)["T-1"])
        code, out = self.run_cli(*self.add_args("T-2"))
        self.assertEqual(code, 0)

    def test_add_everywhere_through_the_cli(self):
        code, out = self.run_cli(*self.add_args("T-1", "--everywhere"))
        self.assertEqual((code, out), (0, "symphron item add: ok\nitem  T-1 v1 create (active)\n"))
        self.assertNotIn("applies", load(self.ledgers)["T-1"])

    def test_item_list_prints_each_item_and_where_it_applies(self):
        self.run_cli(*self.add_args("T-1", "--applies", "src", "--applies", "docs"))
        self.run_cli(*self.add_args("T-2"))
        code, out = self.run_cli("item", "list", "--record", "invented")
        self.assertEqual(
            (code, out),
            (
                0,
                "symphron item list: ok\n"
                "T-1  task active: src, docs\n"
                "T-2  task active: everywhere\n",
            ),
        )

    def test_usage_lists_the_flags(self):
        code, out = self.run_cli("item")
        self.assertEqual(code, 2)
        self.assertIn("[--applies PATTERN]...", out)
        self.assertIn("[--everywhere]", out)
        self.assertIn("item list --record NAME", out)
