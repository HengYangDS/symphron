"""Destinations: the ledger, the acknowledgement rule, the projection section and the command;
on invented words and records only."""

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from test_state import Ledgers, at, said

from symphron.extraction import conventions
from symphron.record import adopt, append, destinations, entries, project, word_key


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
        self.ledgers = Path(self.folder.name) / "ledgers"
        self.ledgers.mkdir()
        self.body = Path(self.folder.name) / "body.md"
        self.body.write_text(BODY, encoding="utf-8")
        adopt(self.ledgers, self.body, NOW)

    def add_words(self, *words, key=word_key):
        append(self.ledgers / "words.jsonl", list(words), key=key)

    def stored(self):
        path = destinations.ledger_path(self.ledgers)
        return list(entries(path)) if path.exists() else []

    def set(self, message, **kw):
        options = {"item": None, "none": None, "agent": "codex", "session": "s-1"} | kw
        return destinations.set_destination(
            self.ledgers, self.body, message=message, now=NOW, **options
        )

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

    def test_latest_wins_and_history_stays(self):

        self.add_words(word("m-1", "继续"))
        first = self.set("m-1", none="question")
        second = self.set("m-1", item="G-1")
        self.assertEqual(self.stored(), [first, second])
        append(
            destinations.ledger_path(self.ledgers),
            [{"message_id": 1}, {"kind": "other"}],
        )
        self.assertEqual(
            destinations.latest(list(entries(destinations.ledger_path(self.ledgers)))),
            {("m-1", "hash-m-1"): second},
        )

    def test_latest_skips_an_entry_that_is_not_a_destination(self):
        self.add_words(word("m-1", "继续"))
        append(
            destinations.ledger_path(self.ledgers),
            [{"kind": "other", "message_id": "m-1", "sha256": "hash-m-1"}],
        )
        self.assertEqual(destinations.latest(entries(destinations.ledger_path(self.ledgers))), {})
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
            json.loads(destinations.mark_path(self.ledgers).read_text(encoding="utf-8")),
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
        self.assertIn("record import --record NAME", error)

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
            datetime.fromisoformat(f"2026-12-19T08:00:0{n}.000Z").astimezone().isoformat(sep=" ")
            for n in (0, 1)
        ]
        self.assertEqual(
            destinations.section(self.ledgers, "main", compact=False),
            [
                "## No destination yet",
                "2 of the person's messages have no destination yet. Set one with: symphron "
                "destination set --record main --message <id> (--item <ITEM> | --none <REASON>) "
                "--agent <agent> --session <session>",
                f"- m-1 (codex, {local[0]}): {'word ' * 12} […]",
                f"- m-2 (codex, {local[1]}): ",
            ],
        )


class Destinations(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.dir = Path(self.folder.name)
        self.body = self.dir / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        adopt(self.dir, self.body, at(1))

    def tearDown(self):
        self.folder.cleanup()

    def run_projection(self, budget=4000, **options):
        return project(
            self.body,
            self.ledgers.words,
            self.ledgers.questions,
            self.ledgers.readings,
            budget=budget,
            now=at(1),
            **options,
        )

    def plain(self, budget=4000):
        return self.run_projection(budget=budget).text

    def with_section(self, budget=4000, name="invented"):
        return self.run_projection(budget=budget, name=name, ledgers=self.dir).text

    def inserted(self, plain, lines):
        parts = plain.split("\n")
        return "\n".join([*parts[:2], *lines, *parts[2:]])

    def local(self, minute):
        return datetime.fromisoformat(at(minute)).astimezone().isoformat(sep=" ")

    def summary(self, total, name="invented"):
        return (
            f"{total} of the person's messages have no destination yet. Set one with: symphron "
            f"destination set --record {name} --message <id> (--item <ITEM> | --none <REASON>) "
            "--agent <agent> --session <session>"
        )

    def test_one_new_message_is_listed_with_its_details(self):
        destinations.mark(self.dir)
        self.ledgers.add(words=[said("ask about the plan", 5, "rec-2")])
        lines = [
            "## No destination yet",
            self.summary(1),
            f"- rec-2 (claude-code, {self.local(5)}): ask about the plan",
        ]
        self.assertEqual(self.with_section(), self.inserted(self.plain(), lines))

    def test_an_agent_destination_hides_the_message(self):
        destinations.mark(self.dir)
        self.ledgers.add(words=[said("ask about the plan", 5, "rec-2")])
        destinations.set_destination(
            self.dir,
            self.body,
            message="rec-2",
            item="G-1",
            none=None,
            agent="claude-code",
            session="sess-invented",
            now=at(1),
        )
        self.assertEqual(self.with_section(), self.plain())

    def test_a_rule_destination_hides_the_message(self):
        destinations.mark(self.dir)
        self.ledgers.add(words=[said("继续", 5, "rec-2")])
        destinations.applied(self.dir, at(1))
        self.assertEqual(self.with_section(), self.plain())

    def test_more_new_messages_than_the_limit_lists_the_most_recent(self):
        destinations.mark(self.dir)
        self.ledgers.add(words=[said(f"message {n}", n, f"rec-{n}") for n in range(1, 8)])
        lines = [
            "## No destination yet",
            self.summary(7),
            "2 earlier messages are not listed; list them with: symphron destination list "
            "--record invented",
            *[f"- rec-{n} (claude-code, {self.local(n)}): message {n}" for n in range(3, 8)],
        ]
        self.assertEqual(self.with_section(), self.inserted(self.plain(), lines))

    def test_messages_before_the_mark_are_counted_and_not_listed(self):
        self.ledgers.add(words=[said("first old", 1, "rec-1"), said("second old", 2, "rec-2")])
        destinations.mark(self.dir)
        self.ledgers.add(words=[said("new one", 3, "rec-3")])
        lines = [
            "## No destination yet",
            self.summary(3),
            f"- rec-3 (claude-code, {self.local(3)}): new one",
            "2 older messages have no destination; list them with: symphron destination list "
            "--record invented",
        ]
        self.assertEqual(self.with_section(), self.inserted(self.plain(), lines))

    def test_nothing_without_a_destination_has_no_section(self):
        destinations.mark(self.dir)
        self.assertEqual(self.with_section(), self.plain())

    def test_tight_budget_keeps_the_body_and_drops_the_section(self):
        destinations.mark(self.dir)
        self.ledgers.add(words=[said(f"message {n}", n, f"rec-{n}") for n in range(1, 3)])
        plain = self.plain()
        result = self.run_projection(budget=len(plain), name="invented", ledgers=self.dir)
        self.assertEqual(result.text, plain)
        self.assertEqual((result.shortened, result.cut), (0, 0))

    def test_room_for_only_the_compact_section_fits_it_without_touching_items(self):
        destinations.mark(self.dir)
        self.ledgers.add(words=[said(f"message {n}", n, f"rec-{n}") for n in range(1, 3)])
        plain = self.plain()
        compact = destinations.section(self.dir, "invented", compact=True)
        budget = len(plain) + sum(len(line) + 1 for line in compact)
        result = self.run_projection(budget=budget, name="invented", ledgers=self.dir)
        self.assertEqual(result.text, self.inserted(plain, compact))
        self.assertEqual((result.shortened, result.cut), (0, 0))
