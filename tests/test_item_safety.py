"""Item command safety: the CLI's split, the Plan on a split child, reading canonical form, a
failed body write, a held lock, damaged ledgers, field labels and exact body comparison; on
invented records and ledgers only."""

import hashlib
import io
import json
import os
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.record import (
    ItemFault,
    LedgerFault,
    Ledgers,
    add,
    adopt,
    entries,
    ledger_lock,
    load,
    parse_body,
    render,
)

NOW = "2026-12-19T08:00:00Z"
BY = {"person": True}
FIELDS = ["Words=「do it」", "Carrier=notes/plan.md", "Plan=none (no plan file)"]


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        self.ledgers = Ledgers(root / "records" / "record")
        self.ledgers.folder.mkdir(parents=True)
        self.body_dir = root / "body"
        self.body_dir.mkdir()
        self.body = self.body_dir / "record.md"
        self.body.write_text(render({}, {}), encoding="utf-8")
        self.ledgers.items.write_text("", encoding="utf-8")

    def add(self, ident="T-1", **kw):
        args = {
            "id": ident,
            "level": "task",
            "fields": list(FIELDS),
            "by": BY,
            "now": NOW,
        }
        args.update(kw)
        return add(self.ledgers, self.body, **args)

    def count(self, name):
        return len(list(entries(self.ledgers / name)))


class SplitAndPlan(Base):
    def test_split_of_a_projected_item_whose_plan_names_it_succeeds(self):
        plan = self.body_dir / "notes" / "plan.md"
        plan.parent.mkdir(parents=True)
        plan.write_text("# Plan\n\n- T-1: the work\n", encoding="utf-8")
        self.add(fields=["Words=「do it」", "Carrier=notes/plan.md", "Plan=notes/plan.md"])
        from symphron.record import split

        made = split(self.ledgers, self.body, id="T-1", into=["T-2", "T-3"], by=BY, now=NOW)
        self.assertEqual([m["id"] for m in made], ["T-2", "T-3", "T-1"])
        self.assertEqual(load(self.ledgers)["T-2"]["fields"]["Plan"], "notes/plan.md")

    def test_split_still_refuses_a_child_missing_a_required_field(self):
        from symphron.record import append, split

        entry = {
            "kind": "item",
            "id": "T-1",
            "version": 1,
            "level": "task",
            "state": "active",
            "fields": {"Words": "「do it」"},
            "action": "create",
            "at": NOW,
            "by": BY,
        }
        append(self.ledgers.items, [entry])
        self.body.write_text(render({"T-1": entry}, {}), encoding="utf-8")
        with self.assertRaises(ItemFault) as raised:
            split(self.ledgers, self.body, id="T-1", into=["T-2", "T-3"], by=BY, now=NOW)
        self.assertIn("lacks Carrier", str(raised.exception))
        self.assertEqual(list(load(self.ledgers)), ["T-1"])


class ReadingForm(Base):
    def test_a_reading_cannot_hold_a_line_break(self):
        for reading in ("line one\nline two", "line one\rline two"):
            with self.subTest(reading=reading):
                with self.assertRaises(ItemFault) as raised:
                    self.add(reading=reading)
                self.assertIn("line break", str(raised.exception))
        self.assertEqual(list(load(self.ledgers)), [])

    def test_a_reading_is_stored_stripped(self):
        self.add(reading="  ship the change  ")
        stored = [e for e in entries(self.ledgers / "readings.jsonl") if e["kind"] == "reading"]
        self.assertEqual(stored[0]["text"], "ship the change")
        parsed = parse_body(self.body.read_text(encoding="utf-8"))
        self.assertEqual(parsed[0].reading, "ship the change")
        self.assertIn("- Reading: ship the change\n", self.body.read_text(encoding="utf-8"))

    def test_field_values_are_stored_stripped(self):
        self.add(
            fields=[
                "Words=「do it」",
                "Carrier=  notes/plan.md  ",
                "Plan=none (no plan)",
            ]
        )
        self.assertEqual(load(self.ledgers)["T-1"]["fields"]["Carrier"], "notes/plan.md")


