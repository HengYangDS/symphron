"""Twelfth audit: record fixes — a FIFO path, a bracketed path, sentence abbreviations, private
chats, the standing line, the not-selected wording, repeated reading versions and approval
markers."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_state import at

from symphron.record import Ledgers, StateFault, adopt, append, items, state, view

BODY = """# Invented record

### G-1 · goal · active

- Words: 「keep my words in front of the agent」.
- Applies to: src

### T-1 · task · active

- Words: 「finish the thing」.
- Applies to: docs
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name).resolve()
        (self.root / ".git").mkdir()
        self.ledgers = Ledgers(self.root / "records" / "invented")
        self.ledgers.folder.mkdir(parents=True)
        self.body = self.root / "record.md"
        self.import_body(BODY)

    def tearDown(self):
        self.folder.cleanup()

    def import_body(self, content):
        ledger = self.ledgers.items
        for path in (ledger, ledger.with_name(ledger.name + ".head"), self.ledgers.original):
            path.unlink(missing_ok=True)
        self.body.write_text(content, encoding="utf-8")
        adopt(self.ledgers, self.body, at(1))


class PathFixes(unittest.TestCase):
    def test_real_does_not_block_on_a_fifo(self):
        with tempfile.TemporaryDirectory() as folder:
            fifo = Path(folder) / "pipe"
            os.mkfifo(fifo)
            src = Path(__file__).resolve().parents[1] / "src"
            env = {**os.environ, "PYTHONPATH": str(src)}
            code = f"from symphron.record import paths; paths.real({str(fifo)!r})"
            done = subprocess.run([sys.executable, "-c", code], env=env, timeout=10)
            self.assertEqual(done.returncode, 0)

    def test_a_bracketed_path_with_inner_parentheses_is_kept_whole(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            self.assertEqual(
                view._prompt_paths("(src/app/(main)/page.tsx)", root),
                [root / "src/app/(main)/page.tsx"],
            )


class Sentences(unittest.TestCase):
    def test_an_abbreviation_does_not_end_the_sentence(self):
        self.assertEqual(
            view._sentence("Dr. Smith said no. Then yes.", 110), "Dr. Smith said no. […]"
        )
        self.assertEqual(
            view._sentence("Use e.g. Notes.md for it. Then more.", 110),
            "Use e.g. Notes.md for it. […]",
        )
        self.assertEqual(view._sentence("Wait... Next sentence.", 110), "Wait... […]")


class PrivateChat(Base):
    def test_a_private_chat_shows_scoped_items_and_absolute_prompt_paths(self):
        read = view.read_record(self.body, self.ledgers, cwd=None, prompt=None)
        self.assertEqual(sorted(item.id for item in read.shown), ["G-1", "T-1"])
        prompt = f"read {self.root / 'src' / 'app.py'}"
        read = view.read_record(self.body, self.ledgers, cwd=None, prompt=prompt)
        self.assertEqual([item.id for item in read.shown], ["G-1"])


class Standing(Base):
    def test_a_note_row_in_the_words_ledger_does_not_crash_standing(self):
        self.import_body("# Invented record\n\n### G-1 · goal · active\n\n- Words: 「hi」.\n")
        append(self.ledgers.words, [{"kind": "note", "source": "own"}])
        read = view.read_record(self.body, self.ledgers)
        self.assertTrue(read.standing(read.in_force[0]))


class Readings(unittest.TestCase):
    def test_a_repeated_version_is_refused(self):
        rows = [
            {"kind": "reading", "entry": "G-1", "version": 1, "text": "a"},
            {"kind": "reading", "entry": "G-1", "version": 1, "text": "a"},
        ]
        with self.assertRaises(items.ItemFault):
            items.latest_readings(rows)


class ApprovalFields(Base):
    def test_an_approval_marker_naming_another_version_is_refused(self):
        body = "# Invented record\n\n### D-1 · decision · active\n\n- Words: 「keep it」.\n"
        self.import_body(body)
        append(
            self.ledgers.questions,
            [
                {
                    "kind": "question",
                    "agent": "claude-code",
                    "session": "s",
                    "message_id": "q-1",
                    "timestamp": at(2),
                    "position": 0,
                    "text": "Approve [A:D-2 v1]?",
                    "sha256": "x",
                    "entry": "D-1",
                    "version": 1,
                }
            ],
        )
        with self.assertRaises(StateFault):
            state.compute(self.ledgers)
