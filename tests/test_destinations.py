"""Destinations: the ledger, the acknowledgement rule, the projection section and the command;
on invented words and records only."""

import fcntl
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from test_state import SESSION, Ledgers, at, said

from symphron.delivery import destination_section
from symphron.extraction import conventions
from symphron.record import Ledgers as RecordLedgers
from symphron.record import adopt, append, destinations, entries, word_key


class Conventions(unittest.TestCase):
    def test_destinations_table_and_no_judge(self):
        rules = conventions()
        self.assertEqual(
            rules["destinations"],
            {
                "reasons": ["acknowledgement", "question", "answer"],
                "rule_version": 2,
                "acknowledgement_words": [
                    "好",
                    "好的",
                    "嗯",
                    "对",
                    "是",
                    "是的",
                    "同意",
                    "可以",
                    "继续",
                    "继续推进",
                    "继续做",
                    "继续做下一件",
                    "ok",
                    "okay",
                    "yes",
                ],
                "acknowledgement_max_length": 8,
                "projection_limit": 5,
                "excerpt_limit": 60,
            },
        )
        self.assertNotIn("judge", rules)


NOW = "2026-12-19T08:00:00Z"
BODY = "### G-1 · goal · active\n\n- Words: 「keep it」.\n"


def word(
    mid,
    text,
    *,
    source="own",
    control=None,
    sha=None,
    agent="codex",
    session="s-1",
    timestamp="2026-12-19T08:00:00.000Z",
):
    entry = {
        "kind": "words",
        "message_id": mid,
        "sha256": sha or f"hash-{mid}",
        "text": text,
        "agent": agent,
        "session": session,
        "timestamp": timestamp,
        "source": source,
    }
    if control is not None:
        entry["control"] = control
    return entry