class BodyFailure(Base):
    def test_a_body_that_cannot_be_staged_writes_nothing(self):
        self.add("T-1")
        before_body = self.body.read_bytes()
        item_lines = self.count("items.jsonl")
        reading_lines = self.count("readings.jsonl")
        self.body_dir.chmod(0o555)
        try:
            with self.assertRaises(ItemFault) as raised:
                self.add("T-2", reading="a reading")
        finally:
            self.body_dir.chmod(0o755)
        self.assertIn("cannot be written", str(raised.exception))
        self.assertEqual(self.count("items.jsonl"), item_lines)
        self.assertEqual(self.count("readings.jsonl"), reading_lines)
        self.assertEqual(self.body.read_bytes(), before_body)

    def test_a_change_of_line_endings_is_a_hand_edit(self):
        self.add("T-1")
        expected = self.body.read_bytes()
        self.body.write_bytes(expected.replace(b"\n", b"\r\n"))
        with self.assertRaises(ItemFault) as raised:
            self.add("T-2")
        self.assertIn("line", str(raised.exception))
        self.assertEqual(self.body.read_bytes(), expected.replace(b"\n", b"\r\n"))
        self.body.write_bytes(expected.rstrip(b"\n"))
        with self.assertRaises(ItemFault):
            self.add("T-2")
        self.assertEqual(list(load(self.ledgers)), ["T-1"])

    def test_a_declaration_note_that_cannot_be_written_names_the_new_version(self):
        self.add("T-1")
        note = self.ledgers / "declared.json"
        note.unlink()
        note.mkdir()
        with self.assertRaises(ItemFault) as raised:
            self.add("T-2")
        message = str(raised.exception)
        self.assertIn("the ledger and the body hold the new version", message)
        self.assertIn("symphron record render --record NAME", message)
        self.assertIn("T-2", load(self.ledgers))
        self.assertIn("### T-2 ", self.body.read_text(encoding="utf-8"))


