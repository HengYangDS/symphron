"""What a prompt brings once its session has received the record; invented records only."""

import hashlib
import json
from unittest import mock

import test_extract_claude_code as claude_code
from test_hook import SESSION, HookCase

from symphron.delivery import handle, handle_codex
from symphron.record import add, change, destinations, read, set_state
from symphron.record import append as append_words


class LaterPromptCase(HookCase):
    def setUp(self):
        super().setUp()
        self.add_task("T-1", None)
        self.clock = 0
        self.end_turn()

    def fire(self, event, session=SESSION, handler=handle, **more):
        """The output of one event; each event comes a minute after the one before."""
        self.clock += 1
        payload = {"hook_event_name": event, "session_id": session, "cwd": "/tmp"} | more
        return handler(
            payload, self.home, today="2031-01-02", now=f"2031-01-02T03:{self.clock:02d}:00Z"
        )

    def ask(self, event="UserPromptSubmit", **more):
        """The text one event adds, or None."""
        output = self.fire(event, **more)
        return output and output["hookSpecificOutput"]["additionalContext"]

    def end_turn(self, session=SESSION):
        """An update later than every prompt of the test, so the ledgers are never behind."""
        payload = {"hook_event_name": "Stop", "session_id": session, "cwd": "/tmp"}
        payload["transcript_path"] = str(self.transcript)
        handle(payload, self.home, today="2031-01-02", now="2031-01-02T09:00:00Z")

    def stamp(self):
        return f"2031-01-02T03:{self.clock:02d}:30Z"

    def log(self):
        lines = (self.ledgers / "deliveries.jsonl").read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines]

    def edit(self, command, ident, **more):
        command(self.ledgers, self.body, id=ident, by={"person": True}, now=self.stamp(), **more)

    def type_message(self, text, ident, session=SESSION, agent="claude-code"):
        if agent != "claude-code":
            append_words(
                self.ledgers / "words.jsonl",
                [
                    {
                        "kind": "words",
                        "message_id": f"m-{ident}",
                        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                        "text": text,
                        "source": "own",
                        "agent": agent,
                        "session": session,
                        "timestamp": "2031-01-02T03:04:05.000Z",
                        "evidence": "invented",
                    }
                ],
            )
            return
        record = claude_code.user(text, ident, origin={"kind": "human"}, promptSource="typed")
        self.write_transcript([record | {"sessionId": session}])
        self.end_turn(session)

    def settle(self):
        """File every message, so that only what a test adds is new."""
        for _, word in destinations.undestined(self.ledgers):
            destinations.set_destination(
                self.ledgers,
                message=word["message_id"],
                item="T-1",
                none=None,
                agent="claude-code",
                session=SESSION,
                now=self.stamp(),
            )


