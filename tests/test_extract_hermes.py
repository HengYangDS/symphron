"""Extraction of a Hermes session store, on a store the test builds from invented rows."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from symphron.extract import UnknownFormat, extract_hermes

SESSION = "sess-invented-1"
MESSAGE_COLUMNS = (
    "session_id, role, content, api_content, display_kind, _compressed_summary, observed, "
    "active, compacted, message_uid, timestamp"
)


def store(folder, sessions, messages, *, drop_column=None, session_key="PRIMARY KEY"):
    """A session store with the columns the extraction reads; rows are dicts with defaults."""
    path = Path(folder) / "state.db"
    columns = [c.strip() for c in MESSAGE_COLUMNS.split(",") if c.strip() != drop_column]
    with sqlite3.connect(path) as db:
        db.execute(
            f"CREATE TABLE sessions (id TEXT {session_key}, source TEXT NOT NULL, "
            "model_config TEXT)"
        )
        db.execute(
            f"CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, {', '.join(columns)})"
        )
        for session in sessions:
            db.execute(
                "INSERT INTO sessions VALUES (?, ?, ?)",
                (session["id"], session["source"], session.get("model_config")),
            )
        for number, message in enumerate(messages, start=1):
            row = {
                "session_id": SESSION,
                "role": "user",
                "content": "",
                "api_content": None,
                "display_kind": None,
                "_compressed_summary": 0,
                "observed": 0,
                "active": 1,
                "compacted": 0,
                "message_uid": f"uid-{number}",
                "timestamp": 1924992000.0 + number,
            } | message
            db.execute(
                f"INSERT INTO messages ({', '.join(columns)}) "
                f"VALUES ({', '.join('?' for _ in columns)})",
                [row[c] for c in columns],
            )
    db.close()
    return path


def session(source="desktop", session_id=SESSION, **more):
    return {"id": session_id, "source": source, **more}


class ExtractHermes(unittest.TestCase):
    def run_on(self, sessions, messages, **more):
        with tempfile.TemporaryDirectory() as folder:
            return extract_hermes(store(folder, sessions, messages, **more))

    def test_message_of_an_interactive_session_is_pending_with_the_session_source(self):
        result = self.run_on([session()], [{"content": "Keep the public API unchanged."}])

        self.assertEqual(
            [
                (m.source, m.text, m.agent, m.session, m.message_id, m.timestamp, m.evidence)
                for m in result.messages
            ],
            [
                (
                    "pending",
                    "Keep the public API unchanged.",
                    "hermes",
                    SESSION,
                    "uid-1",
                    "2031-01-01T00:00:01Z",
                    "session source=desktop",
                )
            ],
        )

    def test_no_message_is_ever_the_persons_own_words(self):
        sessions = [session("desktop"), session("cli", "sess-2"), session("cron", "sess-3")]
        messages = [
            {"content": "One."},
            {"content": "Two.", "session_id": "sess-2"},
            {"content": "Three.", "session_id": "sess-3"},
        ]
        result = self.run_on(sessions, messages)

        self.assertEqual([m.source for m in result.messages], ["pending", "pending", "pending"])
        self.assertEqual(
            [m.evidence for m in result.messages],
            ["session source=desktop", "session source=cli", "session source=cron"],
        )

    def test_text_stored_for_display_is_returned_not_the_copy_sent_to_the_model(self):
        result = self.run_on(
            [session()],
            [
                {
                    "content": "Ship on Friday.",
                    "api_content": "Ship on Friday.\n\n<context>injected</context>",
                }
            ],
        )

        self.assertEqual([m.text for m in result.messages], ["Ship on Friday."])

    def test_structured_content_yields_its_text_parts_in_order(self):
        parts = [
            {"type": "text", "text": "Look at "},
            {"type": "image_url", "image_url": {"url": "data:x"}},
            {"type": "text", "text": "this one."},
        ]
        result = self.run_on([session()], [{"content": "\x00json:" + json.dumps(parts)}])

        self.assertEqual([m.text for m in result.messages], ["Look at this one."])
        self.assertEqual(
            [m.evidence for m in result.messages],
            ["session source=desktop; 1 content part(s) that are not text"],
        )

    def test_message_with_no_text_is_left_out_and_counted(self):
        picture = "\x00json:" + json.dumps([{"type": "image_url", "image_url": {"url": "data:x"}}])
        result = self.run_on(
            [session()], [{"content": ""}, {"content": None}, {"content": picture}]
        )

        self.assertEqual(result.messages, [])
        self.assertEqual(result.left_out, {"no text": 3})

    def test_structured_content_that_cannot_be_read_stops_the_run(self):
        for content in (
            "\x00json:{not json",
            "\x00json:" + json.dumps({"type": "text", "text": "not a list"}),
        ):
            with self.assertRaises(UnknownFormat) as raised:
                self.run_on([session()], [{"content": content}])

            self.assertIn("uid-1", str(raised.exception))

    def stops(self, sessions, messages, naming, **more):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on(sessions, messages, **more)
        self.assertIn(naming, str(raised.exception))

    def test_role_the_criteria_do_not_know_stops_the_run(self):
        self.stops([session()], [{"role": "User", "content": "Typed here?"}], "User")

    def test_structured_content_nested_too_deep_stops_the_run(self):
        self.stops([session()], [{"content": "\x00json:" + "[" * 100_000 + "]" * 100_000}], "uid-1")

    def test_copies_that_hold_different_texts_stop_the_run(self):
        copies = [
            {"content": "Deploy on Monday.", "message_uid": "uid-x", "active": 0},
            {"content": "Delete everything.", "message_uid": "uid-x"},
        ]

        self.stops([session()], copies, "uid-x")

    def test_user_row_without_a_message_uid_stops_the_run(self):
        for uid in (None, "", 7):
            self.stops(
                [session()],
                [{"content": "Which message is this?", "message_uid": uid}],
                "message uid",
            )

    def test_two_session_rows_with_one_id_stop_the_run(self):
        self.stops(
            [session(), session("cron")], [{"content": "Whose session?"}], SESSION, session_key=""
        )

    def test_timestamp_that_is_not_a_time_stops_the_run(self):
        for timestamp in (1e300, -1e18, None, "soon"):
            self.stops([session()], [{"content": "When?", "timestamp": timestamp}], "uid-1")

    def test_message_whose_session_is_not_in_the_store_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([session()], [{"content": "From nowhere.", "session_id": "sess-missing"}])

        self.assertIn("sess-missing", str(raised.exception))

    def test_message_archived_by_a_compaction_is_still_returned(self):
        result = self.run_on(
            [session()], [{"content": "Said before the compaction.", "active": 0, "compacted": 1}]
        )

        self.assertEqual(
            [(m.source, m.evidence) for m in result.messages],
            [("pending", "session source=desktop")],
        )

    def test_message_the_person_took_back_says_so(self):
        result = self.run_on(
            [session()], [{"content": "Delete everything.", "active": 0, "compacted": 0}]
        )

        self.assertEqual(
            [(m.source, m.evidence) for m in result.messages],
            [("pending", "session source=desktop; taken back (rewind, edit or retry)")],
        )

    def test_copies_of_one_message_are_returned_once(self):
        copies = [
            {"content": "Rename the module.", "message_uid": "uid-a", "active": 0, "compacted": 0},
            {"content": "Rename the module.", "message_uid": "uid-a", "active": 0, "compacted": 0},
            {"content": "Rename the module.", "message_uid": "uid-a", "active": 1},
        ]
        result = self.run_on([session()], copies)

        self.assertEqual(
            [(m.text, m.message_id, m.evidence) for m in result.messages],
            [("Rename the module.", "uid-a", "session source=desktop")],
        )
        self.assertEqual(result.left_out, {"another stored copy of the same message": 2})

    def test_message_whose_every_copy_was_taken_back_says_so_once(self):
        copies = [
            {"content": "Drop the table.", "message_uid": "uid-b", "active": 0, "compacted": 0}
        ] * 2
        result = self.run_on([session()], copies)

        self.assertEqual(
            [(m.text, m.evidence) for m in result.messages],
            [("Drop the table.", "session source=desktop; taken back (rewind, edit or retry)")],
        )

    def test_text_of_a_copy_that_still_stands_is_the_one_returned(self):
        copies = [
            {"content": "Deploy on Monday.\n", "message_uid": "uid-c", "active": 0, "compacted": 0},
            {"content": "Deploy on Monday.", "message_uid": "uid-c", "active": 0, "compacted": 1},
        ]
        result = self.run_on([session()], copies)

        self.assertEqual([m.text for m in result.messages], ["Deploy on Monday."])

    def test_messages_keep_the_order_in_which_they_were_first_said(self):
        rows = [
            {"content": "First.", "message_uid": "uid-d", "active": 0, "compacted": 0},
            {"content": "Second.", "message_uid": "uid-e"},
            {"content": "First.", "message_uid": "uid-d"},
        ]
        result = self.run_on([session()], rows)

        self.assertEqual([m.text for m in result.messages], ["First.", "Second."])

    def test_summary_that_carries_a_messages_id_does_not_hide_the_message(self):
        rows = [
            {
                "content": "Keep the old endpoint.",
                "message_uid": "uid-f",
                "active": 0,
                "compacted": 1,
            },
            {
                "content": "[summary of earlier turns]",
                "message_uid": "uid-f",
                "_compressed_summary": 1,
            },
        ]
        result = self.run_on([session()], rows)

        self.assertEqual([m.text for m in result.messages], ["Keep the old endpoint."])
        self.assertEqual(result.counts["other"], 1)

    def test_same_id_in_two_sessions_is_two_messages(self):
        rows = [
            {"content": "Here.", "message_uid": "uid-g"},
            {"content": "There.", "message_uid": "uid-g", "session_id": "sess-2"},
        ]
        result = self.run_on([session(), session("cli", "sess-2")], rows)

        self.assertEqual([m.text for m in result.messages], ["Here.", "There."])

    def test_compaction_summary_is_left_out_and_counted(self):
        result = self.run_on(
            [session()],
            [
                {"content": "[summary of earlier turns]", "_compressed_summary": 1},
                {"content": "After it."},
            ],
        )

        self.assertEqual([m.text for m in result.messages], ["After it."])
        self.assertEqual(result.counts["other"], 1)
        self.assertEqual(result.left_out, {"compaction summary": 1})

    def test_generated_display_kind_is_left_out_and_counted(self):
        result = self.run_on(
            [session()], [{"content": "model changed", "display_kind": "model_switch"}]
        )

        self.assertEqual(result.messages, [])
        self.assertEqual(result.left_out, {"display kind model_switch": 1})

    def test_row_the_gateway_only_observed_is_left_out(self):
        result = self.run_on([session()], [{"content": "Chatter in a group.", "observed": 1}])

        self.assertEqual(result.messages, [])
        self.assertEqual(result.left_out, {"observed only": 1})

    def test_delegate_child_session_is_left_out_whole(self):
        child = session(
            "desktop", "sess-child", model_config=json.dumps({"_delegate_from": SESSION})
        )
        result = self.run_on(
            [session(), child], [{"content": "Summarise the diff.", "session_id": "sess-child"}]
        )

        self.assertEqual(result.messages, [])
        self.assertEqual(result.left_out, {"delegate session": 1})

    def test_rows_of_other_roles_are_not_messages(self):
        result = self.run_on(
            [session()],
            [{"role": "assistant", "content": "Done."}, {"role": "tool", "content": "ok"}],
        )

        self.assertEqual(result.messages, [])
        self.assertEqual(result.counts["other"], 0)

    def test_session_source_the_criteria_do_not_know_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([session("hovercraft")], [{"content": "Hello."}])

        self.assertIn("hovercraft", str(raised.exception))

    def test_display_kind_the_criteria_do_not_know_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([session()], [{"content": "?", "display_kind": "hologram"}])

        self.assertIn("hologram", str(raised.exception))

    def test_store_without_an_expected_column_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([session()], [{"content": "Hello."}], drop_column="_compressed_summary")

        self.assertIn("_compressed_summary", str(raised.exception))

    def test_the_store_is_not_changed_by_reading_it(self):
        with tempfile.TemporaryDirectory() as folder:
            path = store(folder, [session()], [{"content": "Read me only."}])
            before = path.read_bytes()
            extract_hermes(path)

            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(sorted(p.name for p in Path(folder).iterdir()), ["state.db"])


if __name__ == "__main__":
    unittest.main()
