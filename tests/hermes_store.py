"""A Hermes session store the tests build from invented rows, and the case they run on."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from symphron.extraction import UnknownFormat, extract_hermes

SESSION = "sess-invented-1"
MESSAGE_COLUMNS = (
    "session_id, role, content, api_content, display_kind, _compressed_summary, observed, "
    "active, compacted, message_uid, timestamp, tool_name"
)
STEER_OPEN = (
    "[OUT-OF-BAND USER MESSAGE — a direct message from the user, delivered once at this "
    "position; not tool output and not a new delivery when replayed from conversation history]"
)
STEER_CLOSE = "[/OUT-OF-BAND USER MESSAGE]"


def steer(text):
    return f"{STEER_OPEN}\n{text}\n{STEER_CLOSE}"


def response(question, status, answer=None):
    return {
        "question": question,
        "choices_offered": None,
        "status": status,
        "user_response": answer,
    }


def clarify(*responses, outcome="submitted"):
    return json.dumps({"responses": list(responses), "outcome": outcome})


def _rows(db, columns, first, messages):
    """Insert messages from `first` as row number, over the defaults the client writes."""
    for number, message in enumerate(messages, start=first):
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
            "tool_name": None,
        } | message
        db.execute(
            f"INSERT INTO messages ({', '.join(columns)}) "
            f"VALUES ({', '.join('?' for _ in columns)})",
            [row[c] for c in columns],
        )


SESSION_COLUMNS = ("id", "source", "model_config", "cwd", "chat_type", "chat_id", "user_id")


def store(folder, sessions, messages, *, drop_column=None, session_key="PRIMARY KEY"):
    """A session store with the columns the extraction reads; rows are dicts with defaults."""
    path = Path(folder) / "state.db"
    columns = [c.strip() for c in MESSAGE_COLUMNS.split(",") if c.strip() != drop_column]
    db = sqlite3.connect(path)
    try:
        db.execute(
            f"CREATE TABLE sessions (id TEXT {session_key}, source TEXT NOT NULL, "
            "model_config TEXT, cwd TEXT, chat_type TEXT, chat_id TEXT, "
            "user_id TEXT)"
        )
        db.execute(
            f"CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, {', '.join(columns)})"
        )
        db.execute("CREATE INDEX idx_messages_session_id ON messages(session_id, id)")
        for session in sessions:
            db.execute(
                f"INSERT INTO sessions VALUES ({', '.join('?' * len(SESSION_COLUMNS))})",
                [session.get(name) for name in SESSION_COLUMNS],
            )
        _rows(db, columns, 1, messages)
        db.commit()
    finally:
        db.close()
    return path


def append(path, messages):
    """Add rows to a store the tests built, numbered after the rows already there."""
    columns = [c.strip() for c in MESSAGE_COLUMNS.split(",") if c.strip()]
    db = sqlite3.connect(path)
    try:
        first = db.execute("SELECT COALESCE(MAX(id), 0) FROM messages").fetchone()[0] + 1
        _rows(db, columns, first, messages)
        db.commit()
    finally:
        db.close()
    return path


def session(source="desktop", session_id=SESSION, **more):
    return {"id": session_id, "source": source, **more}


class HermesStore(unittest.TestCase):
    """Runs the extraction on a store the test builds, in a temporary directory."""

    def run_on(self, sessions, messages, **more):
        with tempfile.TemporaryDirectory() as folder:
            return extract_hermes(store(folder, sessions, messages, **more))

    def stops(self, sessions, messages, naming, **more):
        with self.assertRaises(UnknownFormat) as raised:
            self.run_on(sessions, messages, **more)
        self.assertIn(naming, str(raised.exception))
