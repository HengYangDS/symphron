"""Extraction of a Hermes session store's user messages, on invented rows."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from hermes_store import (
    SESSION,
    HermesStore,
    append,
    clarify,
    response,
    session,
    store,
)

from symphron.extraction import UnknownFormat, extract_hermes, read_hermes


class ExtractHermes(HermesStore):
    def test_message_of_an_interactive_session_is_pending_with_the_session_source(self):
        result = self.run_on([session()], [{"content": "Keep the public API unchanged."}])

        self.assertEqual(
            [
                (
                    m.source,
                    m.text,
                    m.agent,
                    m.session,
                    m.message_id,
                    m.timestamp,
                    m.evidence,
                )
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
        sessions = [
            session("desktop"),
            session("cli", "sess-2"),
            session("cron", "sess-3"),
        ]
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

    def test_role_the_criteria_do_not_know_stops_the_run(self):
        self.stops([session()], [{"role": "User", "content": "Typed here?"}], "User")

    def test_structured_content_nested_too_deep_stops_the_run(self):
        self.stops(
            [session()],
            [{"content": "\x00json:" + "[" * 100_000 + "]" * 100_000}],
            "uid-1",
        )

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
            [session(), session("cron")],
            [{"content": "Whose session?"}],
            SESSION,
            session_key="",
        )

    def test_timestamp_that_is_not_a_time_stops_the_run(self):
        for timestamp in (1e300, -1e18, None, "soon"):
            self.stops([session()], [{"content": "When?", "timestamp": timestamp}], "uid-1")

    def test_message_whose_session_is_not_in_the_store_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on(
                [session()],
                [{"content": "From nowhere.", "session_id": "sess-missing"}],
            )

        self.assertIn("sess-missing", str(raised.exception))

    def test_message_archived_by_a_compaction_is_still_returned(self):
        result = self.run_on(
            [session()],
            [{"content": "Said before the compaction.", "active": 0, "compacted": 1}],
        )

        self.assertEqual(
            [(m.source, m.evidence) for m in result.messages],
            [("pending", "session source=desktop")],
        )

    def test_message_the_person_took_back_says_so(self):
        result = self.run_on(
            [session()],
            [{"content": "Delete everything.", "active": 0, "compacted": 0}],
        )

        self.assertEqual(
            [(m.source, m.evidence) for m in result.messages],
            [("pending", "session source=desktop; taken back (rewind, edit or retry)")],
        )

    def test_copies_of_one_message_are_returned_once(self):
        copies = [
            {
                "content": "Rename the module.",
                "message_uid": "uid-a",
                "active": 0,
                "compacted": 0,
            },
            {
                "content": "Rename the module.",
                "message_uid": "uid-a",
                "active": 0,
                "compacted": 0,
            },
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
            {
                "content": "Drop the table.",
                "message_uid": "uid-b",
                "active": 0,
                "compacted": 0,
            }
        ] * 2
        result = self.run_on([session()], copies)

        self.assertEqual(
            [(m.text, m.evidence) for m in result.messages],
            [
                (
                    "Drop the table.",
                    "session source=desktop; taken back (rewind, edit or retry)",
                )
            ],
        )

    def test_text_of_a_copy_that_still_stands_is_the_one_returned(self):
        copies = [
            {
                "content": "Deploy on Monday.\n",
                "message_uid": "uid-c",
                "active": 0,
                "compacted": 0,
            },
            {
                "content": "Deploy on Monday.",
                "message_uid": "uid-c",
                "active": 0,
                "compacted": 1,
            },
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
            "desktop",
            "sess-child",
            model_config=json.dumps({"_delegate_from": SESSION}),
        )
        result = self.run_on(
            [session(), child],
            [{"content": "Summarise the diff.", "session_id": "sess-child"}],
        )

        self.assertEqual(result.messages, [])
        self.assertEqual(result.left_out, {"delegate session": 1})

    def test_rows_of_other_roles_are_not_messages(self):
        result = self.run_on(
            [session()],
            [
                {"role": "assistant", "content": "Done."},
                {"role": "tool", "content": "ok"},
            ],
        )

        self.assertEqual(result.messages, [])
        self.assertEqual(result.counts["other"], 0)

    def test_a_session_meta_row_the_client_wrote_is_not_a_message(self):
        result = self.run_on([session()], [{"role": "session_meta", "content": None}])

        self.assertEqual(result.messages, [])
        self.assertEqual(result.counts["other"], 0)

    def test_session_source_the_criteria_do_not_know_stops_the_run(self):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([session("hovercraft")], [{"content": "Hello."}])

        self.assertIn("hovercraft", str(raised.exception))

    def test_model_config_that_is_not_valid_json_stops_the_run(self):
        bad = session(model_config="not json")
        self.stops([bad], [{"content": "Hello."}], SESSION)

    def test_model_config_that_is_not_an_object_stops_the_run(self):
        import json

        bad = session(model_config=json.dumps([1, 2, 3]))
        self.stops([bad], [{"content": "Hello."}], SESSION)

    def test_a_branch_session_whose_parent_is_not_in_the_store_stops_the_run(self):
        import json

        orphan = session(
            "desktop",
            "sess-orphan",
            model_config=json.dumps({"_branched_from": "sess-missing"}),
        )
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on([orphan], [{"content": "Hello.", "session_id": "sess-orphan"}])

        self.assertIn("sess-missing", str(raised.exception))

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
