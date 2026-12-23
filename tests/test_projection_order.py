"""What the projection gives up first when a record is over its budget; invented records only."""

import re
import tempfile
import unittest
from pathlib import Path

from symphron.record import adopt, project

ORDER = ("constraint", "task", "goal", "decision")
NEEDS = {
    "constraint": "- Held by: a note\n",
    "task": "- Carrier: notes/plan.md\n- Plan: none (no plan file)\n",
    "goal": "",
    "decision": "",
}


class ProjectionOrder(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.body = Path(self.folder.name) / "record.md"
        self.ledgers = Path(self.folder.name) / "ledgers"
        self.body.write_text(
            "".join(
                f"### {level[0].upper()}-{n} · {level} · active\n\n"
                f"- Words: 「the words of {level} number {n}」\n"
                f"- Reading: what {level} {n} asks for\n"
                f"{NEEDS[level]}\n"
                for level in reversed(ORDER)
                for n in (1, 2)
            ),
            encoding="utf-8",
        )
        adopt(self.ledgers, self.body, "2031-01-02T03:00:00Z")

    def shown(self, budget):
        ledgers = self.ledgers
        text = project(
            self.body,
            ledgers / "words.jsonl",
            ledgers / "questions.jsonl",
            ledgers / "readings.jsonl",
            budget=budget,
        ).text
        return (
            len(text),
            set(re.findall(r"(?m)^- (\w-\d) ", text)),
            set(re.findall(r"(?m)^- (\w-\d) .*→", text)),
        )

    def test_items_are_given_up_from_the_oldest_decision_to_the_newest_constraint(self):
        length, items, readings = self.shown(100_000)
        self.assertEqual((len(items), len(readings)), (8, 8))
        lost_readings, lost_items = [], []
        for budget in range(length, 0, -8):
            _, now_items, now_readings = self.shown(budget)
            lost_readings += sorted(readings - now_readings)
            lost_items += sorted(items - now_items)
            items, readings = now_items, now_readings
        first_given_up = [f"{level[0].upper()}-{n}" for level in reversed(ORDER) for n in (1, 2)]
        self.assertEqual(lost_readings, first_given_up)
        self.assertEqual(lost_items, first_given_up)
