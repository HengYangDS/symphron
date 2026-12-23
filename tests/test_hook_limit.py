"""The Claude Code hook keeps its text within what the client puts in front of the model."""

import json
import re
import shutil

from test_hook import HookCase

from symphron.record import adopt


class HookLimit(HookCase):
    def declare(self, budget, tasks=200, mark=""):
        """A record of tasks, far over the client's limit, with a budget."""
        shutil.rmtree(self.ledgers)
        shutil.rmtree(self.home / "held", ignore_errors=True)
        self.body.write_text(
            "".join(
                f"### T-{n} · task · active\n\n- Words: 「Keep the public API unchanged.」\n"
                f"- Reading: part {n} {mark}of the work keeps every public name as it stands\n"
                "- Carrier: notes/plan.md\n- Plan: none (no plan file)\n\n"
                for n in range(1, tasks + 1)
            ),
            encoding="utf-8",
        )
        adopt(self.ledgers, self.body, "2026-12-19T08:00:00Z")
        self.configure()
        config = self.home / "config.toml"
        declared = f"budget = {budget}\n" if budget else ""
        config.write_text(config.read_text(encoding="utf-8") + declared, encoding="utf-8")

    def context(self, event="UserPromptSubmit", **more):
        return self.run_hook(event, **more)["hookSpecificOutput"]["additionalContext"]

    def test_the_text_keeps_within_the_limit_and_within_a_smaller_budget(self):
        for budget, least, most in ((50000, 9750, 10000), (3000, 2000, 3400), (None, 3000, 4400)):
            self.declare(budget)
            for event, more in (("UserPromptSubmit", {}), ("SessionStart", {"source": "compact"})):
                with self.subTest(budget=budget, event=event):
                    context = self.context(event, **more)
                    self.assertGreater(len(context), least)
                    self.assertLessEqual(len(context), most)

    def test_the_header_and_the_log_count_what_was_left_out(self):
        self.declare(50000)
        context = self.context()
        shown = len(set(re.findall(r"(?m)^- (T-\d+) ", context)))
        self.assertIn(f"Record invented: {shown} items, ", context)
        self.assertIn(f", {200 - shown} left out.", context)
        last = (self.ledgers / "deliveries.jsonl").read_text(encoding="utf-8").splitlines()[-1]
        self.assertGreater(200 - shown, 0)
        self.assertEqual(json.loads(last)["cut"], 200 - shown)

    def test_characters_the_client_counts_twice(self):
        self.declare(50000, tasks=60, mark="🚀" * 20)
        context = self.context()
        self.assertIn("🚀", context)
        self.assertLessEqual(len(context.encode("utf-16-le")) // 2, 10000)

    def test_a_delivery_that_cannot_be_logged(self):
        self.declare(50000)
        (self.ledgers / "deliveries.jsonl").mkdir()
        context = self.context()
        self.assertIn("could not log this delivery", context)
        self.assertLessEqual(len(context), 10000)