class HeldLock(Base):
    def test_another_writer_waits_for_the_record_lock(self):
        done = {}

        def work():
            done["item"] = self.add("T-1")

        with ledger_lock(self.ledgers):
            thread = threading.Thread(target=work)
            thread.start()
            time.sleep(0.3)
            self.assertNotIn("item", done)
        thread.join(10)
        self.assertIn("item", done)
        self.assertEqual(list(load(self.ledgers)), ["T-1"])

    def test_two_writers_keep_both_items_in_the_body(self):
        errors = []

        def work(ident):
            try:
                self.add(ident)
            except Exception as error:  # recorded for the assertion below
                errors.append(error)

        threads = [threading.Thread(target=work, args=(ident,)) for ident in ("T-1", "T-2")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
        self.assertEqual(errors, [])
        self.assertEqual(sorted(load(self.ledgers)), ["T-1", "T-2"])
        parsed = [item.id for item in parse_body(self.body.read_text(encoding="utf-8"))]
        self.assertEqual(sorted(parsed), ["T-1", "T-2"])


class Labels(Base):
    def test_a_field_label_must_read_back_unchanged(self):
        for label in ("**Words extra", "Held by of X", "**Words"):
            with self.subTest(label=label):
                fields = [*FIELDS, f"{label}=value"]
                with self.assertRaises(ItemFault) as raised:
                    self.add(fields=fields)
                self.assertIn("read back", str(raised.exception))
        self.assertEqual(list(load(self.ledgers)), [])

    def test_an_ordinary_label_is_accepted(self):
        self.add(fields=[*FIELDS, "Held by=none (a standing rule)"])
        self.assertEqual(load(self.ledgers)["T-1"]["fields"]["Held by"], "none (a standing rule)")


class Cli(Base):
    def setUp(self):
        super().setUp()
        self.root = self.ledgers.folder.parent.parent
        inside = self.root / "work"
        inside.mkdir()
        declared = {"body": "sha256:" + hashlib.sha256(self.body.read_bytes()).hexdigest()}
        (self.ledgers / "declared.json").write_text(json.dumps(declared), encoding="utf-8")
        (self.root / "config.toml").write_text(
            f'[[record]]\nname = "record"\nbody = "{self.body}"\n'
            f'scope = ["{inside}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )

    def run_cli(self, *arguments):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.root)}),
            redirect_stdout(out),
            redirect_stderr(out),
        ):
            code = main(list(arguments))
        return code, out.getvalue()

    def test_split_change_state_and_withdraw_through_the_cli(self):
        code, out = self.run_cli(
            "item", "add", "--record", "record", "--id", "G-1", "--level", "goal",
            "--field", "Words=「keep it」", "--field", "Carrier=notes/plan.md",
            "--field", "Plan=none (no plan file)", "--reading", "every word stays",
        )  # fmt: skip
        self.assertEqual((code, out), (0, "symphron item add: ok\nitem  G-1 v1 create (active)\n"))
        code, out = self.run_cli(
            "item", "change", "--record", "record", "--id", "G-1",
            "--field", "Words=「keep it always」",
        )  # fmt: skip
        self.assertEqual(
            (code, out), (0, "symphron item change: ok\nitem  G-1 v2 change (active)\n")
        )
        code, out = self.run_cli(
            "item", "state", "--record", "record", "--id", "G-1", "--state", "done"
        )
        self.assertEqual((code, out), (0, "symphron item state: ok\nitem  G-1 v3 state (done)\n"))
        code, out = self.run_cli(
            "item", "split", "--record", "record", "--id", "G-1",
            "--into", "G-2", "--into", "G-3",
        )  # fmt: skip
        self.assertEqual(code, 0, out)
        self.assertEqual(
            out,
            "symphron item split: ok\n"
            "item  G-2 v1 split (done)\n"
            "item  G-3 v1 split (done)\n"
            "item  G-1 v4 split (replaced)\n",
        )
        self.assertEqual(sorted(load(self.ledgers)), ["G-1", "G-2", "G-3"])
        code, out = self.run_cli("item", "withdraw", "--record", "record", "--id", "G-2")
        self.assertEqual(
            (code, out),
            (0, "symphron item withdraw: ok\nitem  G-2 v2 withdraw (withdrawn)\n"),
        )

    def test_split_refuses_a_single_identifier_and_missing_into(self):
        self.run_cli(
            "item", "add", "--record", "record", "--id", "G-1", "--level", "goal",
            "--field", "Words=「keep it」", "--field", "Carrier=notes/plan.md",
            "--field", "Plan=none (no plan file)",
        )  # fmt: skip
        code, out = self.run_cli("item", "split", "--record", "record", "--id", "G-1")
        self.assertEqual(code, 2)
        self.assertIn("usage:", out)
        code, out = self.run_cli(
            "item", "split", "--record", "record", "--id", "G-1", "--into", "G-2"
        )
        self.assertEqual(code, 1)
        self.assertIn("at least two", out)

    def test_a_damaged_ledger_is_reported_without_a_traceback(self):
        self.ledgers.items.write_text("not a ledger line\n", encoding="utf-8")
        code, out = self.run_cli(
            "item", "add", "--record", "record", "--id", "G-1", "--level", "goal",
            "--field", "Words=「keep it」",
        )  # fmt: skip
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("symphron item add: refused\n"), out)
        self.assertNotIn("Traceback", out)
        code, out = self.run_cli("record", "render", "--record", "record")
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("symphron record render: refused\n"), out)

    def test_import_with_a_damaged_readings_ledger_writes_nothing(self):
        self.ledgers.items.unlink()
        (self.ledgers / "readings.jsonl").write_text("not a ledger line\n", encoding="utf-8")
        self.body.write_text("### G-1 · goal · active\n\n- Words: 「keep it」\n", encoding="utf-8")
        original = self.body.read_bytes()
        code, out = self.run_cli("record", "import", "--record", "record")
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("symphron record import: refused\n"), out)
        self.assertFalse(self.ledgers.items.exists())
        self.assertFalse(self.ledgers.original.exists())
        self.assertEqual(self.body.read_bytes(), original)


