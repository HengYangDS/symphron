"""View and delivery edge cases the fourth audit found."""

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from local_zone import local_zone
from test_state import AGENT, SESSION, at, said

from symphron.delivery import destination_section, handle, session_state
from symphron.extraction import UnknownFormat, hermes_directory, turn_ended
from symphron.record import (
    Ledgers,
    adopt,
    append,
    changes,
    destinations,
    held_items,
    project,
    read,
    read_record,
    view,
    withdraw_entry,
    word_key,
)

BODY = """### G-1 · goal · active

- Words: 「keep my words in front of the agent」.
- Reading: keep the words in front of the agent.

### T-1 · task · active

- Words: 「finish the thing」.
- Reading: the thing is finished.
- Relations: serves G-1
"""

BOLD_BODY = """### G-1 · goal · active

- Words: 「keep it」.
- Carrier:notes.md
- Plan: notes.md

### T-1 · task · active

- Words: 「finish it」.
- **Carrier** — notes.md
- **Plan（owner）** — notes.md
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        (self.root / ".git").mkdir()
        self.ledgers = Ledgers(self.root / "records" / "invented")
        self.body = self.root / "record.md"

    def write(self, text=BODY):
        self.body.write_text(text, encoding="utf-8")
        adopt(self.ledgers, self.body, at(0))


class WithdrawalLive(Base):
    def test_read_record_reads_withdrawals_once_for_agreement_and_quotes(self):
        from symphron.record import withdrawals

        self.write()
        append(
            self.ledgers.words,
            [said("keep my words in front of the agent", 0, "r-1")],
            key=word_key,
        )
        withdraw_entry(self.ledgers, "words", "r-1", by={"person": True}, now=at(2))
        with mock.patch.object(withdrawals, "withdrawn", wraps=withdrawals.withdrawn) as read:
            read_record(self.body, self.ledgers)
        self.assertEqual(read.call_count, 1)

    def test_section_lists_a_word_stored_after_a_withdrawal(self):
        self.write()
        append(
            self.ledgers.words,
            [said("first", 0, "r-1"), said("second", 1, "r-2")],
            key=word_key,
        )
        destinations.mark(self.ledgers)
        withdraw_entry(self.ledgers, "words", "r-1", by={"person": True}, now=at(9))
        append(self.ledgers.words, [said("third", 2, "r-3")], key=word_key)
        read = read_record(self.body, self.ledgers)
        self.assertEqual([index for index, _ in read.indexed], [1, 2])
        lines, _known = destination_section.section(
            self.ledgers,
            "invented",
            agent=AGENT,
            session=SESSION,
            indexed=read.indexed,
        )
        self.assertTrue(any("r-3" in line for line in lines), lines)


class StandingOrder(Base):
    def test_times_are_ordered_as_moments_not_as_text(self):
        self.write()
        quote = "keep my words in front of the agent"
        append(
            self.ledgers / "words.jsonl",
            [
                said(quote, 0, "r-1") | {"timestamp": "2031-01-02T03:00:00.000Z"},
                said(quote, 0, "r-2")
                | {"timestamp": "2031-01-02T04:00:00+08:00", "message_id": "r-2"},
            ],
        )
        read = read_record(self.body, self.ledgers)
        with local_zone():
            standing = read.standing(read.in_force[0])
        self.assertIn("between 2031-01-02 01:45 and 2031-01-02 08:45", standing)


class NonTextSource(unittest.TestCase):
    def test_a_source_that_is_not_text_prints_nothing(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home = Path(folder.name) / "symphron"
        home.mkdir()
        start = {
            "hook_event_name": "SessionStart",
            "session_id": "s-1",
            "source": [],
            "cwd": str(Path(folder.name)),
        }
        self.assertIsNone(handle(start, home))
        prompt = {
            "hook_event_name": "UserPromptSubmit",
            "session_id": "s-1",
            "source": [],
            "prompt": "hello",
        }
        self.assertIsNone(handle(prompt, home))
        with mock.patch("symphron.delivery.session_state.forget") as forget:
            self.assertIsNone(handle(start, home))
        forget.assert_not_called()
        (home / "config.toml").write_text("[[record]\nname = 1\n", encoding="utf-8")
        self.assertIsNotNone(handle(start | {"source": "startup"}, home))


class Cwd(Base):
    def test_an_empty_or_unusable_cwd_is_no_directory(self):
        self.write(BODY + "\n### D-1 · decision · active\n\n- Words: 「先不换」.\n")
        for cwd in ("", "/tmp/a\x00b"):
            with self.subTest(cwd=cwd):
                result = project(self.body, self.ledgers, budget=4000, cwd=cwd)
                lines = [line for line in result.text.splitlines() if line.startswith("- ")]
                self.assertTrue(any("D-1" in line for line in lines), result.text)


class CutItem(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        (self.root / ".git").mkdir()
        self.ledgers = Ledgers(self.root / "records" / "invented")
        self.body = self.root / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        adopt(self.ledgers, self.body, at(0))

    def test_the_projection_names_the_items_it_kept_and_a_change_does_not_name_a_cut_one(
        self,
    ):
        found = read_record(self.body, self.ledgers)
        full = len(project(self.body, self.ledgers, budget=10**6, record=found).text)
        budget = next(
            b
            for b in range(full, 0, -1)
            if project(self.body, self.ledgers, budget=b, record=found).cut
        )
        shown = project(self.body, self.ledgers, budget=budget, record=found)
        self.assertEqual(shown.cut, 1)
        self.assertEqual(shown.shown, frozenset({"T-1"}))
        line = next(line for line in shown.text.splitlines() if line.startswith("- T-1"))
        self.assertNotIn("serves G-1", line)
        held = held_items(found)
        read(
            self.ledgers,
            self.body,
            id="T-1",
            text="the thing is delivered",
            by={"person": True},
            now=at(5),
        )
        after = read_record(self.body, self.ledgers)
        lines, _, _, _ = changes(after, held, beside=shown.shown)
        self.assertEqual(len(lines), 1)
        self.assertNotIn("serves G-1", lines[0])
        lines, _, _, _ = changes(after, held)
        self.assertIn("serves G-1", lines[0])


class UnknownShapes(Base):
    def test_a_colon_without_a_space_and_a_bold_label_are_read_as_fields(self):
        self.write(BOLD_BODY)
        values = {item.id: item.fields for item in view.parse_body(BOLD_BODY)}
        self.assertEqual(values["G-1"]["Carrier"], "notes.md")
        self.assertEqual(values["T-1"]["Carrier"], "notes.md")
        self.assertEqual(values["T-1"]["Plan"], "notes.md")


class PromptPaths(unittest.TestCase):
    def test_a_path_named_twice_is_one_path(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name).resolve()
        (root / ".git").mkdir()
        (root / "src").mkdir()
        paths = view._prompt_paths("src/app.py src/app.py (src/app.py) src/app.py", root)
        self.assertEqual(paths, [root / "src" / "app.py"])


class FailedStatus(unittest.TestCase):
    def test_a_failed_status_without_a_time_says_no_time(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        ledgers = Ledgers(Path(folder.name) / "ledgers")
        ledgers.folder.mkdir(parents=True)
        session_state.write_json(ledgers.status("s-1"), {"state": "failed", "error": "odd"})
        said, _ = session_state.trouble({"ledgers": ledgers}, "s-1", None, "2031-01-02T03:00:00Z")
        self.assertEqual(said, "Ledger update failed: odd.")


class HermesDirectory(unittest.TestCase):
    def test_a_directory_that_is_not_text_is_a_fault(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        store = Path(folder.name) / "state.db"
        db = sqlite3.connect(store)
        db.execute("CREATE TABLE sessions (id TEXT, cwd TEXT)")
        db.execute("INSERT INTO sessions (id, cwd) VALUES (?, ?)", ("s-1", b"/"))
        db.commit()
        db.close()
        with self.assertRaises(UnknownFormat):
            hermes_directory(store, "s-1", None)


class TranscriptNul(unittest.TestCase):
    def test_a_transcript_path_with_a_nul_is_an_unknown_end(self):
        self.assertIsNone(turn_ended("claude-code", Path("/tmp/a\x00b"), "2031-01-01T00:00:00Z"))


if __name__ == "__main__":
    unittest.main()
