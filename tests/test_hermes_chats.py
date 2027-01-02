"""Private chats of Hermes that a record names: who is served, what is shown there and what the
check says of the others; invented records only."""

import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest import mock

from hermes_store import SESSION, session, store

from symphron.cli import main
from symphron.delivery import handle_hermes
from symphron.extraction import UnknownFormat, hermes_chat
from symphron.install import check
from symphron.record import ConfigFault, Ledgers, add, adopt, entries, records

BODY = """### D-1 · decision · active

- Words: 「Answer in one sentence.」
"""
CHAT = "weixin:peer-1"


def chat(number="1", **more):
    peer = f"peer-{number}"
    stated = {"source": "weixin", "chat_type": "dm", "chat_id": peer, "user_id": peer}
    return session(**(stated | more))


class HermesChats(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.home, self.body = self.root / "symphron", self.root / "record.md"
        self.home.mkdir()
        self.body.write_text(BODY, encoding="utf-8")
        self.ledgers = Ledgers(self.home / "records" / "invented")
        adopt(self.ledgers, self.body, "2031-01-02T03:00:00Z")
        add(
            self.ledgers,
            self.body,
            id="D-2",
            level="decision",
            fields=["Words=「Ship the project on Friday.」"],
            applies=[str(self.root / "work")],
            by={"person": True},
            now="2031-01-02T03:00:00Z",
        )
        self.declare()

    def declare(self, chats=(CHAT,), name="invented", until="2099-12-31", more=""):
        self.table = (
            f'[[record]]\nname = "{name}"\nbody = "{self.body}"\nscope = ["{self.root}/{name}"]\n'
            f'chats = {json.dumps(list(chats))}\nuntil = "{until}"\n'
        )
        (self.home / "config.toml").write_text(self.table + more, encoding="utf-8")

    def turn(self, *rows, event="pre_llm_call", message="hello", ident=SESSION):
        path = self.root / "state.db"
        path.unlink(missing_ok=True)
        said = {"content": "Said in the chat.", "session_id": ident}
        self.store = store(self.root, rows, [said])
        extra = {"is_first_turn": True, "user_message": message}
        payload = {"hook_event_name": event, "session_id": ident, "cwd": "/own", "extra": extra}
        output = handle_hermes(payload, self.home, store=self.store, today="2031-01-02")
        return (output or {}).get("context") or ""

    def words(self):
        path = self.ledgers / "words.jsonl"
        return [entry["text"] for entry in entries(path)] if path.exists() else []

    def test_a_named_private_chat_is_served_and_stored(self):
        self.assertIn("- D-1 ", self.turn(chat()))
        self.turn(chat(), event="post_llm_call")
        self.assertEqual(self.words(), ["Said in the chat."])

    def test_a_new_session_of_the_chat_is_served(self):
        self.assertIn("- D-1 ", self.turn(chat(session_id="another"), ident="another"))

    def test_the_items_of_a_project_follow_the_directory_and_the_prompt(self):
        text = self.turn(chat(), message="hello")
        self.assertIn("- D-1 ", text)
        self.assertNotIn("Ship the project", text)
        self.assertIn("1 item not selected", text)
        for message in ("", None, 5):
            with self.subTest(message=message):
                text = self.turn(chat(), message=message)
                self.assertIn("- D-1 ", text)
                self.assertIn("Ship the project", text)
                self.assertNotIn("not selected", text)
        for path in (f"{self.root}/work/app", f"{self.root}/"):
            with self.subTest(path=path):
                text = self.turn(chat(), message=f"look into {path}")
                self.assertIn("Ship the project", text)
        text = self.turn(chat(), message=f"look into {str(self.root)[1:]}/work")
        self.assertNotIn("Ship the project", text)

    def test_nobody_else_is_served(self):
        for row in (
            chat("2"),
            chat(source="wecom"),
            chat(chat_type="group"),
            chat(chat_type=None),
            chat(chat_id=None),
            chat(user_id="somebody"),
            chat(source="slack"),
        ):
            with self.subTest(row=row):
                text = self.turn(row)
                self.assertNotIn("D-1", text)
                self.assertNotIn("peer-", text)
                self.assertNotIn("chats", text)
                self.turn(row, event="post_llm_call")
        self.assertEqual(self.words(), [])

    def test_a_channel_that_was_not_looked_at_is_refused(self):
        self.declare(chats=("slack:peer-1",))
        with self.assertRaisesRegex(ConfigFault, "slack.* wecom, weixin"):
            records(self.home, date(2031, 1, 2))
        self.declare()
        self.turn(chat(source="slack"))
        self.assertIsNone(hermes_chat(self.store, SESSION))

    def test_a_record_without_a_scope_serves_the_chat_it_names(self):
        table = self.table.replace(f'scope = ["{self.root}/invented"]', 'sessions = ["another"]')
        self.assertNotEqual(table, self.table)
        (self.home / "config.toml").write_text(table, encoding="utf-8")
        self.assertIn("- D-1 ", self.turn(chat()))

    def test_a_directory_decides_before_the_chat(self):
        self.assertNotIn("D-1", self.turn(chat(cwd="/another/place")))

    def test_an_expired_record_serves_no_chat(self):
        self.declare(until="2030-12-31")
        self.assertEqual(self.turn(chat()), "")

        table = self.table
        self.declare(chats=("weixin:peer-9",), name="second", more=table)
        self.assertNotIn("D-1", self.turn(chat()))

    def test_a_configuration_that_cannot_be_used_names_nothing_to_a_chat(self):
        for wrong in ('["weixin"]', "5"):
            table = self.table.replace(json.dumps([CHAT]), wrong)
            (self.home / "config.toml").write_text(table, encoding="utf-8")
            for row in (chat("2"), chat("2", chat_type="group")):
                text = self.turn(row)
                self.assertIn("configuration cannot be used", text)
                for told in ("--check", "config.toml", "chats", "weixin", str(self.home)):
                    self.assertNotIn(told, text)

    def test_a_locked_store_is_an_error_and_no_foreign_chat(self):
        self.turn(chat())
        holder = sqlite3.connect(self.store, isolation_level=None)
        self.addCleanup(holder.close)
        holder.execute("BEGIN EXCLUSIVE")
        with self.assertRaises(sqlite3.Error):
            hermes_chat(self.store, SESSION)

    def test_without_a_store_and_a_directory_nothing_is_served(self):
        payload = {"hook_event_name": "pre_llm_call", "session_id": SESSION}
        absent = self.root / "absent.db"
        self.assertIsNone(handle_hermes(payload, self.home, store=absent, today="2031-01-02"))

    def test_a_store_without_the_columns_names_no_chat(self):
        self.turn(chat())
        with sqlite3.connect(self.store) as db:
            db.execute("ALTER TABLE sessions DROP COLUMN chat_id")
        db.close()
        payload = {"hook_event_name": "pre_llm_call", "session_id": SESSION}
        self.assertIsNone(handle_hermes(payload, self.home, store=self.store, today="2031-01-02"))

    def test_a_value_of_another_shape_is_refused(self):
        for wrong in ('"weixin:peer-1"', "[5]", '["weixin"]', '[":peer-1"]', '["weixin:"]'):
            with self.subTest(wrong=wrong):
                table = self.table.replace(json.dumps([CHAT]), wrong)
                (self.home / "config.toml").write_text(table, encoding="utf-8")
                with self.assertRaisesRegex(ConfigFault, "'invented' has a `chats`"):
                    records(self.home, date(2031, 1, 2))

    def test_two_records_in_force_never_name_one_chat(self):
        first = self.table
        self.declare(name="second")
        second = self.table
        both = self.home / "config.toml"
        both.write_text(first + second, encoding="utf-8")
        with self.assertRaisesRegex(ConfigFault, f"{CHAT} is listed by records 'invented' and"):
            records(self.home, date(2031, 1, 2))
        both.write_text(first.replace("2099", "2030") + second, encoding="utf-8")
        self.assertEqual(len(records(self.home, date(2031, 1, 2))), 2)

    def test_an_unknown_display_kind_in_a_direct_chat_is_a_chats_fault(self):
        hermes = self.root / ".hermes"
        hermes.mkdir()
        store(hermes, [chat()], [{"content": "?", "display_kind": "hologram"}])
        report = check(self.root, self.home)
        self.assertIn("hologram", report.chats_fault or "")

    def test_the_check_lists_the_chats_that_no_record_serves(self):
        hermes = self.root / ".hermes"
        hermes.mkdir()
        rows = [
            chat(),
            chat("2", session_id="b"),
            chat("2", session_id="c"),
            chat("3", cwd="/x", session_id="d"),
        ]
        rows += [chat("4", chat_type="group", session_id="e"), chat("5", session_id="f")]
        rows += [
            chat("6", session_id="old"),
            chat("6", user_id="system:handoff", session_id="g"),
        ]
        said = [
            {"content": "One.", "session_id": ident}
            for ident in (SESSION, "b", "c", "d", "e", "old", "g")
        ]
        said += [
            {"content": "[a job ended]", "session_id": "b", "display_kind": "hidden"},
            {"content": "[a job ended]", "session_id": "f", "display_kind": "hidden"},
            {"content": "[summary]", "session_id": "b", "_compressed_summary": 1},
            {"content": "Overheard.", "session_id": "b", "observed": 1},
            *({"content": "Twice.", "session_id": "c", "message_uid": "m-copy"} for _ in "ab"),
            {"content": "An answer.", "session_id": "b", "role": "assistant"},
        ]
        store(hermes, rows, said)
        self.assertEqual(
            [(chat.chat, chat.typed, chat.own) for chat in check(self.root, self.home).chats],
            [("weixin:peer-2", 3, True), ("weixin:peer-6", 2, False)],
        )
        out = io.StringIO()
        with (
            mock.patch.dict(
                "os.environ", {"HOME": str(self.root), "SYMPHRON_HOME": str(self.home)}
            ),
            redirect_stdout(out),
        ):
            main(["install", "--check"])
            main(["record", "status"])
        self.assertIn("weixin:peer-2: 3 messages, served by no record", out.getvalue())
        self.assertIn(f"chats: {CHAT}", out.getvalue())
        self.assertIn("weixin:peer-6: 2 messages; no record can serve it", out.getvalue())
        self.declare(chats=(CHAT, "weixin:peer-2", "weixin:peer-6"))
        self.assertEqual(len(check(self.root, self.home).chats), 1)
        self.declare(until="2020-12-31")
        self.assertEqual(len(check(self.root, self.home).chats), 3)
        with mock.patch("symphron.install.check.hermes_chats", side_effect=sqlite3.Error("odd")):
            self.assertEqual(check(self.root, self.home).chats_fault, "odd")
        with mock.patch(
            "symphron.install.check.hermes_chats", side_effect=UnknownFormat("odd shape")
        ):
            self.assertEqual(check(self.root, self.home).chats_fault, "odd shape")
        (hermes / "state.db").unlink()
        self.assertEqual(check(self.root, self.home).chats, ())


if __name__ == "__main__":
    unittest.main()
