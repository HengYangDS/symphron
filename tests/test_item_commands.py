"""The item commands and the one-time import, on invented records and ledgers only."""

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.record import (
    BodyFault,
    ItemFault,
    add,
    adopt,
    change,
    entries,
    ledger_path,
    load,
    original_path,
    parse_body,
    read,
    render,
    render_body,
    set_state,
    split,
    withdraw,
)

NOW = "2026-12-19T08:00:00Z"
BY = {"person": True}
BODY = """# Invented record

### G-1 · goal · active

- Words: 「keep my words in front of the agent」.
- Reading: every instruction stays in front of the agent.
- Carrier: the guide
- Plan: notes/plan.md

### T-1 · task · active

- Words: 「finish the thing」.
- Reading: ship the change.
- Carrier: notes/plan.md
- Plan: notes/plan.md
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.ledgers = root / "records" / "record"
        self.ledgers.mkdir(parents=True)
        self.body = root / "record.md"
        self.body.write_text(render({}, {}), encoding="utf-8")
        ledger_path(self.ledgers).write_text("", encoding="utf-8")
        self.now = NOW
        self.by = BY
        self.i = 0

    def tearDown(self):
        self.folder.cleanup()

    def next_id(self):
        self.i += 1
        return self.i

    def add(self, **kw):
        self.i += 1
        args = {
            "id": f"T-{self.i}",
            "level": "task",
            "fields": [
                "Words=「do it」",
                "Carrier=notes/plan.md",
                "Plan=none (no plan file)",
            ],
            "by": self.by,
            "now": self.now,
        }
        args.update(kw)
        return add(self.ledgers, self.body, **args)

    def texts(self, ident=None):
        path = self.ledgers / "readings.jsonl"
        return [e for e in entries(path) if ident is None or e.get("entry") == ident]


class Add(Base):
    def test_adding_an_item_writes_a_version_a_reading_and_the_body(self):
        made = self.add(id="T-1", reading="ship the change")
        self.assertEqual((made["id"], made["version"], made["action"]), ("T-1", 1, "create"))
        self.assertEqual(made["fields"]["Carrier"], "notes/plan.md")
        self.assertEqual(load(self.ledgers)["T-1"], made)
        self.assertEqual(
            [(e["entry"], e["version"], e["text"]) for e in self.texts("T-1")],
            [("T-1", 1, "ship the change")],
        )
        parsed = parse_body(self.body.read_text(encoding="utf-8"))
        self.assertEqual(
            [(i.id, i.level, i.state, i.reading) for i in parsed],
            [("T-1", "task", "active", "ship the change")],
        )
        declared = json.loads((self.ledgers / "declared.json").read_text(encoding="utf-8"))
        current = "sha256:" + __import__("hashlib").sha256(self.body.read_bytes()).hexdigest()
        self.assertEqual(declared["body"], current)

    def test_a_bad_identifier_level_state_or_field_is_refused(self):
        cases = [
            {"id": "bad id"},
            {"id": "t-1"},
            {"level": "wish"},
            {"state": "maybe"},
            {
                "fields": [
                    "Words=「x」",
                    "Words=「y」",
                    "Carrier=x",
                    "Plan=notes/plan.md",
                ]
            },
            {"fields": ["Words=", "Carrier=x", "Plan=notes/plan.md"]},
            {"fields": ["Reading=x", "Words=「x」", "Carrier=x", "Plan=notes/plan.md"]},
            {"fields": ["Words=line\nbreak", "Carrier=x", "Plan=notes/plan.md"]},
        ]
        for bad in cases:
            with self.subTest(bad=bad):
                before = self.body.read_bytes()
                with self.assertRaises(ItemFault):
                    self.add(**bad)
                self.assertEqual(load(self.ledgers), {})
                self.assertEqual(self.body.read_bytes(), before)

    def test_a_used_identifier_is_refused(self):
        self.add(id="T-1")
        with self.assertRaises(ItemFault) as raised:
            self.add(id="T-1")
        self.assertIn("T-1", str(raised.exception))

    def test_a_missing_required_field_or_plan_defect_is_refused(self):
        with self.assertRaises(ItemFault) as raised:
            self.add(fields=["Words=「x」"])
        self.assertIn("lacks Carrier", str(raised.exception))
        with self.assertRaises(ItemFault) as raised:
            self.add(fields=["Words=「x」", "Carrier=x", "Plan=notes/plan.md"])
        self.assertIn("Plan", str(raised.exception))
        self.assertEqual(load(self.ledgers), {})

    def test_a_recorded_writer_or_the_person(self):
        made = self.add(by={"agent": "claude-code", "session": "s1"})
        self.assertEqual(made["by"], {"agent": "claude-code", "session": "s1"})


class Change(Base):
    def test_change_writes_the_next_version_with_its_earlier_one_kept(self):
        self.add(id="T-1")
        made = change(
            self.ledgers,
            self.body,
            id="T-1",
            level="constraint",
            fields=["Held by=the guide"],
            by=self.by,
            now=NOW,
        )
        self.assertEqual((made["version"], made["level"]), (2, "constraint"))
        self.assertEqual(made["fields"]["Held by"], "the guide")
        self.assertEqual(made["fields"]["Carrier"], "notes/plan.md")
        self.assertEqual(len([e for e in entries(ledger_path(self.ledgers))]), 2)

    def test_change_refusals_write_nothing(self):
        self.add(id="T-1")
        before = self.body.read_bytes()
        cases = [
            {"id": "T-9"},
            {"id": "T-1"},
            {"id": "T-1", "level": "wish"},
            {"id": "T-1", "fields": ["Reading=x"]},
            {"id": "T-1", "fields": ["State=done"]},
            {"id": "T-1", "fields": ["Plan="]},
            {"id": "T-1", "fields": ["Words=「do it」"]},
        ]
        for bad in cases:
            with self.subTest(bad=bad):
                with self.assertRaises(ItemFault):
                    change(self.ledgers, self.body, by=self.by, now=NOW, **bad)
                self.assertEqual(self.body.read_bytes(), before)

    def test_change_needs_a_field_the_level_requires(self):
        self.add(id="T-1")
        with self.assertRaises(ItemFault):
            change(
                self.ledgers,
                self.body,
                id="T-1",
                level="constraint",
                by=self.by,
                now=NOW,
            )


class Read(Base):
    def test_read_appends_a_version_and_rewrites_the_body(self):
        self.add(id="T-1", reading="first")
        result = read(self.ledgers, self.body, id="T-1", text="second", by=self.by, now=NOW)
        self.assertEqual(result["version"], 2)
        self.assertEqual(
            [(e["version"], e["text"]) for e in self.texts("T-1")],
            [(1, "first"), (2, "second")],
        )
        self.assertEqual(len(list(entries(ledger_path(self.ledgers)))), 1)
        item = parse_body(self.body.read_text(encoding="utf-8"))[0]
        self.assertEqual(item.reading, "second")

    def test_read_refuses_unchanged_empty_or_missing(self):
        self.add(id="T-1", reading="first")
        for bad in (
            {"id": "T-1", "text": "first"},
            {"id": "T-1", "text": "  "},
            {"id": "T-9", "text": "x"},
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ItemFault):
                    read(self.ledgers, self.body, by=self.by, now=NOW, **bad)


class StateAndWithdraw(Base):
    def test_state_and_withdraw(self):
        self.add(id="T-1")
        made = set_state(self.ledgers, self.body, id="T-1", state="done", by=self.by, now=NOW)
        self.assertEqual((made["version"], made["state"], made["action"]), (2, "done", "state"))
        out = withdraw(self.ledgers, self.body, id="T-1", by=self.by, now=NOW)
        self.assertEqual(
            (out["version"], out["state"], out["action"]), (3, "withdrawn", "withdraw")
        )
        self.assertEqual(parse_body(self.body.read_text(encoding="utf-8"))[0].state, "withdrawn")

    def test_state_refuses_withdrawn_and_unchanged(self):
        self.add(id="T-1")
        for bad in ({"state": "active"}, {"state": "withdrawn"}, {"state": "maybe"}):
            with self.subTest(bad=bad):
                with self.assertRaises(ItemFault):
                    set_state(self.ledgers, self.body, id="T-1", by=self.by, now=NOW, **bad)

    def test_reactivating_an_item_needs_required_fields(self):
        self.add(id="T-1")
        set_state(self.ledgers, self.body, id="T-1", state="done", by=self.by, now=NOW)
        change(self.ledgers, self.body, id="T-1", level="constraint", by=self.by, now=NOW)
        with self.assertRaises(ItemFault):
            set_state(self.ledgers, self.body, id="T-1", state="active", by=self.by, now=NOW)

    def test_withdraw_refuses_missing_and_withdrawn(self):
        self.add(id="T-1")
        withdraw(self.ledgers, self.body, id="T-1", by=self.by, now=NOW)
        for bad in ("T-1", "T-9"):
            with self.assertRaises(ItemFault):
                withdraw(self.ledgers, self.body, id=bad, by=self.by, now=NOW)


class Split(Base):
    def test_split_writes_children_and_replaces_the_parent_in_one_append(self):
        self.add(id="T-1", reading="both")
        lines = len(list(entries(ledger_path(self.ledgers))))
        made = split(self.ledgers, self.body, id="T-1", into=["T-2", "T-3"], by=self.by, now=NOW)
        self.assertEqual(
            [(m["id"], m["version"], m["action"]) for m in made],
            [("T-2", 1, "split"), ("T-3", 1, "split"), ("T-1", 2, "split")],
        )
        items = load(self.ledgers)
        self.assertEqual(items["T-1"]["state"], "replaced")
        self.assertEqual(items["T-2"]["fields"], items["T-1"]["fields"])
        self.assertEqual(items["T-2"]["level"], "task")
        self.assertEqual(len(list(entries(ledger_path(self.ledgers)))), lines + 3)
        self.assertEqual(self.texts("T-2"), [])

    def test_split_refusals_write_nothing(self):
        self.add(id="T-1")
        for bad in (
            {"id": "T-9", "into": ["T-2", "T-3"]},
            {"id": "T-1", "into": ["T-2"]},
            {"id": "T-1", "into": ["T-2", "T-2"]},
            {"id": "T-1", "into": ["T-2", "bad id"]},
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ItemFault):
                    split(self.ledgers, self.body, by=self.by, now=NOW, **bad)
        self.assertEqual(list(load(self.ledgers)), ["T-1"])


class HandEdit(Base):
    def test_a_hand_edit_stops_the_next_command_and_names_the_line(self):
        self.add(id="T-1")
        edited = self.body.read_text(encoding="utf-8").replace("「do it」", "「change it」")
        self.body.write_text(edited, encoding="utf-8")
        lines = len(list(entries(ledger_path(self.ledgers))))
        with self.assertRaises(ItemFault) as raised:
            self.add(id="T-2")
        self.assertIn("line", str(raised.exception))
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

    def test_a_missing_body_stops_the_next_command(self):
        self.add(id="T-1")
        self.body.unlink()
        with self.assertRaises(ItemFault) as raised:
            self.add(id="T-2")
        self.assertIn("missing", str(raised.exception))
        self.assertFalse(self.body.exists())


class Adopt(Base):
    def setUp(self):
        super().setUp()
        ledger_path(self.ledgers).unlink()  # adopt only takes a record without an items ledger

    def test_adopt_imports_the_body_once(self):
        self.body.write_text(BODY, encoding="utf-8")
        original = self.body.read_bytes()
        count = adopt(self.ledgers, self.body, NOW)
        self.assertEqual(count, 2)
        items = load(self.ledgers)
        self.assertEqual(list(items), ["G-1", "T-1"])
        self.assertEqual(items["G-1"]["version"], 1)
        self.assertEqual(items["G-1"]["by"], {"rule": "import", "version": 1})
        self.assertEqual(
            items["G-1"]["fields"]["Words"], "「keep my words in front of the agent」."
        )
        self.assertNotIn("Reading", items["G-1"]["fields"])
        self.assertEqual(
            [(e["entry"], e["version"], e["text"]) for e in self.texts()],
            [
                ("G-1", 1, "every instruction stays in front of the agent."),
                ("T-1", 1, "ship the change."),
            ],
        )
        kept = original_path(self.ledgers)
        self.assertEqual(kept.read_bytes(), original)
        self.assertEqual(os.stat(kept).st_mode & 0o222, 0)
        self.assertNotEqual(self.body.read_bytes(), original)
        self.assertEqual(
            [i.id for i in parse_body(self.body.read_text(encoding="utf-8"))],
            ["G-1", "T-1"],
        )
        with self.assertRaises(ItemFault):
            adopt(self.ledgers, self.body, NOW)

    def test_adopt_refuses_a_body_the_grammar_does_not_know(self):
        self.body.write_text("### G-1 · goal · maybe\n", encoding="utf-8")
        with self.assertRaises(BodyFault):
            adopt(self.ledgers, self.body, NOW)
        self.assertFalse(ledger_path(self.ledgers).exists())
        self.assertFalse(original_path(self.ledgers).exists())

    def test_missing_ledger_commands_fault(self):
        with self.assertRaises(ItemFault) as raised:
            self.add(id="T-1")
        self.assertIn("import", str(raised.exception))


class Cli(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.ledgers = self.home / "records" / "invented"
        self.ledgers.mkdir(parents=True)
        self.body = root / "record.md"
        self.body.write_text(render({}, {}), encoding="utf-8")
        ledger_path(self.ledgers).write_text("", encoding="utf-8")
        declared = {"body": "sha256:" + hashlib.sha256(self.body.read_bytes()).hexdigest()}
        (self.ledgers / "declared.json").write_text(json.dumps(declared), encoding="utf-8")
        inside = root / "work"
        inside.mkdir()
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{inside}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )

    def run_cli(self, *arguments):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(out),
        ):
            code = main(list(arguments))
        return code, out.getvalue()

    def add_args(self, ident="G-1", *extra):
        return (
            "item",
            "add",
            "--record",
            "invented",
            "--id",
            ident,
            "--level",
            "goal",
            "--field",
            "Words=「keep it」",
            "--field",
            "Carrier=notes/plan.md",
            "--field",
            "Plan=none (no plan file)",
            *extra,
        )

    def test_item_add_and_read_through_the_cli(self):
        code, out = self.run_cli(*self.add_args("G-1", "--reading", "every word stays"))
        self.assertEqual((code, out), (0, "symphron item add: ok\nitem  G-1 v1 create (active)\n"))
        stored = list(load(self.ledgers).values())
        self.assertEqual(stored[0]["by"], {"person": True})
        self.assertIn("- Reading: every word stays", self.body.read_text(encoding="utf-8"))
        code, out = self.run_cli(
            "item",
            "read",
            "--record",
            "invented",
            "--id",
            "G-1",
            "--text",
            "a shorter reading",
        )
        self.assertEqual((code, out), (0, "symphron item read: ok\nG-1 reading v2\n"))
        self.assertIn("- Reading: a shorter reading", self.body.read_text(encoding="utf-8"))
        self.assertEqual([e["version"] for e in entries(self.ledgers / "readings.jsonl")], [1, 2])

    def test_item_command_refusal_exits_one_and_writes_nothing(self):
        self.assertEqual(self.run_cli(*self.add_args("G-1"))[0], 0)
        before = self.body.read_text(encoding="utf-8")
        lines = len(list(entries(ledger_path(self.ledgers))))
        code, out = self.run_cli(*self.add_args("G-1"))
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("symphron item add: refused\n"), out)
        self.assertIn("item G-1 already exists", out)
        self.assertEqual(len(list(entries(ledger_path(self.ledgers)))), lines)
        self.assertEqual(self.body.read_text(encoding="utf-8"), before)

    def test_item_writer_flags_need_both_or_neither(self):
        code, out = self.run_cli(
            *self.add_args("G-1", "--agent", "claude-code", "--session", "s-1")
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            load(self.ledgers)["G-1"]["by"], {"agent": "claude-code", "session": "s-1"}
        )
        code, out = self.run_cli(*self.add_args("G-2", "--agent", "claude-code"))
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("symphron item add: refused\n"), out)
        self.assertIn("give both --agent and --session, or neither", out)

    def test_record_import_and_render(self):
        ledger_path(self.ledgers).unlink()
        self.body.write_text(BODY, encoding="utf-8")
        code, out = self.run_cli("record", "import", "--record", "invented")
        self.assertEqual(
            (code, out), (0, "symphron record import: ok\nimported 2 items into invented\n")
        )
        self.assertEqual(list(load(self.ledgers)), ["G-1", "T-1"])
        self.assertTrue(original_path(self.ledgers).exists())
        self.assertTrue(self.body.read_text(encoding="utf-8").startswith("<!-- Generated"))
        code, out = self.run_cli("record", "import", "--record", "invented")
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("symphron record import: refused\n"), out)
        self.assertIn("already exists", out)
        generated = self.body.read_text(encoding="utf-8")
        self.body.write_text(
            generated.replace("「keep my words", "「other words"), encoding="utf-8"
        )
        code, out = self.run_cli("record", "render", "--record", "invented")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("symphron record render: ok\n"), out)
        self.assertEqual(self.body.read_text(encoding="utf-8"), generated)
        (kept,) = self.ledgers.glob("body.replaced-*.md")
        self.assertIn("「other words", kept.read_text(encoding="utf-8"))
        self.assertIn(f"kept the body it replaced at {kept}", out)

    def test_record_import_and_item_commands_refuse_an_unknown_record(self):
        ledger_path(self.ledgers).unlink()
        code, out = self.run_cli("record", "import", "--record", "absent")
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("symphron record import: refused\n"), out)
        self.assertIn("no record named absent", out)
        code, out = self.run_cli(
            "item", "add", "--record", "absent", "--id", "G-1", "--level", "goal"
        )
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("symphron item add: refused\n"), out)
        self.assertIn("no record named absent", out)

    def test_usage_lines_name_the_item_commands_and_record_import_and_render(self):
        code, out = self.run_cli("item")
        self.assertEqual(code, 2)
        self.assertIn("symphron item add --record NAME", out)
        for command in ("change", "read", "state", "withdraw", "split"):
            self.assertIn(f"symphron item {command} --record NAME", out)
        code, out = self.run_cli("record")
        self.assertEqual(code, 2)
        self.assertIn("record import --record NAME", out)
        self.assertIn("record render --record NAME", out)
        code, out = self.run_cli("unknown")
        self.assertEqual(code, 2)
        self.assertIn("symphron item add --record NAME", out)
        self.assertIn("record import --record NAME", out)
