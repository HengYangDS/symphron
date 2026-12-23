"""States in which a session could work without something it should have been told; each must be
told at the next prompt. Invented records only."""

import json
from unittest import mock

from test_hook import SESSION
from test_hook_later_prompt import LaterPromptCase

from symphron.delivery import handle_codex, handle_hermes
from symphron.record import add, change, read, set_state

FIELDS = ["Words=「a new matter」", "Carrier=a", "Plan=none (no plan file)"]


class Held(LaterPromptCase):
    def setUp(self):
        super().setUp()
        self.ask()
        self.settle()
        self.assertIsNone(self.ask())

    def test_a_start_whose_projection_failed_is_made_up_at_the_next_prompt(self):
        with mock.patch("symphron.delivery.context.project", side_effect=ValueError("odd")):
            self.assertIn("failed", self.ask("SessionStart", source="compact"))
        self.assertIn("- T-1 ", self.ask())

    def test_a_start_under_a_broken_configuration_is_made_up(self):
        config = self.home / "config.toml"
        kept = config.read_text(encoding="utf-8")
        config.write_text("not toml", encoding="utf-8")
        self.fire("SessionStart", source="compact")
        config.write_text(kept, encoding="utf-8")
        self.assertIn("- T-1 ", self.ask())

    def test_a_start_that_no_record_served_is_made_up(self):
        self.configure(until="2030-01-01")
        self.assertIsNone(self.fire("SessionStart", source="compact"))
        self.configure()
        self.assertIn("- T-1 ", self.ask())

    def test_a_start_from_an_unknown_source_is_made_up(self):
        self.fire("SessionStart", source="rewind")
        self.assertIn("- T-1 ", self.ask())

    def test_a_session_that_another_record_served_meanwhile_starts_anew(self):
        path = self.home / "held" / "claude-code" / f"{SESSION}.json"
        held = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps(held | {"record": "another"}), encoding="utf-8")
        self.assertIn("- T-1 ", self.ask())

    def test_what_is_held_and_cannot_be_read_starts_anew(self):
        path = self.home / "held" / "claude-code" / f"{SESSION}.json"
        for broken in ("", "[]", '{"record": "invented"}', '{"record": "invented", "items": []}'):
            with self.subTest(broken=broken):
                path.write_text(broken, encoding="utf-8")
                self.assertIn("- T-1 ", self.ask())

    def test_two_agents_with_one_session_id_hold_their_own(self):
        self.assertIn("- T-1 ", self.ask(handler=handle_codex))
        self.assertIsNone(self.ask())

    def test_a_reading_corrected_elsewhere_is_told(self):
        with mock.patch("symphron.record.view.compute", side_effect=self.corrected("D-1")):
            news = self.ask()
            self.assertIn("- D-1 decision: 「Keep the public API unchanged.」", news)
            self.assertNotIn("The public API stays", news)
            self.assertIsNone(self.ask())

    def corrected(self, ident):
        from dataclasses import replace

        from symphron.record import view

        real = view.compute

        def compute(*args, **more):
            return {
                key: replace(state, state="corrected") if key[0] == ident else state
                for key, state in real(*args, **more).items()
            }

        return compute

    def test_a_change_stamped_before_the_last_delivery_is_told(self):
        early = "2031-01-02T02:00:00Z"
        person = {"person": True}
        set_state(self.ledgers, self.body, id="T-1", state="done", by=person, now=early)
        self.assertIn("No longer in force: T-1 (done)", self.ask())
        self.assertIsNone(self.ask())

    def test_an_item_behind_the_excerpt_changed(self):
        long = "The public API stays as it is. "
        self.edit(read, "D-1", text=long + "Until version two.")
        self.ask()
        self.edit(read, "D-1", text=long + "Until version three.")
        self.assertIn("- D-1 ", self.ask())

    def test_a_note_on_an_item_that_no_line_shows_is_not_news(self):
        self.edit(change, "T-1", fields=["Carrier=another place"])
        self.assertIsNone(self.ask())

    def test_another_directory_brings_its_items_once(self):
        self.edit(add, "T-3", level="task", fields=FIELDS, applies=["src"])
        self.assertIsNone(self.ask())
        there = str(self.body.parent / "src")
        self.assertIn("- T-3 ", self.ask(cwd=there))
        self.assertIsNone(self.ask())
        self.assertIsNone(self.ask(cwd=there))

    def test_a_path_named_in_a_later_prompt_brings_its_items_once(self):
        self.edit(add, "T-3", level="task", fields=FIELDS, applies=["src"])
        prompt = f"look at {self.body.parent}/src/app.py"
        self.assertIn("- T-3 ", self.ask(prompt=prompt))
        self.assertIsNone(self.ask(prompt=prompt))

    def test_a_held_item_is_followed_where_it_no_longer_applies(self):
        self.edit(add, "T-3", level="task", fields=FIELDS, applies=["src"])
        self.edit(add, "T-4", level="task", fields=FIELDS, applies=["src"])
        self.edit(add, "T-5", level="task", fields=FIELDS, applies=["src"])
        self.ask(prompt=f"look at {self.body.parent}/src/app.py")
        self.edit(change, "T-3", fields=["Words=「another matter」"])
        self.edit(set_state, "T-4", state="done")
        self.edit(change, "T-5", applies=["docs"])
        news = self.ask()
        self.assertIn("another matter", news)
        self.assertIn("No longer in force: T-4 (done), T-5 (applies elsewhere)", news)
        self.assertIsNone(self.ask())

    def test_a_projection_in_place_of_news_names_what_left_and_replaces_the_earlier(self):
        config = self.home / "config.toml"
        config.write_text(config.read_text(encoding="utf-8") + "budget = 1500\n", encoding="utf-8")
        for n in range(10, 40):
            self.edit(add, f"T-{n}", level="task", fields=FIELDS)
        self.edit(set_state, "T-1", state="done")
        text = self.ask()
        self.assertIn(" cut", text)
        self.assertIn("No longer in force: T-1 (done)", text)
        self.assertIn("are replaced by this one", text)
        self.assertIsNone(self.ask())

    def test_a_turn_whose_end_stored_nothing_is_told(self):
        status = self.ledgers / "status" / f"{SESSION}.json"
        kept = status.read_text(encoding="utf-8")
        status.unlink()
        self.assertIn("Ledgers not updated yet", self.ask())
        stale = json.loads(kept) | {"updated_at": "2031-01-01T00:00:00Z"}
        status.write_text(json.dumps(stale), encoding="utf-8")
        self.assertIn("is not stored yet", self.ask())
        fresh = stale | {"updated_at": "2031-01-02T09:00:00Z"}
        status.write_text(json.dumps(fresh), encoding="utf-8")
        self.assertIsNone(self.ask())

    def test_an_update_that_did_not_finish_or_cannot_be_read_is_told(self):
        status = self.ledgers / "status" / f"{SESSION}.json"
        running = json.dumps({"state": "running", "started_at": "2031-01-02T03:00:00Z"})
        for text, says in ((running, "has not finished"), ("{", "cannot be read")):
            with self.subTest(says=says):
                status.write_text(text, encoding="utf-8")
                self.assertIn(says, self.ask())

    def test_words_still_to_be_read_are_told_when_their_count_changes(self):
        status = self.ledgers / "status" / f"{SESSION}.json"
        done = {"state": "done", "updated_at": "2031-01-02T09:00:00Z"}
        for behind, told in ((500, True), (500, False), (200, True), (0, False)):
            with self.subTest(behind=behind):
                status.write_text(json.dumps(done | {"behind": behind}), encoding="utf-8")
                self.assertEqual(f"{behind} bytes" in (self.ask() or ""), told)

    def test_hermes_keeps_nothing_and_receives_everything(self):
        payload = {
            "hook_event_name": "pre_llm_call",
            "session_id": SESSION,
            "cwd": "/tmp",
            "extra": {"user_message": "x"},
        }
        for _ in range(2):
            self.assertIn(
                "- T-1 ", handle_hermes(payload, self.home, today="2031-01-02")["context"]
            )
        self.assertFalse((self.home / "held" / "hermes").exists())
