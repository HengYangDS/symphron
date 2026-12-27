"""Extraction reads and questions at the edges the fourth audit found."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import test_extract_claude_code as claude_code
import test_extract_hermes as hermes
from codex_records import meta, stated, turn
from hermes_store import SESSION as HERMES_SESSION
from hermes_store import session, steer, store

from symphron.extraction import (
    Cursor,
    UnknownFormat,
    extract_claude_code,
    hermes_chats,
    read_claude_code,
    read_claude_code_questions,
    turn_ended,
)

ASK = {"questions": [{"question": "Keep it?", "header": "Scope"}]}


def asked(uuid="a-1", tool_id="toolu_1", **extra):
    return {
        "type": "assistant",
        "uuid": uuid,
        "sessionId": claude_code.SESSION,
        "timestamp": "2031-01-02T03:04:05.000Z",
        "message": {
            "role": "assistant",
            "model": "invented-model",
            "content": [
                {
                    "type": "tool_use",
                    "id": tool_id,
                    "name": "AskUserQuestion",
                    "input": ASK,
                }
            ],
        },
        **extra,
    }


def reply(uuid, text, **extra):
    record = claude_code.user(text, uuid, origin={"kind": "human"}, promptSource="typed")
    record.update(extra)
    return record


class OldCursor(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "session.jsonl"

    def write(self, *rows):
        self.path.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )

    def place_after(self, row):
        text = json.dumps(row, ensure_ascii=False) + "\n"
        return (len(text), len(text), hashlib.sha256(text.encode("utf-8")).hexdigest())

    def test_a_cursor_without_marks_replays_its_lines_for_both_walkers(self):
        first = reply("u-1", "First.")
        asked_record = {
            "type": "assistant",
            "uuid": "a-1",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:05.000Z",
            "message": {
                "role": "assistant",
                "model": "invented-model",
                "content": [{"type": "text", "text": "Shall I ship it?"}],
            },
        }
        last = reply("u-2", "Second.")
        self.write(first, asked_record, last)
        offset = len(
            json.dumps(first, ensure_ascii=False)
            + "\n"
            + json.dumps(asked_record, ensure_ascii=False)
            + "\n"
        )
        cursor = Cursor(
            offset=offset,
            last_length=len(json.dumps(asked_record, ensure_ascii=False)) + 1,
            last_sha256=hashlib.sha256(
                (json.dumps(asked_record, ensure_ascii=False) + "\n").encode("utf-8")
            ).hexdigest(),
        )
        found = read_claude_code(self.path, cursor)

        self.assertEqual([m.text for m in found.messages], ["Second."])
        self.assertIn("seen", found.cursor.state)
        self.assertTrue(found.cursor.state["seen"])

    def test_a_cursor_in_the_old_split_state_shape_replays_once(self):
        first = reply("u-1", "First.")
        self.write(first, reply("u-2", "Second."))
        cursor = Cursor.from_dict(
            {
                "offset": len((json.dumps(first, ensure_ascii=False) + "\n").encode("utf-8")),
                "last_length": len(json.dumps(first, ensure_ascii=False)) + 1,
                "last_sha256": hashlib.sha256(
                    (json.dumps(first, ensure_ascii=False) + "\n").encode("utf-8")
                ).hexdigest(),
                "words": {},
                "questions": {"seen": {}, "held": []},
                "stored": [0, 0, ""],
                "replay": "",
                "progress": 0,
            }
        )
        found = read_claude_code(self.path, cursor)

        self.assertEqual([m.text for m in found.messages], ["Second."])
        self.assertIn("seen", found.cursor.state)

    def test_a_cursor_with_marks_in_the_old_shape_still_rebuilds_them(self):
        asked_record = asked()
        line = json.dumps(asked_record, ensure_ascii=False) + "\n"
        with tempfile.TemporaryDirectory() as folder:
            prefix = Path(folder) / "session.jsonl"
            prefix.write_text(line, encoding="utf-8")
            before = read_claude_code(prefix)
        self.write(asked_record, reply("u-1", "Keep it."))
        cursor = Cursor.from_dict(
            {
                "offset": len(line.encode("utf-8")),
                "last_length": len(line),
                "last_sha256": hashlib.sha256(line.encode("utf-8")).hexdigest(),
                "words": before.cursor.state,
                "questions": {},
                "stored": [0, 0, ""],
                "replay": "",
                "progress": 0,
            }
        )
        found = read_claude_code(self.path, cursor)

        self.assertEqual([m.text for m in found.messages], ["Keep it."])
        self.assertIn("seen", found.cursor.state)
        self.assertEqual(
            {key: found.cursor.state["seen"][key] for key in before.cursor.state["seen"]},
            before.cursor.state["seen"],
        )


class PromptClassification(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "session.jsonl"

    def held_after(self, *between):
        rows = [asked(), *between]
        self.path.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )
        return read_claude_code(self.path)

    def test_a_task_notification_does_not_finish_a_held_question(self):
        notice = {
            "type": "user",
            "uuid": "u-1",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "message": {
                "role": "user",
                "content": "<task-notification>\nA job ended.\n</task-notification>",
            },
        }
        found = self.held_after(notice)
        self.assertEqual(found.questions, [])
        self.assertTrue(found.cursor.state["held"])

    def test_a_reminder_only_record_does_not_finish_a_held_question(self):
        reminder = {
            "type": "user",
            "uuid": "u-1",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "message": {
                "role": "user",
                "content": [
                    {"type": "text", "text": "<system-reminder>Use small steps.</system-reminder>"}
                ],
            },
        }
        found = self.held_after(reminder)
        self.assertEqual(found.questions, [])
        self.assertTrue(found.cursor.state["held"])

    def test_an_image_only_record_does_not_finish_a_held_question(self):
        picture = {
            "type": "user",
            "uuid": "u-1",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "message": {
                "role": "user",
                "content": [{"type": "image", "source": {"type": "base64", "data": "AAAA"}}],
            },
        }
        found = self.held_after(picture)
        self.assertEqual(found.questions, [])
        self.assertTrue(found.cursor.state["held"])

    def test_a_typed_prompt_still_finishes_a_held_question(self):
        found = self.held_after(reply("u-1", "Ship it."))
        self.assertEqual([q.text for q in found.questions], ["Keep it?"])
        self.assertEqual(found.cursor.state["held"], [])


class OriginBeforeLeftOut(unittest.TestCase):
    def run_on(self, *rows):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                encoding="utf-8",
            )
            return extract_claude_code(path)

    def test_an_unknown_origin_stops_an_empty_record(self):
        record = claude_code.user("", "u-1", origin={"kind": "hologram"})
        with self.assertRaises(UnknownFormat):
            self.run_on(record)

    def test_an_unknown_origin_stops_a_tool_result_record(self):
        result = {
            "type": "user",
            "uuid": "u-1",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "origin": {"kind": "hologram"},
            "message": {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"}],
            },
        }
        with self.assertRaises(UnknownFormat):
            self.run_on(result)

    def test_a_contradicted_prompt_source_on_a_tool_result_is_counted(self):
        result = {
            "type": "user",
            "uuid": "u-1",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "origin": {"kind": "human"},
            "promptSource": "system",
            "message": {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"}],
            },
        }
        extracted = self.run_on(result)
        self.assertEqual(extracted.counts["contradictions"], 1)
        self.assertEqual(extracted.left_out["tool result"], 1)

    def test_a_prompt_source_the_criteria_do_not_agree_with_stops_an_empty_record(self):
        record = claude_code.user("", "u-1", origin={"kind": "human"}, promptSource="telepathy")
        with self.assertRaises(UnknownFormat):
            self.run_on(record)


class DismissedForm(unittest.TestCase):
    def run_on(self, *rows):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                encoding="utf-8",
            )
            return extract_claude_code(path)

    def test_a_form_whose_call_has_a_result_without_answers_is_left_out_from_the_start(self):
        dismissed = {
            "type": "user",
            "uuid": "u-1",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "message": {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"}],
            },
        }
        extracted = self.run_on(asked(), dismissed)
        self.assertEqual(extracted.left_out["form returned with no answer"], 1)

    def test_answers_that_are_not_an_object_stop_a_form(self):
        answered = {
            "type": "user",
            "uuid": "u-1",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "toolUseResult": {"answers": ["yes"]},
            "message": {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"}],
            },
        }
        with self.assertRaises(UnknownFormat):
            self.run_on(asked(), answered)


class QuestionKeyAndWholeRead(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "session.jsonl"

    def test_the_seen_key_holds_the_record_id_and_time_without_the_session(self):
        record = asked()
        record["message"]["content"] = [{"type": "text", "text": "Shall I ship it?"}]
        self.path.write_text(json.dumps(record) + "\n", encoding="utf-8")
        log = read_claude_code_questions(self.path)
        found = read_claude_code(self.path)
        wanted = hashlib.sha256(
            json.dumps([record["type"], record["uuid"], record["timestamp"]]).encode("utf-8")
        ).hexdigest()[:16]
        self.assertEqual(list(found.cursor.state["seen"]), [wanted])
        self.assertEqual(len(log.questions), 1)

    def test_the_whole_read_judges_a_repeated_record_as_the_cursor_read_does(self):
        record = asked()
        record["message"]["content"] = [{"type": "text", "text": "Shall I ship it?"}]
        altered = json.loads(json.dumps(record))
        altered["message"]["content"] = [{"type": "text", "text": "Shall I keep it?"}]
        self.path.write_text(
            json.dumps(record) + "\n" + json.dumps(altered) + "\n", encoding="utf-8"
        )
        with self.assertRaises(UnknownFormat) as whole:
            read_claude_code_questions(self.path)
        with self.assertRaises(UnknownFormat) as cursor:
            found = read_claude_code(self.path, Cursor())
            if not found.questions:
                self.fail("the cursor read raised nothing")
        self.assertIn("twice", str(whole.exception))
        self.assertIn("twice", str(cursor.exception))


class TurnEndedInstants(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "session.jsonl"

    def ended_at(self, *stamps):
        rows = [
            {"type": "system", "subtype": "stop_hook_summary", "timestamp": stamp}
            for stamp in stamps
        ]
        self.path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def test_a_later_instant_in_another_zone_is_compared_as_a_time(self):
        self.ended_at("2031-01-02T04:00:00+02:00")
        self.assertTrue(turn_ended("claude-code", self.path, "2031-01-02T01:30:00Z"))

    def test_a_since_value_that_is_not_an_instant_is_unknown(self):
        self.ended_at("2031-01-02T03:04:05Z")
        self.assertIsNone(turn_ended("claude-code", self.path, "yesterday"))

    def test_a_record_timestamp_that_is_missing_is_unknown(self):
        self.ended_at(None)
        self.assertIsNone(turn_ended("claude-code", self.path, "2031-01-02T03:04:05Z"))

    def test_a_mixed_zone_awareness_is_unknown(self):
        self.ended_at("2031-01-02T03:04:05")
        self.assertIsNone(turn_ended("claude-code", self.path, "2031-01-02T03:04:05Z"))


class HermesSaid(unittest.TestCase):
    def run_on(self, sessions, messages):
        return hermes.HermesStore.run_on(self, sessions, messages)

    def test_copies_whose_displayed_texts_agree_despite_the_steer_wrapper_are_one_message(self):
        copies = [
            {
                "content": steer("Rename the module."),
                "display_kind": "steer",
                "message_uid": "uid-s",
                "active": 1,
            },
            {"content": "Rename the module.", "message_uid": "uid-s", "active": 1},
        ]
        result = self.run_on([session()], copies)
        self.assertEqual([m.text for m in result.messages], ["Rename the module."])
        self.assertIn("mid-turn steer", result.messages[0].evidence)

    def test_hermes_chats_counts_steer_and_refused_rows_as_typed(self):
        messages = [
            {"content": "Plain.", "message_uid": "uid-1"},
            {"content": steer("Mid-turn."), "display_kind": "steer", "message_uid": "uid-2"},
            {"content": "Refused.", "display_kind": "content_refused", "message_uid": "uid-3"},
            {
                "content": "[a notice]",
                "display_kind": "internal_notification",
                "message_uid": "uid-4",
            },
        ]
        chat = session(
            source="weixin",
            chat_type="dm",
            chat_id="peer-1",
            user_id="peer-1",
            session_id=HERMES_SESSION,
        )
        with tempfile.TemporaryDirectory() as folder:
            path = store(folder, [chat], messages)
            self.assertEqual(hermes_chats(path), [("weixin:peer-1", 3, True)])


class CodexGoalTrigger(unittest.TestCase):
    def test_a_goal_in_a_turn_names_the_turn_trigger(self):
        goal = stated("<wrapper>Ship the importer.</wrapper>", "m-50", "t-1", kinds=("user.goal",))
        result = claude_code_extract_codex([meta(), turn("composer", "t-1"), goal])
        self.assertEqual(
            result.messages[0].evidence,
            "content kind=user.goal; turn_trigger=composer (declared by the client); "
            "thread source=vscode",
        )


def claude_code_extract_codex(rows):
    from symphron.extraction import extract_codex

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "session.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return extract_codex(path)
