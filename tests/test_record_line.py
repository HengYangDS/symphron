"""Where the line for an uncovered directory reaches each agent, and the scope an expired record
still holds; on invented records only."""

import json
import unittest

from test_record_in_force import SESSION, Case

from symphron.delivery import handle


class WhereTheLineGoes(Case):
    """The line for a directory no record covers reaches each agent through the channel that
    agent reads, and an expired record still holds its scope."""

    def hermes(self, cwd, **more):
        return {
            "hook_event_name": "pre_llm_call",
            "session_id": SESSION,
            "cwd": str(cwd),
            **more,
        }

    def codex_start(self, cwd):
        return {
            "hook_event_name": "SessionStart",
            "session_id": SESSION,
            "cwd": str(cwd),
            "source": "startup",
        }

    def test_hermes_hears_it_on_the_first_turn(self):
        from symphron.delivery import handle_hermes

        self.write_config(scope=[self.inside])
        output = handle_hermes(
            self.hermes(self.outside, extra={"is_first_turn": True}),
            self.home,
            today="2026-12-10",
        )
        self.assertIn("no record covers", output["context"])
        self.assertIn(str(self.outside), output["context"])

    def test_hermes_says_nothing_on_a_later_turn(self):
        from symphron.delivery import handle_hermes

        self.write_config(scope=[self.inside])
        output = handle_hermes(
            self.hermes(self.outside, extra={"is_first_turn": False}),
            self.home,
            today="2026-12-10",
        )
        self.assertIsNone(output)

    def test_codex_hears_it_at_a_session_start(self):
        from symphron.delivery import handle_codex

        self.write_config(scope=[self.inside])
        output = handle_codex(self.codex_start(self.outside), self.home, today="2026-12-10")
        self.assertIn("no record covers", output["systemMessage"])

    def test_an_expired_record_still_holds_its_scope(self):
        """Its directory is covered, so a session started there is not told that no record
        covers it; the record itself is simply not in force, and the session is not served."""
        self.write_config(scope=[self.inside], until="2020-01-01")
        self.assertIsNone(handle(self.start_of(self.inside), self.home, today="2026-12-10"))

    def start_of(self, cwd):
        return {
            "hook_event_name": "SessionStart",
            "session_id": SESSION,
            "cwd": str(cwd),
            "source": "startup",
        }

    def test_a_directory_reached_through_a_symbolic_link_is_the_same_place(self):
        link = self.root / "link"
        link.symlink_to(self.outside)
        self.write_config(scope=[self.outside])
        output = handle(self.prompt(link), self.home, today="2026-12-10")
        self.assertIsNotNone(output)
        self.assertIn("Keep the public API unchanged.", json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
