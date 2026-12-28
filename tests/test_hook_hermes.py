"""The Hermes hook entry: which sessions it serves, the projection at each turn, the end-of-turn
update from Hermes's own store, and how failures stay visible; on invented records only."""

import io
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from hermes_store import SESSION, append, session, store
from local_zone import OFFSET, local_zone
from read_budget import read_share

from symphron.cli import main
from symphron.delivery import handle_hermes
from symphron.extraction import Read
from symphron.record import Ledgers, add, adopt, entries, project
from symphron.record import append as append_words

SESSION = SESSION
BODY = """### D-1 · decision · active

- Words: 「Keep the public API unchanged.」
- Reading: The public API stays as it is.
"""


class HermesHook(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home, self.body = root / "symphron", root / "record.md"
        self.home.mkdir()
        self.body.write_text(BODY, encoding="utf-8")
        self.ledgers = Ledgers(self.home / "records" / "invented")
        adopt(self.ledgers, self.body, "2026-12-19T08:00:00Z")
        self.store = store(
            root,
            [session(cwd=str(root / "docs"))],
            [{"content": "Keep the public API unchanged."}],
        )
        self.configure()

    def tearDown(self):
        self.folder.cleanup()

    def configure(self, until="2099-12-31", sessions=(SESSION,)):
        listed = ", ".join(f'"{s}"' for s in sessions)
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'sessions = [{listed}]\nuntil = "{until}"\n',
            encoding="utf-8",
        )

    def payload(self, event="pre_llm_call", session=SESSION, **more):
        return {"hook_event_name": event, "session_id": session} | more

    def add_task(self, ident, applies):
        add(
            self.ledgers,
            self.body,
            id=ident,
            level="task",
            fields=[
                "Words=「finish the thing」",
                "Carrier=notes/plan.md",
                "Plan=none (no plan file)",
            ],
            applies=applies,
            by={"person": True},
            now="2026-12-19T08:00:00Z",
        )

    def test_a_turn_gives_the_projection_its_directory_and_message(self):
        self.add_task("T-1", ["src"])
        output = handle_hermes(
            self.payload(extra={"user_message": "look at `../src/app.py`"}),
            self.home,
            store=self.store,
        )
        self.assertIn("- T-1 ", output["context"])
        output = handle_hermes(
            self.payload(extra={"user_message": "nothing here"}),
            self.home,
            store=self.store,
        )
        self.assertNotIn("- T-1 ", output["context"])
        self.assertIn(" 1 more applies elsewhere: ", output["context"])

    def test_a_turn_is_stored_however_it_ended(self):
        def turn(number, ended, broken=False):
            now = f"2031-01-02T03:{number}0:00Z"
            fault = {"side_effect": OSError("odd")} if broken else {"wraps": project}
            with mock.patch("symphron.delivery.context.project", **fault):
                handle_hermes(self.payload(), self.home, store=self.store, now=now)
            append(self.store, [{"content": f"Said in turn {number}."}])
            for event in ended:
                payload = self.payload(event)
                later = now.replace(":00Z", ":30Z")
                self.assertIsNone(handle_hermes(payload, self.home, store=self.store, now=later))
            words = [entry["text"] for entry in entries(self.ledgers / "words.jsonl")]
            self.assertEqual(words.count(f"Said in turn {number}."), 1)

        turn(1, ("post_llm_call", "on_session_end"))
        turn(2, ("on_session_end",))
        turn(3, ("on_session_end",), broken=True)

    def by_directory(self, *rows, cwd="/the/clients/own", event="pre_llm_call", **more):
        """The output of one event for a record with a scope and a store with these session rows."""
        root = Path(self.folder.name).resolve()
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\nscope = ["{root}/work"]\n'
            'until = "2099-12-31"\n',
            encoding="utf-8",
        )
        self.store.unlink(missing_ok=True)
        self.store = store(root, rows, [{"content": "Keep the public API unchanged."}])
        payload = self.payload(event, cwd=cwd, extra={"is_first_turn": True, "user_message": "x"})
        return handle_hermes(payload, self.home, store=self.store, **more)

    def test_a_conversation_has_the_directory_of_the_store_and_not_of_the_client(self):
        work = str(Path(self.folder.name).resolve() / "work" / "app")
        self.add_task("T-1", [work])
        self.assertIn("- T-1 ", self.by_directory(session(cwd=work))["context"])
        self.by_directory(session(cwd=work), event="post_llm_call")
        words = [entry["text"] for entry in entries(self.ledgers / "words.jsonl")]
        self.assertEqual(words, ["Keep the public API unchanged."])
        self.assertIsNone(self.by_directory(session(cwd=work), cwd=None, event="post_llm_call"))

    def test_a_conversation_outside_every_scope_names_its_own_directory(self):
        line = self.by_directory(session(cwd="/another/place"))["context"]
        self.assertIn("no record covers /another/place;", line)

    def test_a_conversation_without_a_directory_is_in_none(self):
        work = str(Path(self.folder.name).resolve() / "work")
        for empty in (None, ""):
            for stated in ("/the/clients/own", work):
                line = self.by_directory(session(cwd=empty), cwd=stated)["context"]
                self.assertIn("Hermes states no directory for this conversation", line)
                self.assertNotIn(stated, line)
                self.assertIsNone(
                    self.by_directory(session(cwd=empty), cwd=stated, event="post_llm_call")
                )

    def test_a_store_that_cannot_be_read_is_named_and_never_replaced_by_the_payload(self):
        work = str(Path(self.folder.name).resolve() / "work")
        self.by_directory(session(cwd="/another/place"), cwd=work)
        db = sqlite3.connect(self.store)
        db.execute("UPDATE sessions SET cwd = CAST(x'ff' AS TEXT)")
        db.commit()
        db.close()
        with self.assertRaises(sqlite3.Error):
            handle_hermes(self.payload(cwd=work), self.home, store=self.store)
        self.store.write_bytes(b"not a database, and long enough to be read as one" * 20)
        with self.assertRaises(sqlite3.Error):
            handle_hermes(self.payload(cwd=work), self.home, store=self.store)
        self.store.chmod(0)
        with self.assertRaises(sqlite3.Error):
            handle_hermes(self.payload(cwd=work), self.home, store=self.store)
        self.store.chmod(0o600)

    def test_a_locked_store_is_named(self):
        self.by_directory(session(cwd="/another/place"))
        holder = sqlite3.connect(self.store, isolation_level=None)
        self.addCleanup(holder.close)
        holder.execute("BEGIN EXCLUSIVE")
        with self.assertRaises(sqlite3.Error):
            handle_hermes(self.payload(), self.home, store=self.store)

    def test_a_store_that_cannot_be_read_concerns_no_one_it_does_not_decide_for(self):
        self.store.write_bytes(b"not a database, and long enough to be read as one" * 20)
        output = handle_hermes(self.payload(), self.home, store=self.store)
        self.assertIn("- D-1 ", output["context"])  # the record names the session
        self.by_directory(session(cwd=None))
        self.store.write_bytes(b"not a database, and long enough to be read as one" * 20)
        config = (self.home / "config.toml").read_text(encoding="utf-8")
        (self.home / "config.toml").write_text(config.replace("2099", "2020"), encoding="utf-8")
        self.assertIsNone(handle_hermes(self.payload(), self.home, store=self.store))
        (self.home / "config.toml").unlink()
        self.assertIsNone(handle_hermes(self.payload(), self.home, store=self.store))

    def test_the_line_on_no_directory_comes_once_and_only_beside_a_scope(self):
        self.by_directory(session(cwd=None))
        self.assertIsNone(handle_hermes(self.payload(), self.home, store=self.store))
        self.configure(sessions=("another",))
        first = self.payload(extra={"is_first_turn": True})
        self.assertIsNone(handle_hermes(first, self.home, store=self.store))

    def test_the_payload_decides_where_the_store_states_nothing(self):
        work = str(Path(self.folder.name).resolve() / "work")
        self.assertIn(
            "- D-1 ", self.by_directory(session(session_id="another"), cwd=work)["context"]
        )
        db = sqlite3.connect(self.store)
        db.execute("ALTER TABLE sessions DROP COLUMN cwd")
        db.commit()
        db.close()
        payload = self.payload(cwd=work)
        self.assertIn("- D-1 ", handle_hermes(payload, self.home, store=self.store)["context"])
        self.store.unlink()
        self.assertIn("- D-1 ", handle_hermes(payload, self.home, store=self.store)["context"])

    def test_a_payload_value_that_is_not_text_is_passed_as_none(self):
        self.add_task("T-1", ["src"])
        absent = Path(self.folder.name) / "absent.db"
        output = handle_hermes(self.payload(cwd=5), self.home, store=absent)
        self.assertIn("- T-1 ", output["context"])
        self.assertNotIn("elsewhere", output["context"])
        for extra in ("x", {"user_message": 5}):
            with self.subTest(extra=extra):
                output = handle_hermes(
                    self.payload(extra=extra),
                    self.home,
                    store=self.store,
                )
                self.assertNotIn("- T-1 ", output["context"])
                self.assertIn(" 1 more applies elsewhere: ", output["context"])

    def test_a_turn_says_when_its_message_arrived(self):
        with local_zone():
            output = handle_hermes(
                self.payload(), self.home, store=self.store, now="2031-01-01T18:15:00Z"
            )
        self.assertIn(
            f"This message arrived 2031-01-02 00:00:00{OFFSET}, local time.",
            output["context"],
        )

    def test_a_listed_session_receives_the_projection_at_each_turn(self):
        for _ in range(2):
            output = handle_hermes(self.payload(), self.home, store=self.store)
            self.assertIn("Keep the public API unchanged.", output["context"])
        log = [
            json.loads(line)
            for line in (self.ledgers / "deliveries.jsonl").read_text().splitlines()
        ]
        self.assertEqual([entry["kind"] for entry in log], ["projection", "projection"])
        self.assertEqual(
            set(log[0]),
            {
                "at",
                "event",
                "agent",
                "source",
                "session",
                "kind",
                "chars",
                "shortened",
                "cut",
                "exceeded",
            },
        )
        self.assertEqual(
            {key: log[0][key] for key in ("event", "agent", "source", "session")},
            {
                "event": "pre_llm_call",
                "agent": "hermes",
                "source": None,
                "session": SESSION,
            },
        )

    def test_the_output_is_one_context_object(self):
        output = handle_hermes(self.payload(), self.home, store=self.store)
        self.assertEqual(set(output), {"context"})

    def test_an_unlisted_session_receives_nothing(self):
        self.assertIsNone(
            handle_hermes(self.payload(session="sess-other"), self.home, store=self.store)
        )

    def test_a_record_past_its_end_date_receives_nothing(self):
        self.configure(until="2000-01-01")
        self.assertIsNone(handle_hermes(self.payload(), self.home, store=self.store))
        self.assertFalse((self.ledgers / "deliveries.jsonl").exists())

    def test_the_turn_end_stores_what_is_new_and_prints_nothing(self):
        self.assertIsNone(handle_hermes(self.payload("post_llm_call"), self.home, store=self.store))
        self.assertEqual(
            [entry["text"] for entry in entries(self.ledgers / "words.jsonl")],
            ["Keep the public API unchanged."],
        )
        status = json.loads(
            (self.ledgers / "status" / f"{SESSION}.json").read_text(encoding="utf-8")
        )
        self.assertEqual(status["state"], "done")
        self.assertFalse((self.ledgers / "questions.jsonl").exists())

    def test_the_turn_end_lets_the_rule_decide_a_typed_continuation(self):
        append_words(
            self.ledgers / "words.jsonl",
            [
                {
                    "kind": "words",
                    "message_id": "m-own",
                    "sha256": "7c9691192f1b73408bbe4c0cb6d00db94375ca9d8fce0a0d5985e7a5178f083f",
                    "text": "继续",
                    "source": "own",
                    "agent": "claude-code",
                    "session": "sess-own",
                    "timestamp": "2026-12-19T08:00:00.000Z",
                    "evidence": "invented",
                }
            ],
        )
        self.assertIsNone(handle_hermes(self.payload("post_llm_call"), self.home, store=self.store))
        self.assertEqual(
            [
                (entry["message_id"], entry["to"], entry["by"])
                for entry in entries(self.ledgers / "destinations.jsonl")
            ],
            [
                (
                    "m-own",
                    {"none": "acknowledgement"},
                    {"rule": "acknowledgement", "version": 2},
                )
            ],
        )

    def test_the_turn_end_stores_only_the_served_session(self):
        folder = Path(self.folder.name) / "other"
        folder.mkdir()
        other = store(
            folder,
            [session(), session("cli", "sess-other")],
            [
                {"content": "Keep the public API unchanged."},
                {"content": "Another session's words.", "session_id": "sess-other"},
            ],
        )
        handle_hermes(self.payload("post_llm_call"), self.home, store=other)
        self.assertEqual(
            [entry["text"] for entry in entries(self.ledgers / "words.jsonl")],
            ["Keep the public API unchanged."],
        )

    def test_the_next_turn_reads_on_from_the_row_it_stopped_at(self):
        self.assertIsNone(handle_hermes(self.payload("post_llm_call"), self.home, store=self.store))
        places = list((self.ledgers / "cursors" / "hermes").glob("*/*.json"))
        self.assertEqual(len(places), 1)
        kept = json.loads(places[0].read_text(encoding="utf-8"))
        self.assertEqual((kept["path"], kept["through"]), (str(self.store), 1))

        append(self.store, [{"content": "And the CLI."}])
        self.assertIsNone(handle_hermes(self.payload("post_llm_call"), self.home, store=self.store))
        self.assertEqual(
            [entry["text"] for entry in entries(self.ledgers / "words.jsonl")],
            ["Keep the public API unchanged.", "And the CLI."],
        )

    def test_a_read_is_given_half_the_time_left(self):
        share = read_share(
            "read_hermes",
            lambda: handle_hermes(self.payload("post_llm_call"), self.home, store=self.store),
        )
        self.assertAlmostEqual(share, 0.5, delta=0.05)

    def test_a_turn_end_stopped_by_its_limit_counts_the_rows_left(self):
        append(self.store, [{"content": "And the CLI."}, {"content": "One more."}])
        with mock.patch("symphron.delivery.sources._read_deadline", return_value=0.0):
            self.assertIsNone(
                handle_hermes(self.payload("post_llm_call"), self.home, store=self.store)
            )
        status = json.loads(
            (self.ledgers / "status" / f"{SESSION}.json").read_text(encoding="utf-8")
        )
        self.assertEqual(status["state"], "done")
        self.assertEqual(status["behind_rows"], 2)
        context = handle_hermes(self.payload(), self.home, store=self.store)["context"]
        self.assertIn("2 rows", context)
        self.assertIn("still to be read", context)

    def test_a_turn_end_stopped_while_storing_keeps_rows_and_messages_apart(self):
        from symphron.extraction import Read
        from symphron.record import Unfinished

        rows = Read([{"text": "And the CLI."}], 0, {"through": 0}, False, 3)
        with (
            mock.patch("symphron.delivery.sources.read_hermes", return_value=rows),
            mock.patch("symphron.delivery.sources.store_words", side_effect=Unfinished(0, 2)),
        ):
            self.assertIsNone(
                handle_hermes(self.payload("post_llm_call"), self.home, store=self.store)
            )
        status = json.loads(
            (self.ledgers / "status" / f"{SESSION}.json").read_text(encoding="utf-8")
        )
        self.assertEqual(status["state"], "failed")
        self.assertEqual(status["behind_rows"], 3)
        self.assertIn("2 messages not yet stored", status["error"])
        context = handle_hermes(self.payload(), self.home, store=self.store)["context"]
        self.assertIn("3 rows", context)
        self.assertIn("2 messages", context)

    def test_rows_the_store_leaves_unreadable_fail_the_update(self):
        with mock.patch(
            "symphron.delivery.sources.read_hermes",
            return_value=Read([], 2, {"through": 0}, False, 0),
        ):
            self.assertIsNone(
                handle_hermes(self.payload("post_llm_call"), self.home, store=self.store)
            )
        status = json.loads(
            (self.ledgers / "status" / f"{SESSION}.json").read_text(encoding="utf-8")
        )
        self.assertEqual(status["state"], "failed")
        self.assertIn("2 rows", status["error"])
        self.assertIn("not readable", status["error"])
        context = handle_hermes(self.payload(), self.home, store=self.store)["context"]
        self.assertIn("Ledger update failed", context)

    def test_a_payload_without_an_event_prints_nothing(self):
        self.assertIsNone(handle_hermes({"session_id": SESSION}, self.home, store=self.store))

    def test_a_payload_that_is_not_an_object_prints_nothing(self):
        self.assertIsNone(handle_hermes([], self.home, store=self.store))

    def test_an_event_hermes_does_not_project_on_prints_nothing(self):
        self.assertIsNone(handle_hermes(self.payload("pre_tool_call"), self.home, store=self.store))

    def test_a_failed_projection_becomes_a_context_naming_the_failure(self):
        (self.ledgers / "items.jsonl").unlink()
        output = handle_hermes(self.payload(), self.home, store=self.store)
        self.assertIn("projection failed", output["context"])
        self.assertIn(str(self.body), output["context"])
        self.assertFalse((self.ledgers / "deliveries.jsonl").exists())

    def test_the_entry_reads_hermes_payloads_from_standard_input(self):
        home = Path(self.folder.name) / "hermes"
        home.mkdir()
        store_path = store(
            home,
            [session()],
            [{"content": "Keep the public API unchanged."}],
        )
        self.assertEqual(store_path.name, "state.db")
        stdin, stdout = io.StringIO(json.dumps(self.payload())), io.StringIO()
        old_env, old_stdin = os.environ.copy(), os.sys.stdin
        os.environ.update(SYMPHRON_HOME=str(self.home), HERMES_HOME=str(home))
        os.sys.stdin = stdin
        try:
            with redirect_stdout(stdout):
                self.assertEqual(main(["hook", "hermes"]), 0)
        finally:
            os.sys.stdin = old_stdin
            os.environ.clear()
            os.environ.update(old_env)
        printed = json.loads(stdout.getvalue())
        self.assertIn("Keep the public API unchanged.", printed["context"])


if __name__ == "__main__":
    unittest.main()