class AdoptRefusals(Base):
    def setUp(self):
        super().setUp()
        self.ledgers.items.unlink()

    def test_adopt_refuses_a_saved_original_or_a_body_that_is_not_utf8(self):
        self.body.write_text("### G-1 · goal · active\n\n- Words: 「keep it」\n", encoding="utf-8")
        self.ledgers.original.write_bytes(b"earlier")
        with self.assertRaises(ItemFault) as raised:
            adopt(self.ledgers, self.body, NOW)
        self.assertIn("already exists", str(raised.exception))
        self.assertFalse(self.ledgers.items.exists())
        self.ledgers.original.unlink()
        self.body.write_bytes(b"\xff\xfe")
        with self.assertRaises(ItemFault) as raised:
            adopt(self.ledgers, self.body, NOW)
        self.assertIn("UTF-8", str(raised.exception))
        self.assertFalse(self.ledgers.items.exists())

    def test_adopt_refuses_a_damaged_readings_ledger_before_writing(self):
        self.body.write_text("### G-1 · goal · active\n\n- Words: 「keep it」\n", encoding="utf-8")
        (self.ledgers / "readings.jsonl").write_text("not a ledger line\n", encoding="utf-8")
        with self.assertRaises(LedgerFault):
            adopt(self.ledgers, self.body, NOW)
        self.assertFalse(self.ledgers.items.exists())
        self.assertFalse(self.ledgers.original.exists())

    def test_adopt_refuses_a_readings_entry_lacking_a_version_before_writing(self):
        from symphron.record import append

        self.body.write_text(
            "### G-1 · goal · active\n\n- Words: 「keep it」\n- Reading: a reading\n",
            encoding="utf-8",
        )
        append(
            self.ledgers / "readings.jsonl",
            [{"kind": "reading", "entry": "G-1", "text": "a reading"}],
        )
        with self.assertRaises(ItemFault) as raised:
            adopt(self.ledgers, self.body, NOW)
        self.assertIn("lacks its entry or version", str(raised.exception))
        self.assertFalse(self.ledgers.items.exists())
        self.assertFalse(self.ledgers.original.exists())

    def test_adopt_refuses_a_bold_label_that_does_not_read_back(self):
        from symphron.record import BodyFault

        self.body.write_text("### G-1 · goal · active\n\n- **Foo: bar** — x\n", encoding="utf-8")
        with self.assertRaises(BodyFault):
            adopt(self.ledgers, self.body, NOW)


class PostWriteFault(Base):
    def test_an_item_add_that_fails_after_the_ledger_append_states_what_holds(self):
        home = self.ledgers.folder.parent.parent
        (home / "config.toml").write_text(
            f'[[record]]\nname = "record"\nbody = "{self.body}"\n'
            f'scope = ["{home}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        replace = os.replace

        def failing(source, target):
            if Path(target).resolve() == self.body.resolve():
                raise OSError("no room for the body")
            return replace(source, target)

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(home)}),
            mock.patch.object(os, "replace", side_effect=failing),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = main(
                [
                    "item",
                    "add",
                    "--record",
                    "record",
                    "--id",
                    "C-1",
                    "--level",
                    "task",
                    "--field",
                    "Words=「do it」",
                    "--field",
                    "Carrier=notes/plan.md",
                    "--field",
                    "Plan=none (no plan file)",
                ]
            )
        self.assertEqual(code, 1)
        self.assertEqual(err.getvalue(), "")
        self.assertTrue(out.getvalue().startswith("symphron item add: refused\n"), out.getvalue())
        self.assertIn("impact  the ledger holds the new version", out.getvalue())
        self.assertNotIn("no item was changed", out.getvalue())
        self.assertIn("C-1", load(self.ledgers))


if __name__ == "__main__":
    unittest.main()
