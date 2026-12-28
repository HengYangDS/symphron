"""Record-core edge cases the third audit found: entries of another kind, empty imports, a partial
destination mark, ordering, a backup's mode and status fields."""

import errno
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.record import (
    DestinationFault,
    ItemFault,
    Ledgers,
    add,
    adopt,
    append,
    destinations,
    load,
    word_key,
)

BODY = """### G-1 · goal · active

- Words: 「keep it」.
"""


def word(mid, text, *, timestamp="2026-12-19T08:00:00Z", session="s-1"):
    return {
        "kind": "words",
        "agent": "codex",
        "session": session,
        "message_id": mid,
        "timestamp": timestamp,
        "source": "own",
        "text": text,
        "sha256": "a" * 64,
        "redacted": 0,
    }


class OtherKindEntries(unittest.TestCase):
    def test_append_skips_another_kind_entry_in_the_stored_map(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "words.jsonl"
            append(path, [{"kind": "note", "text": "something else"}])
            added, present = append(path, [word("m-1", "hi")], key=word_key)
            self.assertEqual((added, present), (1, 0))

    def test_add_after_another_kind_entry_in_the_items_ledger(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            body = root / "record.md"
            body.write_text(BODY, encoding="utf-8")
            ledgers = Ledgers(root / "records" / "invented")
            adopt(ledgers, body, "2026-12-19T08:00:00Z")
            append(ledgers.items, [{"kind": "note", "text": "something else"}])
            made = add(
                ledgers,
                body,
                id="T-1",
                level="task",
                fields=["Words=「finish it」", "Carrier=notes/plan.md", "Plan=none (no plan file)"],
                by={"person": True},
                now="2026-12-19T08:00:00Z",
            )
            self.assertEqual(made["id"], "T-1")
            self.assertIn("T-1", load(ledgers))


class EmptyImport(unittest.TestCase):
    def test_importing_a_body_with_no_items_creates_the_items_ledger(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            body = root / "record.md"
            body.write_text("", encoding="utf-8")
            ledgers = Ledgers(root / "records" / "invented")
            self.assertEqual(adopt(ledgers, body, "2026-12-26T00:00:00Z"), 0)
            self.assertTrue(ledgers.items.exists())
            self.assertEqual(load(ledgers), {})

    def test_a_failed_first_append_leaves_nothing_to_block_a_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            body = root / "record.md"
            body.write_text(BODY, encoding="utf-8")
            ledgers = Ledgers(root / "records" / "invented")
            with mock.patch(
                "symphron.record.item_write.transaction.append", side_effect=OSError("disk full")
            ):
                with self.assertRaises(OSError):
                    adopt(ledgers, body, "2026-12-26T00:00:00Z")
            self.assertFalse(ledgers.original.exists())
            self.assertFalse(ledgers.items.exists())
            self.assertEqual([p for p in root.iterdir() if p.name.startswith(".")], [])
            self.assertEqual(adopt(ledgers, body, "2026-12-26T00:00:00Z"), 1)

    def test_a_failure_after_the_body_was_replaced_puts_the_body_back(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            body = root / "record.md"
            body.write_text("Just prose, no items.\n", encoding="utf-8")
            ledgers = Ledgers(root / "records" / "invented")
            with mock.patch(
                "symphron.record.item_write.transaction.update_declared",
                side_effect=ItemFault("cannot write the note"),
            ):
                with self.assertRaises(ItemFault):
                    adopt(ledgers, body, "2026-12-26T00:00:00Z")
            self.assertEqual(body.read_text(encoding="utf-8"), "Just prose, no items.\n")
            self.assertFalse(ledgers.original.exists())
            self.assertFalse(ledgers.items.exists())
            self.assertEqual(adopt(ledgers, body, "2026-12-26T00:00:00Z"), 0)

    def test_the_backup_body_is_owner_only(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            body = root / "record.md"
            body.write_text(BODY, encoding="utf-8")
            ledgers = Ledgers(root / "records" / "invented")
            adopt(ledgers, body, "2026-12-26T00:00:00Z")
            self.assertEqual(ledgers.original.stat().st_mode & 0o777, 0o400)


class DestinationMark(unittest.TestCase):
    def test_a_partial_mark_is_a_fault_not_a_silent_old_count(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(Path(folder))
            append(ledgers.words, [word("m-1", "one")])
            ledgers.destination_mark.write_text('{"after":', encoding="utf-8")
            with self.assertRaises(DestinationFault):
                destinations.awaiting(ledgers)

    def test_marking_a_partial_mark_is_a_fault_and_leaves_it_as_it_was(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(Path(folder))
            append(ledgers.words, [word("m-1", "one")])
            ledgers.destination_mark.write_text('{"after":', encoding="utf-8")
            with self.assertRaises(DestinationFault):
                destinations.mark(ledgers)
            self.assertEqual(ledgers.destination_mark.read_text(encoding="utf-8"), '{"after":')

    def test_the_mark_is_written_whole_and_leaves_no_scratch_file(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(Path(folder))
            append(ledgers.words, [word("m-1", "one")])
            destinations.mark(ledgers)
            self.assertEqual(
                json.loads(ledgers.destination_mark.read_text(encoding="utf-8"))["after"], 1
            )
            self.assertEqual([p.name for p in Path(folder).iterdir() if p.name.startswith(".")], [])

    def test_a_mark_another_writer_made_first_leaves_no_scratch_file(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(Path(folder))
            append(ledgers.words, [word("m-1", "one")])

            def racing(src, dst):
                Path(dst).write_text('{"after": 0}\n', encoding="utf-8")
                raise FileExistsError(errno.EEXIST, "exists")

            with mock.patch("symphron.record.destinations.os.link", side_effect=racing):
                destinations.mark(ledgers)
            self.assertEqual([p.name for p in Path(folder).iterdir() if p.name.startswith(".")], [])

    def test_a_filesystem_without_links_still_gets_the_mark_whole(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(Path(folder))
            append(ledgers.words, [word("m-1", "one")])
            with mock.patch(
                "symphron.record.destinations.os.link",
                side_effect=OSError(errno.EPERM, "no hard links"),
            ):
                destinations.mark(ledgers)
            self.assertEqual(
                json.loads(ledgers.destination_mark.read_text(encoding="utf-8"))["after"], 1
            )
            self.assertEqual([p.name for p in Path(folder).iterdir() if p.name.startswith(".")], [])

    def test_the_no_link_fallback_creates_the_mark_exclusively(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(Path(folder))
            append(ledgers.words, [word("m-1", "one")])
            with (
                mock.patch(
                    "symphron.record.destinations.os.link",
                    side_effect=OSError(errno.EPERM, "no hard links"),
                ),
                mock.patch(
                    "symphron.record.destinations.os.replace",
                    side_effect=AssertionError("replace"),
                ),
            ):
                destinations.mark(ledgers)
            self.assertEqual(destinations.Mark(ledgers).read(), 1)

    def test_the_no_link_fallback_leaves_a_complete_mark(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(Path(folder))
            ledgers.destination_mark.write_text('{"after": 0}\n', encoding="utf-8")
            with mock.patch(
                "symphron.record.destinations.os.link",
                side_effect=OSError(errno.EPERM, "no hard links"),
            ):
                destinations.Mark(ledgers).write(5)
            self.assertEqual(destinations.Mark(ledgers).read(), 0)

    def test_an_empty_mark_from_an_interrupted_write_is_replaced_whole(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(Path(folder))
            append(ledgers.words, [word("m-1", "one")])
            ledgers.destination_mark.write_text("", encoding="utf-8")
            self.assertIsNone(destinations.Mark(ledgers).read())
            destinations.mark(ledgers)
            self.assertEqual(destinations.Mark(ledgers).read(), 1)

    def test_a_filesystem_without_links_replaces_an_empty_mark_whole(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(Path(folder))
            append(ledgers.words, [word("m-1", "one")])
            ledgers.destination_mark.write_text("", encoding="utf-8")
            with mock.patch(
                "symphron.record.destinations.os.link",
                side_effect=OSError(errno.EPERM, "no hard links"),
            ):
                destinations.mark(ledgers)
            self.assertEqual(
                json.loads(ledgers.destination_mark.read_text(encoding="utf-8"))["after"], 1
            )
            self.assertEqual([p.name for p in Path(folder).iterdir() if p.name.startswith(".")], [])

    def test_the_list_is_ordered_by_time_not_by_append_order(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(Path(folder))
            append(
                ledgers.words,
                [
                    word("m-new", "later", timestamp="2026-12-19T10:00:00Z"),
                    word("m-old", "earlier", timestamp="2026-12-19T09:00:00Z"),
                ],
            )
            listed = [
                found["message_id"]
                for found in destinations.listing(ledgers, "2026-12-26T00:00:00Z")
            ]
            self.assertEqual(listed, ["m-old", "m-new"])

    def test_an_empty_agent_or_session_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ledgers = Ledgers(root / "records" / "invented")
            body = root / "record.md"
            body.write_text(BODY, encoding="utf-8")
            adopt(ledgers, body, "2026-12-19T08:00:00Z")
            append(ledgers.words, [word("m-1", "one")])
            for agent, session in (("", "s-1"), ("claude-code", "")):
                with self.subTest(agent=agent, session=session):
                    with self.assertRaises(DestinationFault):
                        destinations.set_destination(
                            ledgers,
                            body,
                            message="m-1",
                            item="G-1",
                            none=None,
                            agent=agent,
                            session=session,
                            now="2026-12-26T00:00:00Z",
                        )


class ItemShowFault(unittest.TestCase):
    def test_a_ledger_that_cannot_be_read_still_prints_the_item(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home, body = Path(folder.name) / "home", Path(folder.name) / "record.md"
        home.mkdir()
        body.write_text(BODY, encoding="utf-8")
        ledgers = Ledgers(home / "records" / "invented")
        adopt(ledgers, body, "2031-01-02T03:00:00Z")
        (home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{body}"\nscope = ["{folder.name}"]\n'
            'until = "2099-12-31"\n',
            encoding="utf-8",
        )
        (ledgers / "words.jsonl").write_text("not a ledger row\n", encoding="utf-8")
        out = io.StringIO()
        with (
            mock.patch.dict("os.environ", {"SYMPHRON_HOME": str(home)}),
            redirect_stdout(out),
        ):
            code = main(["item", "show", "--record", "invented", "--id", "G-1"])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("How it stands cannot be told: ", out.getvalue())


if __name__ == "__main__":
    unittest.main()