class LaterPrompt(LaterPromptCase):
    def test_the_first_prompt_brings_the_projection_and_the_next_nothing(self):
        self.type_message("ok", "u-9")  # an acknowledgement, which the rule files
        first = self.ask()
        self.assertIn("Record invented", first)
        self.assertIn("- T-1 ", first)
        self.settle()
        before = len(self.log())
        self.assertIsNone(self.ask())
        self.assertEqual(len(self.log()), before)

    def test_every_start_that_replaces_the_conversation_brings_the_projection(self):
        self.ask()
        self.settle()
        for source in ("resume", "clear", "compact", "fork"):
            with self.subTest(source=source):
                self.assertIn("- T-1 ", self.ask("SessionStart", source=source))
        self.assertIsNone(self.ask())
        self.assertIsNone(self.ask("SessionStart", source="startup"))

    def test_another_session_receives_its_own_first_projection(self):
        self.ask()
        self.settle()
        self.configure(sessions=(SESSION, "s-other"))
        self.assertIn("- T-1 ", self.ask(session="s-other"))
        self.assertIsNone(self.ask())

    def test_a_changed_item_is_told_once_and_alone(self):
        self.ask()
        self.settle()
        self.edit(change, "T-1", fields=["Words=「finish the other thing」"])
        news = self.ask()
        self.assertIn("finish the other thing", news)
        self.assertNotIn("- D-1 ", news)
        self.assertEqual(self.log()[-1]["kind"], "changes")
        self.assertIsNone(self.ask())

    def test_a_new_reading_is_a_change(self):
        self.ask()
        self.settle()
        self.edit(read, "D-1", text="The public API may only grow.")
        news = self.ask()
        self.assertIn("may only grow", news)
        self.assertNotIn("- T-1 ", news)

    def test_an_item_that_left_force_is_named_with_its_state(self):
        self.ask()
        self.settle()
        self.edit(set_state, "T-1", state="done")
        self.edit(
            add,
            "T-2",
            level="task",
            state="done",
            fields=["Words=「x」", "Carrier=a", "Plan=none (no plan file)"],
        )
        news = self.ask()
        self.assertIn("No longer in force here: T-1 (done)", news)
        self.assertNotIn("T-2", news)
        self.assertIsNone(self.ask())

    def test_a_change_that_does_not_apply_here_is_not_told(self):
        self.ask()
        self.settle()
        self.add_item_elsewhere()
        self.assertIsNone(self.ask())

    def add_item_elsewhere(self):
        fields = ["Words=「y」", "Carrier=a", "Plan=none (no plan file)"]
        self.edit(add, "T-3", level="task", fields=fields, applies=["elsewhere"])

    def test_a_failed_update_is_told_until_one_succeeds(self):
        self.ask()
        self.settle()
        status = self.ledgers / "status" / f"{SESSION}.json"
        kept = status.read_text(encoding="utf-8")
        status.write_text(
            json.dumps({"state": "failed", "failed_at": "2031-01-02T03:00:00Z", "error": "odd"}),
            encoding="utf-8",
        )
        for _ in range(2):
            self.assertIn("Ledger update failed", self.ask())
        status.write_text(kept, encoding="utf-8")
        self.assertIsNone(self.ask())

    def test_only_the_sessions_own_messages_wait_for_a_destination(self):
        self.ask()
        self.settle()
        self.configure(sessions=(SESSION, "s-other"))
        self.type_message("A request typed elsewhere.", "u-2", session="s-other")
        self.assertIsNone(self.ask())
        self.type_message("A request typed here.", "u-3")
        news = self.ask()
        self.assertIn("A request typed here.", news)
        self.assertNotIn("typed elsewhere", news)
        self.assertIsNone(self.ask())  # it was told once, and the next projection lists it again
        self.assertIn("typed here", self.ask("SessionStart", source="compact"))

    def test_the_projection_quotes_only_the_sessions_own_waiting_messages(self):
        self.ask()
        self.settle()
        self.configure(sessions=(SESSION, "s-other"))
        self.type_message("A private matter elsewhere.", "u-2", session="s-other")
        self.type_message("Another private matter.", "u-4", session="s-other")
        self.type_message("A request typed here.", "u-3")
        text = self.ask("SessionStart", source="compact")
        self.assertIn("A request typed here.", text)
        self.assertNotIn("private matter", text)
        self.assertIn("2 more messages have none: ", text)
        self.assertIn("symphron destination list --record invented", text)

    def test_changes_that_do_not_fit_become_the_projection(self):
        config = self.home / "config.toml"
        config.write_text(config.read_text(encoding="utf-8") + "budget = 1500\n", encoding="utf-8")
        self.ask()
        self.settle()
        for n in range(10, 70):
            fields = [f"Words=「the task {n}」", "Carrier=a", "Plan=none (no plan file)"]
            self.edit(add, f"T-{n}", level="task", fields=fields)
        news = self.ask()
        self.assertIn(" left out.", news)
        self.assertEqual(self.log()[-1]["kind"], "projection")

    def test_waiting_messages_fit_the_client_room_though_the_items_are_over_budget(self):
        config = self.home / "config.toml"
        config.write_text(config.read_text(encoding="utf-8") + "budget = 1500\n", encoding="utf-8")
        self.ask()
        self.settle()
        self.type_message("A request typed here.", "u-3")
        self.assertIn("A request typed here.", self.ask())
        self.assertIsNone(self.ask())
        for n in range(10, 70):
            fields = [f"Words=「the task {n}」", "Carrier=a", "Plan=none (no plan file)"]
            self.edit(add, f"T-{n}", level="task", fields=fields)
        projection = self.ask()
        self.assertIn("This replaces any earlier projection.", projection)
        self.assertIn("A request typed here.", projection)
        self.assertIsNone(self.ask())

    def test_a_projection_in_place_of_news_lists_the_waiting_messages_again(self):
        config = self.home / "config.toml"
        kept = config.read_text(encoding="utf-8")
        config.write_text(kept + "budget = 1500\n", encoding="utf-8")
        self.ask()
        self.settle()
        self.type_message("A request typed here.", "u-3")
        self.ask()
        for n in range(10, 40):
            words = f"Words=「the task {n}, {'told at length ' * 3}」"
            self.edit(
                add, f"T-{n}", level="task", fields=[words, "Carrier=a", "Plan=none (no plan file)"]
            )
        for n in range(12, 40):
            self.edit(set_state, f"T-{n}", state="done")
        config.write_text(kept + "budget = 1700\n", encoding="utf-8")
        with mock.patch(
            "symphron.delivery.context.changes", return_value=(["x" * 1700], [], [], {})
        ):
            text = self.ask()
        self.assertIn("This replaces any earlier projection.", text)
        self.assertIn("A request typed here.", text)

    def test_what_cannot_be_kept_is_told_each_time(self):
        self.settle()
        (self.home / "held").write_text("in the way", encoding="utf-8")
        for _ in range(2):
            self.assertIn("- D-1 ", self.ask())

    def test_codex_follows_the_same_rule(self):
        self.assertIn("- T-1 ", self.ask(handler=handle_codex))
        self.settle()
        self.assertIsNone(self.ask(handler=handle_codex))
        self.edit(change, "T-1", fields=["Words=「finish the other thing」"])
        self.assertIn("finish the other thing", self.ask(handler=handle_codex))
        self.type_message("A request typed here.", "u-3", agent="codex")
        self.assertIn(f"--agent codex --session {SESSION} ", self.ask(handler=handle_codex))
