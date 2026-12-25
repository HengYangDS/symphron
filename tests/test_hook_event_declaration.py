"""The events one agent's hook answers are declared once and read by the installer, the hook, the
classifier and the hook error reply."""

import unittest
from pathlib import Path

from symphron.delivery import EVENTS
from symphron.install.inspect import ENTRIES

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "symphron"
EVENT_NAMES = (
    "UserPromptSubmit",
    "SessionStart",
    "StopFailure",
    "Interrupt",
    "pre_llm_call",
    "post_llm_call",
    "on_session_end",
)


class Declaration(unittest.TestCase):
    def test_the_installer_writes_exactly_the_answerable_events(self):
        for agent, each in EVENTS.items():
            answered = (
                set(each.prompts) | set(each.updates) | ({each.start} if each.start else set())
            )
            self.assertEqual(set(ENTRIES[agent]["events"]), answered, agent)

    def test_a_start_entry_matches_the_declared_sources(self):
        for agent, each in EVENTS.items():
            if each.start is None:
                self.assertNotIn("SessionStart", ENTRIES[agent]["events"])
                continue
            self.assertEqual(
                ENTRIES[agent]["events"][each.start], "|".join(each.start_sources), agent
            )

    def test_no_other_source_states_an_event_name(self):
        offenders = []
        for path in sorted(SRC.rglob("*.py")):
            if path.name == "events.py" and path.parent.name == "delivery":
                continue
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if any(f'"{name}"' in line or f"'{name}'" in line for name in EVENT_NAMES):
                    offenders.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
