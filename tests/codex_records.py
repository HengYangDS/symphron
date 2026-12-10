"""Invented records of a Codex session log, and the case that runs them through the extractor."""

import json
import tempfile
import unittest
from pathlib import Path

from symphron.extraction import UnknownFormat, extract_codex

THREAD = "0aaaaaaa-bbbb-7ccc-8ddd-eeeeeeeeeeee"
PARENT = "0bbbbbbb-cccc-7ddd-8eee-ffffffffffff"
DECLARED = " (declared by the client)"


def meta(source="vscode", thread=THREAD, **more):
    return {
        "timestamp": "2031-01-02T03:04:00.000Z",
        "type": "session_meta",
        "payload": {"id": thread, "source": source, **more},
    }


def turn(trigger, turn_id="t-1"):
    attribution = {"turn_id": turn_id, "turn_trigger": trigger}
    return {
        "timestamp": "2031-01-02T03:04:01.000Z",
        "type": "event_msg",
        "payload": {"type": "task_started", "turn_id": turn_id, "turn_attribution": attribution},
    }


def stated(text, message_id, turn_id="t-1", kinds=("user.text",), parts=(), thread_id=None):
    """The message as the client hands it to the model, with the kind the client states for it."""
    passthrough = {"turn_id": turn_id, "content_item_kinds": list(kinds)}
    content = [{"type": "input_text", "text": text}, *parts]
    payload = {
        "type": "message",
        "id": message_id,
        "role": "user",
        "content": content,
        "internal_chat_message_metadata_passthrough": passthrough,
    }
    if thread_id is not None:
        payload["thread_id"] = thread_id
    return {"timestamp": "2031-01-02T03:04:02.000Z", "type": "response_item", "payload": payload}


def completed(text, item_id, turn_id="t-1", thread=THREAD):
    item = {"type": "UserMessage", "id": item_id, "content": [{"type": "text", "text": text}]}
    return {
        "timestamp": "2031-01-02T03:04:02.000Z",
        "type": "event_msg",
        "payload": {
            "type": "item_completed",
            "thread_id": thread,
            "turn_id": turn_id,
            "item": item,
        },
    }


def said(text, item_id, turn_id="t-1"):
    """A user message of a turn that completed: stated to the model, then reported as a
    completed item."""
    return [stated(text, "m-" + item_id, turn_id), completed(text, item_id, turn_id)]


def wrapper(*answers, close_tag="</send_user_message_question_reply>"):
    """A reply given through the client's question control, as its log stores it: the question and
    the answer of each question answered, in one message of the user's text."""
    items = [
        {
            "questionItemId": json.dumps(["request_user_input_async", f"call_{number}", 0]),
            "question": question,
            "answer": answer,
        }
        for number, (question, answer) in enumerate(answers)
    ]
    return "<send_user_message_question_reply>\n" + json.dumps(items) + "\n" + close_tag + "\n"


def copied(record):
    """The record as a forked thread's log carries it: copied from the thread it was forked from."""
    return record | {"metadata": {"inherited_user_message": True}}


class CodexCase(unittest.TestCase):
    """Runs invented records through the Codex extraction."""

    def run_on(self, records):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rollout.jsonl"
            flat = [r for group in records for r in (group if isinstance(group, list) else [group])]
            path.write_text(
                "\n".join(json.dumps(r, ensure_ascii=False) for r in flat) + "\n", encoding="utf-8"
            )
            return extract_codex(path)

    def stops(self, records, naming):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on(records)
        self.assertIn(naming, str(raised.exception))
