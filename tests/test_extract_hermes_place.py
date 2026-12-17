"""A Hermes store read again from the place the previous read of one session stopped at, on
invented rows."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hermes_store import SESSION, append, clarify, response, session, store

from symphron.extraction import UnknownFormat, extract_hermes, read_hermes


class _Cursor:
    """A cursor that records how many rows each fetchall returns."""

    def __init__(self, inner, sizes):
        self._inner, self._sizes = inner, sizes

    def __iter__(self):
        return self

    def __next__(self):
        return next(self._inner)

    def fetchall(self):
        rows = self._inner.fetchall()
        self._sizes.append(len(rows))
        return rows

    def __getattr__(self, name):
        return getattr(self._inner, name)


class _Proxy:
    """A connection that records every statement and fetchall size, and refuses more bound
    values than an old SQLite build allows."""

    def __init__(self, inner):
        object.__setattr__(self, "_inner", inner)
        object.__setattr__(self, "_statements", [])
        object.__setattr__(self, "_fetchall_sizes", [])

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def __setattr__(self, name, value):
        setattr(self._inner, name, value)

    def execute(self, sql, params=()):
        self._statements.append(sql)
        if len(params) > 999:
            raise sqlite3.OperationalError("too many SQL variables")
        return _Cursor(self._inner.execute(sql, params), self._fetchall_sizes)


class ReadFromAPlace(unittest.TestCase):
    """A store read again from the place the previous read of one session stopped at."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.folder.cleanup()

    def build(self, sessions, messages):
        return store(self.folder.name, sessions, messages)

    def test_a_store_that_grew_returns_only_its_new_messages(self):
        path = self.build([session()], [{"content": "First."}])

        first = read_hermes(path, SESSION)
        self.assertEqual([m.text for m in first.messages], ["First."])

        append(path, [{"content": "Second."}])
        second = read_hermes(path, SESSION, first.place)
        self.assertEqual([m.text for m in second.messages], ["Second."])

    def test_the_place_holds_the_last_row_read(self):
        path = self.build([session()], [{"content": "One."}, {"content": "Two."}])

        first = read_hermes(path, SESSION)
        self.assertEqual(first.place["through"], 2)

        append(path, [{"content": "Three."}])
        self.assertEqual(read_hermes(path, SESSION, first.place).place["through"], 3)

    def test_rows_of_another_session_do_not_hide_this_sessions_new_rows(self):
        path = self.build(
            [session(), session("cli", "sess-2")],
            [{"content": "Mine."}, {"content": "Theirs.", "session_id": "sess-2"}],
        )
        first = read_hermes(path, SESSION)
        self.assertEqual([m.text for m in first.messages], ["Mine."])

        append(path, [{"content": "Theirs again.", "session_id": "sess-2"}])
        self.assertEqual(read_hermes(path, SESSION, first.place).messages, [])
        self.assertEqual(
            [m.text for m in read_hermes(path, "sess-2").messages], ["Theirs.", "Theirs again."]
        )

    def test_a_copy_of_an_ancestor_message_is_not_returned_again(self):
        branch = session("desktop", "sess-2", model_config=json.dumps({"_branched_from": SESSION}))
        path = self.build(
            [session(), branch],
            [
                {"content": "Rename the module.", "message_uid": "uid-a"},
                {"content": "Earlier.", "session_id": "sess-2"},
            ],
        )
        first = read_hermes(path, "sess-2")
        self.assertEqual([m.text for m in first.messages], ["Earlier."])

        append(
            path,
            [
                {
                    "session_id": "sess-2",
                    "message_uid": "uid-a",
                    "content": "Rename the module.",
                }
            ],
        )
        self.assertEqual(read_hermes(path, "sess-2", first.place).messages, [])

    def test_a_copys_text_that_differs_from_the_one_stored_stops_the_read(self):
        branch = session("desktop", "sess-2", model_config=json.dumps({"_branched_from": SESSION}))
        path = self.build(
            [session(), branch],
            [{"content": "Rename the module.", "message_uid": "uid-a"}],
        )
        first = read_hermes(path, "sess-2")
        self.assertEqual(first.messages, [])

        append(path, [{"session_id": "sess-2", "message_uid": "uid-a", "content": "Delete it."}])
        with self.assertRaises(UnknownFormat):
            read_hermes(path, "sess-2", first.place)

    def test_a_row_of_a_role_the_criteria_do_not_know_stops_the_read(self):
        path = self.build([session()], [{"content": "First."}])
        first = read_hermes(path, SESSION)

        append(path, [{"content": "Typed here?", "role": "User"}])
        with self.assertRaises(UnknownFormat) as raised:
            read_hermes(path, SESSION, first.place)
        self.assertIn("User", str(raised.exception))

    def test_an_answer_stored_since_the_last_read_comes_with_its_question(self):
        path = self.build([session()], [{"content": "First."}])
        first = read_hermes(path, SESSION)

        append(
            path,
            [
                {
                    "role": "tool",
                    "tool_name": "clarify",
                    "content": clarify(response("Keep it?", "answered", "Yes.")),
                    "message_uid": "uid-q1",
                }
            ],
        )
        second = read_hermes(path, SESSION, first.place)
        self.assertEqual(
            [(m.source, m.text, m.question) for m in second.messages],
            [("control", "Yes.", "Keep it?")],
        )

    def test_a_row_changed_in_place_is_not_read_again(self):
        path = self.build(
            [session()], [{"content": "Keep the public API unchanged.", "message_uid": "uid-a"}]
        )
        first = read_hermes(path, SESSION)
        self.assertEqual([m.text for m in first.messages], ["Keep the public API unchanged."])

        db = sqlite3.connect(path)
        try:
            db.execute("UPDATE messages SET active = 0, compacted = 1, observed = 1")
            db.commit()
        finally:
            db.close()
        second = read_hermes(path, SESSION, first.place)
        self.assertEqual(second.messages, [])
        self.assertEqual(second.place, first.place)

    def test_a_new_row_without_a_message_uid_stops_the_read(self):
        path = self.build([session()], [{"content": "First."}])
        first = read_hermes(path, SESSION)

        append(path, [{"content": "Second.", "message_uid": None}])
        with self.assertRaises(UnknownFormat) as raised:
            read_hermes(path, SESSION, first.place)
        self.assertIn("message uid", str(raised.exception))

    def test_a_read_past_its_deadline_stops_at_a_message_boundary(self):
        path = self.build(
            [session()],
            [{"content": "One."}, {"content": "Two."}, {"content": "Three."}],
        )

        first = read_hermes(path, SESSION, deadline=0.0)
        self.assertEqual([m.text for m in first.messages], ["One."])
        self.assertFalse(first.reached_end)
        self.assertEqual(first.remaining, 2)
        self.assertEqual(first.place["through"], 1)

        second = read_hermes(path, SESSION, first.place, deadline=0.0)
        self.assertEqual([m.text for m in second.messages], ["Two."])

    def test_a_new_copy_of_a_message_already_returned_is_not_returned_again(self):
        path = self.build([session()], [{"content": "Rename the module.", "message_uid": "uid-a"}])
        first = read_hermes(path, SESSION)
        self.assertEqual([m.text for m in first.messages], ["Rename the module."])

        append(path, [{"content": "Rename the module.", "message_uid": "uid-a", "active": 1}])
        second = read_hermes(path, SESSION, first.place)
        self.assertEqual(second.messages, [])
        self.assertEqual(second.place["through"], 2)

    def test_a_new_copy_after_the_old_row_was_marked_observed_is_not_returned_again(self):
        path = self.build([session()], [{"content": "Rename the module.", "message_uid": "uid-a"}])
        first = read_hermes(path, SESSION)
        self.assertEqual([m.text for m in first.messages], ["Rename the module."])

        db = sqlite3.connect(path)
        try:
            db.execute("UPDATE messages SET observed = 1, active = 0")
            db.commit()
        finally:
            db.close()
        append(path, [{"content": "Rename the module.", "message_uid": "uid-a", "active": 1}])
        second = read_hermes(path, SESSION, first.place)
        self.assertEqual(second.messages, [])
        self.assertEqual(second.place["through"], 2)

    def test_a_read_past_its_deadline_does_not_fetch_the_rows_it_leaves(self):
        path = self.build(
            [session()], [{"content": "One."}, {"content": "Two."}, {"content": "Three."}]
        )
        real_connect = sqlite3.connect
        connections = []

        def connect(*args, **named):
            proxy = _Proxy(real_connect(*args, **named))
            connections.append(proxy)
            return proxy

        with mock.patch.object(sqlite3, "connect", connect):
            first = read_hermes(path, SESSION, deadline=0.0)

        self.assertEqual([m.text for m in first.messages], ["One."])
        self.assertTrue(connections)
        for proxy in connections:
            self.assertTrue(all(size <= 1 for size in proxy._fetchall_sizes))

    def test_a_deep_branch_chain_binds_within_the_variable_limit(self):
        sessions = [session()]
        parent = SESSION
        for number in range(1000):
            sid = f"sess-{number}"
            sessions.append(
                session(session_id=sid, model_config=json.dumps({"_branched_from": parent}))
            )
            parent = sid
        path = self.build(sessions, [{"session_id": parent, "content": "Deep."}])
        real_connect = sqlite3.connect
        connections = []

        def connect(*args, **named):
            proxy = _Proxy(real_connect(*args, **named))
            connections.append(proxy)
            return proxy

        with mock.patch.object(sqlite3, "connect", connect):
            read = read_hermes(path, parent)

        self.assertEqual([m.text for m in read.messages], ["Deep."])
        self.assertTrue(connections)

    def test_a_file_that_is_not_a_database_stops_the_read_with_unknown_format(self):
        path = Path(self.folder.name) / "state.db"
        path.write_text("not a database", encoding="utf-8")

        with self.assertRaises(UnknownFormat):
            read_hermes(path, SESSION)
        with self.assertRaises(UnknownFormat):
            extract_hermes(path)

    def test_uids_are_bound_in_bounded_chunks(self):
        path = self.build(
            [session()], [{"content": f"Message {number}."} for number in range(1100)]
        )
        real_connect = sqlite3.connect
        connections = []

        def connect(*args, **named):
            proxy = _Proxy(real_connect(*args, **named))
            connections.append(proxy)
            return proxy

        with mock.patch.object(sqlite3, "connect", connect):
            read = read_hermes(path, SESSION)

        self.assertEqual(len(read.messages), 1100)
        self.assertEqual(read.messages[-1].text, "Message 1099.")
        self.assertTrue(connections)

    def test_sessions_rows_and_copies_are_read_in_one_transaction(self):
        path = self.build([session()], [{"content": "First."}])
        real_connect = sqlite3.connect
        connections = []

        def connect(*args, **named):
            proxy = _Proxy(real_connect(*args, **named))
            connections.append(proxy)
            return proxy

        with mock.patch.object(sqlite3, "connect", connect):
            extract_hermes(path)
            read_hermes(path, SESSION)

        for proxy in connections:
            self.assertEqual(proxy._statements[0].strip().upper(), "BEGIN")


if __name__ == "__main__":
    unittest.main()
