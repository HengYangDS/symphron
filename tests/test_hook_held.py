"""States in which a session could work without something it should have been told; each must be
told at the next prompt. Invented records only."""

import json
from unittest import mock

from test_hook import SESSION
from test_hook_later_prompt import LaterPromptCase

from symphron.delivery import handle_codex, handle_hermes
from symphron.record import add, change, read, set_state

WRONG = json.dumps({"record": "invented", "session": SESSION, "items": {}, "waiting": [{}]})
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
        for broken in (
            "",
            "[]",
            '{"record": "invented"}',
            '{"record": "invented", "items": []}',
            WRONG,
        ):
            with self.subTest(broken=broken):
                path.write_text(broken, encoding="utf-8")
                self.assertIn("- T-1 ", self.ask())

    def test_two_agents_with_one_session_id_hold_their_own(self):
        self.assertIn("- T-1 ", self.ask(handler=handle_codex))
        self.assertIsNone(self.ask())

    def test_a_reading_corrected_elsewhere_is_told(self):
        with mock.patch("symphron.record.state.compute", side_effect=self.agreed("corrected")):
            news = self.ask()
            self.assertIn("- D-1 (decision) 「Keep the public API unchanged.」", news)
            self.assertNotIn("The public API stays", news)
            self.assertIsNone(self.ask())

    def agreed(self, becomes):
        from dataclasses import replace

        from symphron.record import state

        real = state.compute

        def compute(*args, **more):
            return {
                key: replace(state, state=becomes) if key[0] == "D-1" else state
                for key, state in real(*args, **more).items()
            }

        return compute

    def test_a_change_stamped_before_the_last_delivery_is_told(self):
        early = "2031-01-02T02:00:00Z"
        person = {"person": True}
        set_state(self.ledgers, self.body, id="T-1", state="done", by=person, now=early)
        self.assertIn("No longer in force here: T-1 (done)", self.ask())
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
        self.assertIn("No longer in force here: T-4 (done), T-5 (applies elsewhere)", news)
        self.assertIsNone(self.ask())

    def test_a_note_on_when_words_were_said_is_not_news(self):
        self.edit(change, "D-1", fields=["Words=「Keep the public API unchanged.」 (01-02 09:14)"])
        self.assertIsNone(self.ask())

    def test_an_item_put_off_is_told(self):
        self.edit(set_state, "T-1", state="deferred")
        self.assertIn("- T-1 (task, deferred) ", self.ask())
        self.assertIsNone(self.ask())

    def test_a_link_to_an_item_that_is_not_shown_is_not_news(self):
        self.edit(change, "T-1", fields=["Relations=serves G-9"])
        self.assertIsNone(self.ask())

    def test_changes_fill_the_room_of_the_client_and_no_more(self):
        config = self.home / "config.toml"
        config.write_text(config.read_text(encoding="utf-8") + "budget = 50000\n", encoding="utf-8")
        for length, kind in ((9000, "changes"), (10000, "projection")):
            told = (["x" * length], [], [], {})
            with mock.patch("symphron.delivery.context.changes", return_value=told):
                self.ask()
            self.assertEqual(self.log()[-1]["kind"], kind)
            if kind == "changes":  # what stands around the changes, to fill the room exactly
                around = self.log()[-1]["chars"] - length
        told = (["x" * (9900 - around)], [], [], {})
        with mock.patch("symphron.delivery.context.changes", return_value=told):
            self.assertEqual(len(self.ask()), 9900)

    def test_a_projection_in_place_of_news_names_what_left_and_replaces_the_earlier(self):
        config = self.home / "config.toml"
        config.write_text(config.read_text(encoding="utf-8") + "budget = 1500\n", encoding="utf-8")
        for n in range(10, 70):
            self.edit(add, f"T-{n}", level="task", fields=FIELDS)
        self.edit(set_state, "T-1", state="done")
        self.edit(change, "D-1", fields=["Words=「it may break now」"])
        text = self.ask()
        self.assertIn(" left out.", text)
        self.assertNotIn("- D-1 ", text)
        self.assertIn("Changed since it was shown: D-1.", text)
        self.assertIn("No longer in force here: T-1 (done).", text)
        self.assertIn("This replaces any earlier projection.", text)
        self.assertIsNone(self.ask())

    def test_trouble_and_waiting_messages_alone_never_bring_the_projection(self):
        config = self.home / "config.toml"
        config.write_text(config.read_text(encoding="utf-8") + "budget = 300\n", encoding="utf-8")
        for n in range(3):
            self.type_message(f"A request number {n}, typed here and not filed.", f"u-{20 + n}")
        text = self.ask()
        self.assertIn("A request number 2", text)
        self.assertNotIn("Record invented", text)
        self.assertIsNone(self.ask())

    def test_every_departure_is_named_in_the_end(self):
        for n in range(10, 60):
            self.edit(add, f"T-{n}", level="task", fields=FIELDS)
        self.ask()
        for n in range(10, 60):
            self.edit(set_state, f"T-{n}", state="done")
        first, second = self.ask(), self.ask()
        self.assertIn("and 10 more", first)
        named = [n for n in range(10, 60) if f"T-{n} (done)" in first + second]
        self.assertEqual(len(named), 50)
        self.assertIsNone(self.ask())

    def test_what_is_held_and_cannot_be_kept_up_to_date_is_dropped(self):
        folder = self.home / "held" / "claude-code"
        self.edit(change, "T-1", fields=["Words=「another matter」"])
        folder.chmod(0o500)
        try:
            self.assertIn("another matter", self.ask())
            self.edit(change, "T-1", fields=["Words=「finish the thing」"])
            self.assertIn("finish the thing", self.ask())
            with mock.patch("symphron.delivery.context.project", side_effect=ValueError("odd")):
                self.ask("SessionStart", source="compact")
            self.assertIn("- D-1 ", self.ask())
        finally:
            folder.chmod(0o700)

    def test_a_projection_on_a_prompt_says_that_it_replaces_earlier_ones(self):
        (self.home / "held" / "claude-code" / f"{SESSION}.json").write_text("", encoding="utf-8")
        self.assertIn("This replaces any earlier projection.", self.ask())

    def test_a_departed_item_is_not_named_beside_a_later_one(self):
        self.edit(add, "T-8", level="task", fields=FIELDS)
        self.assertIn("- T-8 ", self.ask())
        self.edit(set_state, "T-8", state="done")
        self.assertIn("No longer in force here: T-8 (done)", self.ask())
        self.edit(add, "T-9", level="task", fields=[*FIELDS, "Relations=serves T-8"])
        news = self.ask()
        self.assertIn("- T-9 ", news)
        self.assertNotIn("(serves T-8)", news)

    def test_an_item_that_arrived_as_news_is_named_on_a_later_items_line(self):
        self.edit(add, "T-5", level="task", fields=FIELDS)
        self.assertIn("- T-5 ", self.ask())
        self.edit(add, "T-6", level="task", fields=[*FIELDS, "Relations=serves T-5"])
        self.assertIn("(serves T-5)", self.ask())

    def test_a_start_keeps_the_last_prompt_time_for_the_next_lapse(self):
        status = self.ledgers / "status" / f"{SESSION}.json"
        status.write_text(
            json.dumps({"state": "done", "updated_at": "2031-01-01T00:00:00Z"}),
            encoding="utf-8",
        )
        self.assertIn("No ledger update ran", self.ask())
        self.ask("SessionStart", source="compact")
        self.assertIn("No ledger update ran", self.ask())

    def test_a_waiting_list_is_sized_by_the_client_room_in_both_deliveries(self):
        config = self.home / "config.toml"
        config.write_text(config.read_text(encoding="utf-8") + "budget = 300\n", encoding="utf-8")
        self.type_message("A request typed here.", "u-3")
        self.assertIn("A request typed here.", self.ask())
        self.assertIn("A request typed here.", self.ask("SessionStart", source="compact"))

    def test_a_restatement_alone_is_not_news(self):
        with mock.patch("symphron.record.state.compute", side_effect=self.agreed("awaiting")):
            self.assertIsNone(self.ask())

    def test_an_item_the_record_no_longer_holds_is_named(self):
        path = self.home / "held" / "claude-code" / f"{SESSION}.json"
        held = json.loads(path.read_text(encoding="utf-8"))
        held["items"]["Z-9"] = ["a", "b"]
        path.write_text(json.dumps(held), encoding="utf-8")
        self.assertIn("No longer in force here: Z-9 (not in the record)", self.ask())

    def test_codex_starts_anew_too(self):
        self.ask(handler=handle_codex)
        self.fire("SessionStart", handler=handle_codex, source="startup")
        self.assertIn("- T-1 ", self.ask(handler=handle_codex))

    def test_news_is_measured_as_the_client_counts_it(self):
        config = self.home / "config.toml"
        config.write_text(config.read_text(encoding="utf-8") + "budget = 90000\n", encoding="utf-8")
        for n in range(10, 85):
            words = f"Words=「{'🚀' * 55} {n}」"
            self.edit(add, f"T-{n}", level="task", fields=[words, *FIELDS[1:]])
        text = self.ask()
        self.assertLess(len(text), 10000)
        self.assertLessEqual(len(text.encode("utf-16-le")) // 2, 10000)

    def test_a_turn_whose_end_stored_nothing_is_told(self):
        status = self.ledgers / "status" / f"{SESSION}.json"
        kept = status.read_text(encoding="utf-8")
        status.unlink()
        self.assertIn(
            "No ledger update ran in this session: what was said may not be stored yet.", self.ask()
        )
        stale = json.loads(kept) | {"updated_at": "2031-01-01T00:00:00Z"}
        status.write_text(json.dumps(stale), encoding="utf-8")
        self.assertRegex(
            self.ask(),
            r"No ledger update ran in this session since 2031-01-0\S+ \S+: what was said ",
        )
        fresh = stale | {"updated_at": "2031-01-02T09:00:00Z"}
        status.write_text(json.dumps(fresh), encoding="utf-8")
        self.assertIsNone(self.ask())

    def test_a_message_that_arrives_during_a_turn_is_no_lapse(self):
        status = self.ledgers / "status" / f"{SESSION}.json"
        old = {"state": "done", "updated_at": "2031-01-01T00:00:00Z"}
        status.write_text(json.dumps(old), encoding="utf-8")

        def record(*ends):
            rows = []
            rows += [
                {"type": "system", "subtype": "stop_hook_summary", "timestamp": e} for e in ends
            ]
            talk = "stop_hook_summary, said in passing. " * 20
            rows.append(
                {"type": "assistant", "timestamp": "2031-01-02T03:58:00.000Z", "text": talk}
            )
            self.transcript.write_text("".join(json.dumps(r) + "\n" for r in rows))

        where = {"transcript_path": str(self.transcript)}
        record("2031-01-01T00:00:03.000Z")  # the turn before this one ended, this one runs
        self.assertIsNone(self.ask(**where))
        record(f"2031-01-02T03:{self.clock:02d}:00.000Z")  # at the instant of the last prompt
        self.assertIsNone(self.ask(**where))
        record("2031-01-01T00:00:03.000Z", "2031-01-02T03:59:00.000Z")
        self.assertIn("No ledger update ran in this session since ", self.ask(**where))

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

    def test_hermes_receives_everything_at_every_turn(self):
        payload = {
            "hook_event_name": "pre_llm_call",
            "session_id": SESSION,
            "cwd": "/tmp",
            "extra": {"user_message": "x"},
        }
        turns = [handle_hermes(payload, self.home, today="2031-01-02")["context"] for _ in "ab"]
        for text in turns:
            self.assertIn("- T-1 ", text)
        self.assertNotIn("stored yet", turns[0])
        self.type_message("A request typed here.", "u-3", agent="hermes")
        for _ in "ab":
            again = handle_hermes(payload, self.home, today="2031-01-02")["context"]
            self.assertIn("A request typed here.", again)

    def test_hermes_is_told_at_every_turn_that_nothing_was_stored(self):
        (self.ledgers / "status" / f"{SESSION}.json").unlink()
        payload = {"hook_event_name": "pre_llm_call", "session_id": SESSION, "cwd": "/tmp"}
        says = [
            "stored yet" in handle_hermes(payload, self.home, today="2031-01-02")["context"]
            for _ in range(3)
        ]
        self.assertEqual(says, [False, True, True])
