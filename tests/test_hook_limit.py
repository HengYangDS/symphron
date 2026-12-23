"""The Claude Code hook keeps its text within what the client puts in front of the model."""

import shutil

from test_hook import HookCase

from symphron.record import adopt


class HookLimit(HookCase):
    def test_a_budget_over_the_clients_limit_is_fitted_to_it(self):
        shutil.rmtree(self.ledgers)
        self.body.write_text(
            "".join(
                f"### T-{n} · task · active\n\n- Words: 「Keep the public API unchanged.」\n"
                f"- Reading: part {n} of the work keeps every public name as it stands today\n"
                "- Carrier: notes/plan.md\n- Plan: none (no plan file)\n\n"
                for n in range(1, 121)
            ),
            encoding="utf-8",
        )
        adopt(self.ledgers, self.body, "2026-12-19T08:00:00Z")
        config = (self.home / "config.toml").read_text(encoding="utf-8")
        for budget, least, most in ((50000, 9000, 10000), (3000, 2000, 3400)):
            (self.home / "config.toml").write_text(f"{config}budget = {budget}\n", encoding="utf-8")
            for event, more in (
                ("UserPromptSubmit", {}),
                ("SessionStart", {"source": "compact"}),
            ):
                with self.subTest(budget=budget, event=event):
                    output = self.run_hook(event, **more)
                    context = output["hookSpecificOutput"]["additionalContext"]
                    self.assertGreater(len(context), least)
                    self.assertLessEqual(len(context), most)
                    self.assertIn("shortened to their quotes", output["systemMessage"])
