"""Extraction review fixes: resumable replay, held calls, queued prompts and Hermes steers."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_extract_claude_code as claude_code
import test_extract_hermes as hermes
from hermes_store import session, steer

from symphron.extraction import Cursor, read_claude_code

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
                {"type": "tool_use", "id": tool_id, "name": "AskUserQuestion", "input": ASK}
            ],
        },
        **extra,
    }


def reply(uuid, text, **extra):
    record = claude_code.user(text, uuid, origin={"kind": "human"}, promptSource="typed")
    record.update(extra)
    return record


class ResumableReplay(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "session.jsonl"

    def write(self, *rows):
        self.path.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )

    def test_an_interrupted_replay_resumes_and_never_moves_the_offset_back(self):
        first, second_old, third = (
            reply("u-1", "First."),
            reply("u-2", "Old."),
            reply("u-3", "New."),
        )
        self.write(first, second_old, third)
        line1 = json.dumps(first, ensure_ascii=False) + "\n"
        line2 = json.dumps(second_old, ensure_ascii=False) + "\n"
        end = len(line1.encode("utf-8")) + len(line2.encode("utf-8"))
        cursor = Cursor(
            offset=end,
            last_length=len(line2),
            last_sha256=hashlib.sha256(line2.encode("utf-8")).hexdigest(),
        )
        with mock.patch("symphron.extraction.incremental.time.monotonic", return_value=2.0):
            stopped = read_claude_code(self.path, cursor, deadline=1.0)
        self.assertEqual(stopped.messages, [])
        self.assertFalse(stopped.reached_end)
        self.assertEqual(stopped.cursor.offset, end)
        self.assertTrue(stopped.cursor.replay)
        self.assertGreater(stopped.cursor.progress, 0)
        self.assertLess(stopped.cursor.progress, end)
        resumed = read_claude_code(self.path, stopped.cursor)
        self.assertEqual([m.text for m in resumed.messages], ["New."])
        self.assertFalse(resumed.cursor.replay)
        self.assertEqual(resumed.cursor.stored, (0, 0, ""))
        self.assertEqual(
            resumed.cursor.offset,
            len((line1 + line2).encode("utf-8"))
            + len((json.dumps(third, ensure_ascii=False) + "\n").encode("utf-8")),
        )

    def test_replaying_an_old_cursor_with_a_held_call_does_not_duplicate_it(self):
        ask = asked()
        line = json.dumps(ask, ensure_ascii=False) + "\n"
        with tempfile.TemporaryDirectory() as folder:
            prefix = Path(folder) / "session.jsonl"
            prefix.write_text(line, encoding="utf-8")
            held = read_claude_code(prefix).cursor.state["held"]
        answer = {
            "type": "user",
            "uuid": "u-1",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "toolUseResult": {"answers": {"Keep it?": "Yes"}},
            "message": {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"}],
            },
        }
        self.write(ask, answer)
        cursor = Cursor.from_dict(
            {
                "offset": len(line.encode("utf-8")),
                "last_length": len(line),
                "last_sha256": hashlib.sha256(line.encode("utf-8")).hexdigest(),
                "words": {},
                "questions": {"held": held},
                "stored": [0, 0, ""],
                "replay": "",
                "progress": 0,
            }
        )
        found = read_claude_code(self.path, cursor)
        self.assertEqual([q.text for q in found.questions], ["Keep it?"])
        self.assertEqual(found.cursor.state["held"], [])

    def test_a_cursor_from_the_released_version_gets_its_question_marks_rebuilt(self):
        ask = asked()
        answer = {
            "type": "user",
            "uuid": "u-1",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "toolUseResult": {"answers": {"Keep it?": "Yes"}},
            "message": {
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "x"}],
            },
        }
        self.write(ask, answer)
        line = json.dumps(ask, ensure_ascii=False) + "\n"
        end = len(line.encode("utf-8"))
        cursor = Cursor.from_dict(
            {
                "offset": end,
                "last_length": len(line),
                "last_sha256": hashlib.sha256(line.encode("utf-8")).hexdigest(),
                "words": {"asked": {"toolu_1": "AskUserQuestion"}, "offered": None, "seen": []},
                "questions": {"held": [], "seen": {}},
                "stored": [end, len(line), hashlib.sha256(line.encode("utf-8")).hexdigest()],
                "replay": "",
                "progress": 0,
            }
        )
        found = read_claude_code(self.path, cursor)
        self.assertEqual([q.text for q in found.questions], ["Keep it?"])
        self.assertTrue(found.cursor.state["seen"])


class QueuedPromptFinishesHeld(unittest.TestCase):
    def test_a_queued_person_prompt_finishes_a_held_question(self):
        queued = {
            "type": "attachment",
            "uuid": "q-1",
            "sessionId": claude_code.SESSION,
            "timestamp": "2031-01-02T03:04:06.000Z",
            "attachment": {
                "type": "queued_command",
                "prompt": "Actually, do this first.",
                "origin": {"kind": "human"},
            },
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "session.jsonl"
            path.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in (asked(), queued)),
                encoding="utf-8",
            )
            found = read_claude_code(path)
        self.assertEqual([q.text for q in found.questions], ["Keep it?"])
        self.assertEqual(found.cursor.state["held"], [])


class HermesRefusedSteer(hermes.HermesStore):
    def test_a_refused_copy_that_keeps_the_steer_wrapper_is_returned_as_its_text(self):
        result = self.run_on(
            [session()],
            [
                {
                    "content": steer("Refused text."),
                    "display_kind": "content_refused",
                    "message_uid": "uid-r",
                }
            ],
        )
        self.assertEqual([m.text for m in result.messages], ["Refused text."])
        self.assertIn("mid-turn steer", result.messages[0].evidence)
