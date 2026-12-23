"""The Claude Code hook gives the projection the session's directory and the prompt's text."""

from pathlib import Path

from test_hook import HookCase


class HookApplicability(HookCase):
    def test_a_prompt_gives_the_projection_the_directory_and_its_text(self):
        self.add_task("T-1", ["src"])
        root = Path(self.folder.name)
        output = self.run_hook(
            "UserPromptSubmit", cwd=str(root / "docs"), prompt="look at `../src/app.py`"
        )
        context = output["hookSpecificOutput"]["additionalContext"]
        self.assertIn("- T-1 ", context)
        (self.ledgers / "deliveries.jsonl").unlink()  # the next prompt is a session's first
        output = self.run_hook("UserPromptSubmit", cwd=str(root / "docs"), prompt="nothing here")
        context = output["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("- T-1 ", context)
        self.assertIn("Not selected for this directory or prompt: 1 item;", context)

    def test_a_session_start_gives_the_directory_without_a_prompt(self):
        self.add_task("T-1", ["src"])
        self.add_task("T-2", ["docs"])
        root = Path(self.folder.name)
        output = self.run_hook(
            "SessionStart", source="resume", cwd=str(root / "src"), prompt="../docs/a.md"
        )
        context = output["hookSpecificOutput"]["additionalContext"]
        self.assertIn("- T-1 ", context)
        self.assertNotIn("- T-2 ", context)
        self.assertIn("Not selected for this directory or prompt: 1 item;", context)

    def test_a_payload_value_that_is_not_text_is_passed_as_none(self):
        self.add_task("T-1", ["src"])
        root = Path(self.folder.name)
        output = self.run_hook("UserPromptSubmit", cwd=5)
        context = output["hookSpecificOutput"]["additionalContext"]
        self.assertIn("- T-1 ", context)
        self.assertNotIn("Not selected", context)
        (self.ledgers / "deliveries.jsonl").unlink()  # the next prompt is a session's first
        output = self.run_hook("UserPromptSubmit", cwd=str(root / "docs"), prompt=5)
        context = output["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("- T-1 ", context)
        self.assertIn("Not selected for this directory or prompt: 1 item;", context)
