"""CLI, screen and delivery cases from the seventh audit, 2026-12-29; on invented records only."""

import json
import re
import unittest

from test_hook import SESSION, HookCase
from test_hook_limit import HookLimit

from symphron import screen
from symphron.screen import layout as screen_layout


class EmojiBudget(HookLimit):
    def test_an_astral_heavy_record_uses_the_room_it_has(self):
        self.declare(50000, tasks=90, mark="😀" * 110)
        context = self.context()
        shown = len(set(re.findall(r"(?m)^- (T-\d+) ", context)))
        self.assertGreaterEqual(shown, 35)
        self.assertLessEqual(len(context.encode("utf-16-le")) // 2, 10000)


class UpdateLimit(HookCase):
    def test_an_update_past_its_limit_is_reported_before_the_hook_timeout(self):
        path = self.ledgers / "status" / f"{SESSION}.json"
        path.parent.mkdir(parents=True)
        running = {"state": "running", "started_at": "2031-01-01T18:14:50Z"}
        path.write_text(json.dumps(running), encoding="utf-8")
        output = self.run_hook("UserPromptSubmit", now="2031-01-01T18:15:02Z")
        self.assertIn("has not finished", output["hookSpecificOutput"]["additionalContext"])


class ControlCharacters(unittest.TestCase):
    def test_a_carriage_return_has_no_width_and_is_replaced_on_output(self):
        self.assertEqual(screen_layout.display_width("a\rb"), 2)
        self.assertEqual(screen._encodable("a\rb"), "a\ufffdb")
        self.assertEqual(screen._encodable("a\tb\nc"), "a\tb\nc")


if __name__ == "__main__":
    unittest.main()
