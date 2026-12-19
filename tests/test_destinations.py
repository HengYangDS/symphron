"""Destinations: the ledger, the acknowledgement rule, the projection section and the command;
on invented words and records only."""

import tempfile
import unittest
from pathlib import Path

from symphron.extraction import conventions
from symphron.record import append, entries, word_key
from symphron.record.destinations import (
    DestinationFault,
    ledger_path,
    mark,
    mark_path,
    needs_destination,
    set_destination,
)


class Conventions(unittest.TestCase):
    def test_destinations_table_and_no_judge(self):
        rules = conventions()
        self.assertEqual(
            rules["destinations"],
            {
                "reasons": ["acknowledgement", "question", "answer"],
                "rule_version": 1,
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
        self.ledgers = Path(self.folder.name) / "ledgers"
        self.ledgers.mkdir()
        self.body = Path(self.folder.name) / "body.md"
        self.body.write_text(BODY, encoding="utf-8")

    def add_words(self, *words, key=word_key):
        append(self.ledgers / "words.jsonl", list(words), key=key)

    def stored(self):
        path = ledger_path(self.ledgers)
        return list(entries(path)) if path.exists() else []

    def set(self, message, **kw):
        options = {"item": None, "none": None, "agent": "codex", "session": "s-1"} | kw
        return set_destination(self.ledgers, self.body, message=message, now=NOW, **options)

    def test_rule_entry_shape_and_version(self):
        from symphron.record.destinations import applied, decided

        self.assertEqual(decided(" 继续 "), "acknowledgement")
        self.assertEqual(decided("OK"), "acknowledgement")
        self.assertEqual(decided("好。"), None)
        self.assertEqual(decided("继续做下一件"), "acknowledgement")
        self.assertEqual(decided("继续推进吧"), None)
        self.assertEqual(decided(7), None)
        self.add_words(word("m-1", " 继续 "))
        self.assertEqual(applied(self.ledgers, NOW), 1)
        self.assertEqual(
            self.stored(),
            [
                {
                    "kind": "destination",
                    "message_id": "m-1",
                    "sha256": "hash-m-1",
                    "to": {"none": "acknowledgement"},
                    "by": {"rule": "acknowledgement", "version": 1},
                    "at": NOW,
                }
            ],
        )

    def test_rule_leaves_other_texts_and_destined_messages(self):
        from symphron.record.destinations import applied

        self.add_words(word("m-1", "继续做深度复盘"), word("m-2", "继续"))
        entry = self.set("m-2", item="G-1")
        self.assertEqual(applied(self.ledgers, NOW), 0)
        self.assertEqual(self.stored(), [entry])

    def test_latest_wins_and_history_stays(self):
        from symphron.record.destinations import latest

        self.add_words(word("m-1", "继续"))
        first = self.set("m-1", none="question")
        second = self.set("m-1", item="G-1")
        self.assertEqual(self.stored(), [first, second])
        append(ledger_path(self.ledgers), [{"message_id": 1}, {"kind": "other"}])
        self.assertEqual(
            latest(list(entries(ledger_path(self.ledgers)))), {("m-1", "hash-m-1"): second}
        )

    def test_own_typed_predicate(self):
        from symphron.record.destinations import counts, undestined

        own = word("m-1", "继续")
        self.add_words(
            own, word("m-2", "好", source="relayed"), word("m-3", "是的", control="answer")
        )
        self.assertEqual(needs_destination(own), True)
        self.assertEqual(needs_destination(word("m-2", "好", source="relayed")), False)
        self.assertEqual(needs_destination(word("m-3", "是的", control="answer")), False)
        self.assertEqual(undestined(self.ledgers), [(0, own)])
        self.assertEqual(counts(self.ledgers), {"destined": 0, "undestined": 1, "rule": 0})

    def test_mark_is_written_once(self):
        import json

        from symphron.record.destinations import awaiting

        self.add_words(word("m-1", "继续"))
        mark(self.ledgers)
        mark(self.ledgers)
        self.assertEqual(
            json.loads(mark_path(self.ledgers).read_text(encoding="utf-8")), {"after": 1}
        )
        fresh = word("m-2", "好")
        self.add_words(fresh)
        self.assertEqual(awaiting(self.ledgers), ([fresh], 1))

    def test_without_a_mark_every_undestined_word_is_older(self):
        from symphron.record.destinations import awaiting

        self.add_words(word("m-1", "继续"), word("m-2", "好"))
        self.assertEqual(awaiting(self.ledgers), ([], 2))

    def test_counts(self):
        from symphron.record.destinations import applied, counts

        self.add_words(word("m-1", "继续"), word("m-2", "把导出改成 CSV"))
        self.assertEqual(applied(self.ledgers, NOW), 1)
        self.assertEqual(counts(self.ledgers), {"destined": 1, "undestined": 1, "rule": 1})

    def test_one_message_stored_twice_counts_once(self):
        from symphron.record.destinations import undestined

        self.add_words(word("m-1", "继续"), word("m-1", "继续"), key=None)
        self.assertEqual(undestined(self.ledgers), [(0, word("m-1", "继续"))])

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
        with self.assertRaises(DestinationFault) as caught:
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

    def test_refuses_a_reason_outside_the_conventions(self):
        self.add_words(word("m-1", "继续"))
        error = self.refused("m-1", none="unrelated")
        self.assertIn("unrelated", error)
        self.assertIn("acknowledgement", error)

    def test_refuses_both_or_neither_destination(self):
        self.add_words(word("m-1", "继续"))
        self.assertIn("exactly one", self.refused("m-1"))
        self.assertIn("exactly one", self.refused("m-1", item="G-1", none="question"))