class DestinationLedger(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.ledgers = RecordLedgers(Path(self.folder.name) / "ledgers")
        self.ledgers.folder.mkdir()
        self.body = Path(self.folder.name) / "body.md"
        self.body.write_text(BODY, encoding="utf-8")
        adopt(self.ledgers, self.body, NOW)

    def add_words(self, *words, key=word_key):
        append(self.ledgers / "words.jsonl", list(words), key=key)

    def stored(self):
        path = self.ledgers.destinations
        return list(entries(path)) if path.exists() else []

    def set(self, message, **kw):
        options = {"item": None, "none": None, "agent": "codex", "session": "s-1"} | kw
        return destinations.set_destination(self.ledgers, message=message, now=NOW, **options)

    def test_rule_entry_shape_and_version(self):

        self.assertEqual(destinations.decided(" 继续 "), "acknowledgement")
        self.assertEqual(destinations.decided("OK"), "acknowledgement")
        self.assertEqual(destinations.decided("好。"), "acknowledgement")
        self.assertEqual(destinations.decided("继续推进。"), "acknowledgement")
        self.assertEqual(destinations.decided("OK!"), "acknowledgement")
        self.assertEqual(destinations.decided("继。续"), "acknowledgement")
        self.assertEqual(destinations.decided("。"), None)
        self.assertEqual(destinations.decided("继续做下一件"), "acknowledgement")
        self.assertEqual(destinations.decided("继续推进吧"), None)
        self.assertEqual(destinations.decided(7), None)
        self.add_words(word("m-1", " 继续 "))
        self.assertEqual(destinations.applied(self.ledgers, NOW), 1)
        self.assertEqual(
            self.stored(),
            [
                {
                    "kind": "destination",
                    "message_id": "m-1",
                    "sha256": "hash-m-1",
                    "to": {"none": "acknowledgement"},
                    "by": {"rule": "acknowledgement", "version": 2},
                    "at": NOW,
                }
            ],
        )

    def test_rule_leaves_other_texts_and_destined_messages(self):

        self.add_words(word("m-1", "继续做深度复盘"), word("m-2", "继续"))
        entry = self.set("m-2", item="G-1")
        self.assertEqual(destinations.applied(self.ledgers, NOW), 0)
        self.assertEqual(self.stored(), [entry])

    def test_applied_reads_the_words_ledger_under_the_destinations_lock(self):
        self.add_words(word("m-1", "继续"))
        held = []
        bounded = destinations.entries

        def spy(path):
            if path == self.ledgers.words:
                descriptor = os.open(self.ledgers.destinations, os.O_RDWR | os.O_CREAT, 0o600)
                try:
                    try:
                        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        held.append(False)
                    except BlockingIOError:
                        held.append(True)
                finally:
                    os.close(descriptor)
            yield from bounded(path)

        with mock.patch.object(destinations, "entries", side_effect=spy):
            self.assertEqual(destinations.applied(self.ledgers, NOW), 1)
        self.assertEqual(held, [True])

    def test_applied_uses_the_given_words_snapshot(self):
        self.add_words(word("m-1", "继续"))
        with mock.patch.object(destinations, "entries", side_effect=AssertionError("read")):
            self.assertEqual(
                destinations.applied(self.ledgers, NOW, words=[word("m-1", "继续")]), 1
            )
        self.assertEqual([entry["message_id"] for entry in self.stored()], ["m-1"])

    def test_latest_wins_and_history_stays(self):

        self.add_words(word("m-1", "继续"))
        first = self.set("m-1", none="question")
        second = self.set("m-1", item="G-1")
        self.assertEqual(self.stored(), [first, second])
        append(
            self.ledgers.destinations,
            [{"message_id": 1}, {"kind": "other"}],
        )
        self.assertEqual(
            destinations.latest(list(entries(self.ledgers.destinations))),
            {("m-1", "hash-m-1"): second},
        )

    def test_latest_skips_an_entry_that_is_not_a_destination(self):
        self.add_words(word("m-1", "继续"))
        append(
            self.ledgers.destinations,
            [{"kind": "other", "message_id": "m-1", "sha256": "hash-m-1"}],
        )
        self.assertEqual(destinations.latest(entries(self.ledgers.destinations)), {})
        self.assertEqual(destinations.undestined(self.ledgers), [(0, word("m-1", "继续"))])

    def test_own_typed_predicate(self):

        own = word("m-1", "继续")
        self.add_words(
            own,
            word("m-2", "好", source="relayed"),
            word("m-3", "是的", control="answer"),
        )
        self.assertEqual(destinations.needs_destination(own), True)
        self.assertEqual(destinations.needs_destination(word("m-2", "好", source="relayed")), False)
        self.assertEqual(
            destinations.needs_destination(word("m-3", "是的", control="answer")), False
        )
        self.assertEqual(destinations.undestined(self.ledgers), [(0, own)])
        self.assertEqual(
            destinations.counts(self.ledgers),
            {"destined": 0, "undestined": 1, "rule": 0},
        )

    def test_mark_is_written_once(self):
        import json

        self.add_words(word("m-1", "继续"))
        destinations.mark(self.ledgers)
        destinations.mark(self.ledgers)
        self.assertEqual(
            json.loads(self.ledgers.destination_mark.read_text(encoding="utf-8")),
            {"after": 1},
        )
        fresh = word("m-2", "好")
        self.add_words(fresh)
        self.assertEqual(destinations.awaiting(self.ledgers), ([fresh], 1))

    def test_without_a_mark_every_undestined_word_is_older(self):

        self.add_words(word("m-1", "继续"), word("m-2", "好"))
        self.assertEqual(destinations.awaiting(self.ledgers), ([], 2))

    def test_counts(self):

        self.add_words(word("m-1", "继续"), word("m-2", "把导出改成 CSV"))
        self.assertEqual(destinations.applied(self.ledgers, NOW), 1)
        self.assertEqual(
            destinations.counts(self.ledgers),
            {"destined": 1, "undestined": 1, "rule": 1},
        )

    def test_one_message_stored_twice_counts_once(self):

        self.add_words(word("m-1", "继续"), word("m-1", "继续"), key=None)
        self.assertEqual(destinations.undestined(self.ledgers), [(0, word("m-1", "继续"))])

    def test_set_destination_item_and_none(self):
        self.add_words(word("m-1", "继续"), word("m-2", "做个事"))
        first = self.set("m-1", item="G-1")
        second = self.set("m-2", none="question", session="s-2")
        self.assertEqual(
            first,
            {
                "kind": "destination",
                "message_id": "m-1",
                "sha256": "hash-m-1",
                "to": {"item": "G-1"},
                "by": {"agent": "codex", "session": "s-1"},
                "at": NOW,
            },
        )
        self.assertEqual(second["to"], {"none": "question"})
        self.assertEqual(second["by"], {"agent": "codex", "session": "s-2"})
        self.assertEqual(self.stored(), [first, second])

    def refused(self, message, **kw):
        before = self.stored()
        with self.assertRaises(destinations.DestinationFault) as caught:
            self.set(message, **kw)
        self.assertEqual(self.stored(), before)
        return str(caught.exception)

    def test_refuses_an_unknown_message(self):
        self.add_words(word("m-1", "继续"))
        self.assertIn("m-9", self.refused("m-9", item="G-1"))

    def test_refuses_a_message_that_is_not_own_typed(self):
        self.add_words(word("m-1", "是的", control="answer"))
        error = self.refused("m-1", item="G-1")
        self.assertIn("m-1", error)
        self.assertIn("own typed", error)

    def test_refuses_a_message_with_more_than_one_text(self):
        self.add_words(
            word("m-1", "甲", sha="h1", timestamp="2026-12-19T08:00:00.000Z"),
            word("m-1", "乙", sha="h2", timestamp="2026-12-19T08:00:01.000Z"),
        )
        error = self.refused("m-1", item="G-1")
        self.assertIn("m-1", error)
        self.assertIn("more than one text", error)

    def test_refuses_an_item_outside_the_body(self):
        self.add_words(word("m-1", "继续"))
        error = self.refused("m-1", item="G-9")
        self.assertIn("G-9", error)

    def test_refuses_an_item_destination_without_the_items_ledger(self):
        self.add_words(word("m-1", "继续"))
        for suffix in ("", ".head"):
            (self.ledgers / f"items.jsonl{suffix}").unlink()
        error = self.refused("m-1", item="G-1")
        self.assertIn("record import --record ledgers", error)

    def test_refuses_a_reason_outside_the_conventions(self):
        self.add_words(word("m-1", "继续"))
        error = self.refused("m-1", none="unrelated")
        self.assertIn("unrelated", error)
        self.assertIn("acknowledgement", error)

    def test_refuses_both_or_neither_destination(self):
        self.add_words(word("m-1", "继续"))
        self.assertIn("exactly one", self.refused("m-1"))
        self.assertIn("exactly one", self.refused("m-1", item="G-1", none="question"))

    def test_section_excerpt_is_cut_and_a_missing_text_is_empty(self):
        destinations.mark(self.ledgers)
        long = word("m-1", "word " * 20, timestamp="2026-12-19T08:00:00.000Z")
        bare = word("m-2", "", timestamp="2026-12-19T08:00:01.000Z")
        del bare["text"]
        self.add_words(long, bare)
        local = [
            datetime.fromisoformat(f"2026-12-19T08:00:0{n}.000Z")
            .astimezone()
            .isoformat(sep=" ")[:16]
            for n in (0, 1)
        ]
        self.assertEqual(
            destination_section.section(
                self.ledgers, "main", agent="codex", session=long["session"]
            )[0][2:],
            [f"- m-1 {local[0]} {'word ' * 12} […]", f"- m-2 {local[1]} "],
        )

    def test_a_failed_append_leaves_no_mark(self):
        self.add_words(word("m-1", "继续"))
        with mock.patch.object(destinations, "append", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.set("m-1", item="G-1")
        self.assertFalse(self.ledgers.destination_mark.exists())
        self.assertEqual(self.stored(), [])

    def test_a_malformed_withdrawal_faults_destination_reads_as_destination_faults(self):
        self.add_words(word("m-1", "做个事"))
        append(self.ledgers.withdrawals, [{"kind": "withdrawal", "ledger": "words"}])
        with self.assertRaises(destinations.DestinationFault):
            self.set("m-1", item="G-1")
        with self.assertRaises(destinations.DestinationFault):
            destinations.listing(self.ledgers, NOW)
        with self.assertRaises(destinations.DestinationFault):
            destinations.counts(self.ledgers)


class Destinations(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.dir = self.ledgers
        self.body = self.dir / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        adopt(self.dir, self.body, at(1))

    def tearDown(self):
        self.folder.cleanup()

    def section(self, session=SESSION, told=None):
        return destination_section.section(
            self.dir, "invented", agent="claude-code", session=session, told=told
        )

    def local(self, minute):
        return datetime.fromisoformat(at(minute)).astimezone().isoformat(sep=" ")[:16]

    NEEDS = (
        "Each needs one: `symphron destination set --record invented --agent claude-code --session "
        f"{SESSION} --message ID` with `--item ITEM` or `--none acknowledgement|question|answer`."
    )

    def test_one_new_message_is_listed_with_its_details(self):
        destinations.mark(self.dir)
        self.ledgers.add(words=[said("ask about the plan", 5, "rec-2")])
        lines = ["## No destination yet", self.NEEDS, f"- rec-2 {self.local(5)} ask about the plan"]
        self.assertEqual(self.section(), (lines, ["rec-2"]))

    def test_a_message_the_session_was_told_of_is_not_listed_again(self):
        destinations.mark(self.dir)
        self.ledgers.add(words=[said("ask about the plan", 5, "rec-2")])
        self.assertEqual(self.section(told=["rec-2"]), ([], ["rec-2"]))
        self.ledgers.add(words=[said("ask about the tests", 6, "rec-3")])
        lines, told = self.section(told=["rec-2"])
        self.assertEqual(lines[2:], [f"- rec-3 {self.local(6)} ask about the tests"])
        self.assertEqual(told, ["rec-2", "rec-3"])

    def test_an_agent_destination_hides_the_message(self):
        destinations.mark(self.dir)
        self.ledgers.add(words=[said("ask about the plan", 5, "rec-2")])
        destinations.set_destination(
            self.dir,
            message="rec-2",
            item="G-1",
            none=None,
            agent="claude-code",
            session="sess-invented",
            now=at(1),
        )
        self.assertEqual(self.section(), ([], []))

    def test_a_message_of_another_agent_in_the_same_session_is_not_listed(self):
        destinations.mark(self.dir)
        self.ledgers.add(
            words=[
                word("m-codex", "typed in codex", agent="codex", session=SESSION),
                word("m-cc", "typed in claude", agent="claude-code", session=SESSION),
            ]
        )
        lines, known = self.section()
        self.assertEqual(known, ["m-cc"])
        self.assertTrue(any("typed in claude" in line for line in lines), lines)
        self.assertFalse(any("typed in codex" in line for line in lines), lines)

    def test_a_rule_destination_hides_the_message(self):
        destinations.mark(self.dir)
        self.ledgers.add(words=[said("继续", 5, "rec-2")])
        destinations.applied(self.dir, at(1))
        self.assertEqual(self.section(), ([], []))

    def test_more_new_messages_than_the_limit_lists_the_most_recent(self):
        destinations.mark(self.dir)
        self.ledgers.add(words=[said(f"message {n}", n, f"rec-{n}") for n in range(1, 8)])
        listed = [f"- rec-{n} {self.local(n)} message {n}" for n in range(3, 8)]
        more = "2 more messages have none: `symphron destination list --record invented`."
        for told in (None, []):
            with self.subTest(told=told):
                self.assertEqual(self.section(told=told)[0][2:], [*listed, more])

    def test_older_messages_and_other_sessions_are_counted_and_not_listed(self):
        self.ledgers.add(words=[said("first old", 1, "rec-1")])
        destinations.mark(self.dir)
        self.ledgers.add(words=[said("new one", 3, "rec-3")])
        self.assertEqual(
            self.section(session="another"),
            (
                [
                    "## No destination yet",
                    "2 messages have none: `symphron destination list --record invented`.",
                ],
                [],
            ),
        )
        self.assertEqual(self.section(session="another", told=[]), ([], []))
        self.assertEqual(
            self.section()[0][3:],
            ["1 more message has none: `symphron destination list --record invented`."],
        )

    def test_nothing_without_a_destination_has_no_section(self):
        destinations.mark(self.dir)
        self.assertEqual(self.section(), ([], []))
