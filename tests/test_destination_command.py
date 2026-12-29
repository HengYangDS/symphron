"""The `symphron destination set` and `symphron destination list` commands; on invented records
only."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.record import Ledgers, adopt, append, entries, word_key

BODY = "### G-1 · goal · active\n\n- Words: 「keep it」.\n"


def word(mid, text, *, timestamp="2026-12-19T08:00:00.000Z"):
    return {
        "kind": "words",
        "message_id": mid,
        "sha256": f"hash-{mid}",
        "text": text,
        "agent": "codex",
        "session": "s-1",
        "timestamp": timestamp,
        "source": "own",
    }


class DestinationCommand(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.body = root / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        inside = root / "work"
        inside.mkdir()
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{inside}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        self.ledgers = Ledgers(self.home / "records" / "invented")
        adopt(self.ledgers, self.body, "2026-12-19T08:00:00Z")

    def run_cli(self, *arguments):
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(out),
        ):
            code = main(list(arguments))
        return code, out.getvalue()

    def add_words(self, *words):
        append(self.ledgers / "words.jsonl", list(words), key=word_key)

    def stored(self):
        path = self.ledgers.destinations
        return [
            {k: v for k, v in entry.items() if k != "at"}
            for entry in (entries(path) if path.exists() else [])
        ]

    def local(self, stamp):
        return datetime.fromisoformat(stamp).astimezone().isoformat(sep=" ")

    def test_a_failed_mark_after_the_append_says_the_destination_was_recorded(self):
        self.add_words(word("m-1", "把导出格式改成 CSV"))
        self.ledgers.destination_mark.write_text('{"after":', encoding="utf-8")
        code, out = self.run_cli(
            "destination",
            "set",
            "--record",
            "invented",
            "--message",
            "m-1",
            "--none",
            "acknowledgement",
            "--agent",
            "claude-code",
            "--session",
            "s-1",
        )
        self.assertEqual(code, 1)
        self.assertIn("the destination was recorded", out)
        self.assertEqual(len(self.stored()), 1)

    def test_set_records_an_item_destination(self):
        self.add_words(word("m-1", "把导出格式改成 CSV"))
        code, out = self.run_cli(
            "destination",
            "set",
            "--record",
            "invented",
            "--message",
            "m-1",
            "--item",
            "G-1",
            "--agent",
            "claude-code",
            "--session",
            "s-1",
        )
        self.assertEqual((code, out), (0, "symphron destination set: ok\nrecorded m-1 -> G-1\n"))
        self.assertEqual(
            self.stored(),
            [
                {
                    "kind": "destination",
                    "message_id": "m-1",
                    "sha256": "hash-m-1",
                    "to": {"item": "G-1"},
                    "by": {"agent": "claude-code", "session": "s-1"},
                }
            ],
        )

    def test_set_records_a_none_reason(self):
        self.add_words(word("m-1", "把导出格式改成 CSV"))
        code, out = self.run_cli(
            "destination",
            "set",
            "--record",
            "invented",
            "--message",
            "m-1",
            "--none",
            "question",
            "--agent",
            "claude-code",
            "--session",
            "s-1",
        )
        self.assertEqual(
            (code, out), (0, "symphron destination set: ok\nrecorded m-1 -> none:question\n")
        )
        self.assertEqual(self.stored()[0]["to"], {"none": "question"})

    def test_set_refuses_an_unknown_record_or_offender(self):
        self.add_words(word("m-1", "把导出格式改成 CSV"))
        code, out = self.run_cli(
            "destination",
            "set",
            "--record",
            "other",
            "--message",
            "m-1",
            "--item",
            "G-1",
            "--agent",
            "a",
            "--session",
            "s",
        )
        self.assertEqual(code, 1)
        self.assertIn("other", out)
        for flags, needle in (
            (("--message", "m-9", "--item", "G-1"), "m-9"),
            (("--message", "m-1", "--item", "G-9"), "G-9"),
            (("--message", "m-1", "--none", "unrelated"), "unrelated"),
        ):
            with self.subTest(flags=flags):
                code, out = self.run_cli(
                    "destination",
                    "set",
                    "--record",
                    "invented",
                    "--agent",
                    "a",
                    "--session",
                    "s",
                    *flags,
                )
                self.assertEqual(code, 1)
                self.assertTrue(out.startswith("symphron destination set: refused\n"), out)
                self.assertIn(needle, out)
        self.assertEqual(self.stored(), [])

    def test_set_refuses_an_item_destination_without_the_items_ledger(self):
        self.add_words(word("m-1", "把导出格式改成 CSV"))
        for suffix in ("", ".head"):
            (self.ledgers / f"items.jsonl{suffix}").unlink()
        code, out = self.run_cli(
            "destination",
            "set",
            "--record",
            "invented",
            "--message",
            "m-1",
            "--item",
            "G-1",
            "--agent",
            "claude-code",
            "--session",
            "s-1",
        )
        self.assertEqual(code, 1)
        self.assertIn("record import --record invented", out)
        self.assertEqual(self.stored(), [])

    def test_list_applies_the_rule_and_lists_the_rest_oldest_first(self):
        self.add_words(
            word("m-1", "继续", timestamp="2026-12-19T08:00:00.000Z"),
            word("m-2", "把导出格式改成 CSV", timestamp="2026-12-19T08:00:01.000Z"),
            word("m-3", " 继续推进 ", timestamp="2026-12-19T08:00:02.000Z"),
            word("m-4", "第二件事", timestamp="2026-12-19T08:00:03.000Z"),
        )
        code, out = self.run_cli("destination", "list", "--record", "invented")
        self.assertEqual(code, 0)
        self.assertEqual(
            out,
            "symphron destination list: ok\n"
            f"m-2  (codex, {self.local('2026-12-19T08:00:01.000Z')})\n"
            "     把导出格式改成 CSV\n"
            f"m-4  (codex, {self.local('2026-12-19T08:00:03.000Z')})\n"
            "     第二件事\n",
        )
        self.assertEqual(
            self.stored(),
            [
                {
                    "kind": "destination",
                    "message_id": mid,
                    "sha256": f"hash-{mid}",
                    "to": {"none": "acknowledgement"},
                    "by": {"rule": "acknowledgement", "version": 2},
                }
                for mid in ("m-1", "m-3")
            ],
        )

    def test_list_takes_a_limit_and_every_record_without_a_name(self):
        self.add_words(word("m-1", "第一件"), word("m-2", "第二件"))
        code, out = self.run_cli("destination", "list", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertEqual(
            out,
            "symphron destination list: ok\n"
            f"m-1  (codex, {self.local('2026-12-19T08:00:00.000Z')})\n"
            "     第一件\n",
        )
        code, out = self.run_cli("destination", "list", "--record", "other")
        self.assertEqual(code, 1)
        self.assertIn("other", out)
        code, out = self.run_cli("destination", "list", "--limit", "0")
        self.assertEqual(code, 2)
        self.assertIn("usage:", out)

    def test_a_configuration_fault_on_list_says_no_listing_was_produced(self):
        (self.home / "config.toml").write_text("not toml", encoding="utf-8")
        code, out = self.run_cli("destination", "list")
        self.assertEqual(code, 1)
        self.assertIn("no listing was produced", out)

    def expired(self):
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.home.parent / "work"}"]\nuntil = "2020-01-01"\n',
            encoding="utf-8",
        )

    def test_set_and_list_refuse_an_expired_record(self):
        self.add_words(word("m-1", "把导出格式改成 CSV"))
        self.expired()
        code, out = self.run_cli(
            "destination",
            "set",
            "--record",
            "invented",
            "--message",
            "m-1",
            "--item",
            "G-1",
            "--agent",
            "a",
            "--session",
            "s",
        )
        self.assertEqual(code, 1)
        self.assertIn("expired", out)
        code, out = self.run_cli("destination", "list", "--record", "invented")
        self.assertEqual(code, 1)
        self.assertIn("expired", out)
        self.assertFalse(self.ledgers.destinations.exists())
        self.assertFalse(self.ledgers.destination_mark.exists())

    def test_an_unknown_record_is_refused_as_the_item_command_refuses_it(self):
        code, out = self.run_cli("destination", "list", "--record", "absent")
        self.assertEqual(code, 1)
        other_code, other = self.run_cli("item", "list", "--record", "absent")
        self.assertEqual(other_code, 1)
        self.assertEqual(out.split("\n", 1)[1], other.split("\n", 1)[1])
        self.assertIn("no record named absent", out)

    def test_an_expired_record_is_refused_as_the_item_command_refuses_it(self):
        self.expired()
        code, out = self.run_cli("destination", "list", "--record", "invented")
        self.assertEqual(code, 1)
        other_code, other = self.run_cli("item", "list", "--record", "invented")
        self.assertEqual(other_code, 1)
        self.assertEqual(out.split("\n", 1)[1], other.split("\n", 1)[1])
        self.assertIn("record invented expired on 2020-01-01", out)

    def test_list_without_a_name_skips_an_expired_record(self):
        self.add_words(word("m-1", "还在这份记录里"))
        root = self.home.parent
        (root / "old").mkdir()
        (root / "current").mkdir()
        other_body = root / "other.md"
        other_body.write_text(BODY, encoding="utf-8")
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{root / "old"}"]\nuntil = "2020-01-01"\n'
            f'\n[[record]]\nname = "other"\nbody = "{other_body}"\n'
            f'scope = ["{root / "current"}"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        other_ledgers = self.home / "records" / "other"
        append(other_ledgers / "words.jsonl", [word("m-2", "在另一份里")], key=word_key)
        code, out = self.run_cli("destination", "list")
        self.assertEqual(code, 0, out)
        self.assertIn("在另一份里", out)
        self.assertNotIn("还在这份记录里", out)
        self.assertFalse(self.ledgers.destinations.exists())

    def test_set_refuses_an_item_destination_when_the_items_ledger_cannot_be_read(self):
        self.add_words(word("m-1", "把导出格式改成 CSV"))
        (self.ledgers / "items.jsonl").write_text("not a ledger line\n", encoding="utf-8")
        code, out = self.run_cli(
            "destination",
            "set",
            "--record",
            "invented",
            "--message",
            "m-1",
            "--item",
            "G-1",
            "--agent",
            "a",
            "--session",
            "s",
        )
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("symphron destination set: refused\n"), out)
        self.assertIn("items ledger cannot be read", out)
        self.assertEqual(self.stored(), [])

    def test_set_and_list_refuse_a_malformed_withdrawals_ledger(self):
        self.add_words(word("m-1", "把导出格式改成 CSV"))
        append(
            self.ledgers / "withdrawals.jsonl",
            [
                {
                    "kind": "withdrawal",
                    "ledger": "words",
                    "message_id": "m-1",
                    "at": "2031-01-01T00:00:00Z",
                    "by": {"agent": "a"},
                }
            ],
        )
        code, out = self.run_cli("destination", "list", "--record", "invented")
        self.assertEqual(code, 1, out)
        self.assertIn("refused", out)
        self.assertNotIn("Traceback", out)
        code, out = self.run_cli(
            "destination",
            "set",
            "--record",
            "invented",
            "--message",
            "m-1",
            "--none",
            "acknowledgement",
            "--agent",
            "claude-code",
            "--session",
            "s-1",
        )
        self.assertEqual(code, 1, out)
        self.assertIn("refused", out)
        self.assertNotIn("Traceback", out)

    def test_list_says_so_when_nothing_is_without_a_destination(self):
        self.add_words(word("m-1", "继续"))
        code, out = self.run_cli("destination", "list", "--record", "invented")
        self.assertEqual(
            (code, out), (0, "symphron destination list: ok\nno message is without a destination\n")
        )
