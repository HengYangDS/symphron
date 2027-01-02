"""The private chats of a Hermes session store: which one a session is in, and which chats have
typed messages, under the extraction's criteria."""

from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path

from . import primitives
from .extract_hermes import (
    _chain,
    _columns,
    _events,
    _groups,
    _known_roles,
    _lineage,
    _sessions,
)
from .extraction import Extraction, UnknownFormat


def _ask(store: Path, query: str, given: tuple = ()) -> list[tuple]:
    """The rows a store answers, none when there is no store or it lacks a column. A store that is
    there and cannot be read raises."""
    try:
        with contextlib.closing(
            sqlite3.connect(f"{store.resolve().as_uri()}?mode=ro", uri=True, timeout=1)
        ) as db:
            db.row_factory = sqlite3.Row
            return db.execute(query, given).fetchall()
    except sqlite3.OperationalError as error:
        name = getattr(error, "sqlite_errorname", None)
        if name == "SQLITE_ERROR" or name == "SQLITE_CANTOPEN" and not store.exists():
            return []
        raise


def hermes_directory(store: Path, session: str, stated: object) -> object:
    """The working directory of a session as its store states it, None when it has none. Without a
    store, a column or a row it is `stated`, what the hook's payload says: where the store states
    one, the payload's may be another conversation's."""
    rows = _ask(store, "SELECT cwd FROM sessions WHERE id = ?", (session,))
    if not rows:
        return stated
    cwd = rows[0][0]
    if cwd is not None and not isinstance(cwd, str):
        msg = f"the session {session!r} states a directory that is not text"
        raise UnknownFormat(msg)
    return cwd or None


def chat_sources() -> list[str]:
    """The messaging channels whose private chats a record may name."""
    return primitives.criteria("hermes")["chat_sources"]


def _direct() -> str:
    """The condition on a session row of a chat that is no group, on one of these channels."""
    sources = ", ".join(f"'{name}'" for name in chat_sources())
    return (
        "s.chat_type = 'dm' AND s.chat_id != '' AND COALESCE(s.cwd, '') = '' "
        f"AND s.source IN ({sources})"
    )


def hermes_chat(store: Path, session: str) -> str | None:
    """The private chat a session belongs to, as `<source>:<chat id>`; None when it is in none. A
    chat with one person has that person's id, which tells it from a group stated as `dm`."""
    query = "SELECT s.source || ':' || s.chat_id FROM sessions s WHERE s.id = ? "
    rows = _ask(store, f"{query} AND s.chat_id = s.user_id AND {_direct()}", (session,))
    return rows[0][0] if rows else None


@primitives.stops_on_an_unexpected_shape
def hermes_chats(store: Path) -> list[tuple[str, int, bool]]:
    """Every such chat in which a message was typed, how many were, and whether its session in use
    has the id of the person in it, without which it is not served. The messages counted are the
    ones extraction returns, under the same criteria."""
    criteria = primitives.criteria("hermes")
    try:
        with contextlib.closing(
            sqlite3.connect(f"{store.resolve().as_uri()}?mode=ro", uri=True, timeout=1)
        ) as db:
            db.row_factory = sqlite3.Row
            try:
                _columns(db, "messages", criteria["message_columns"], criteria["agent"])
                _columns(db, "sessions", criteria["session_columns"], criteria["agent"])
            except UnknownFormat:
                return []
            sessions = _sessions(db, criteria)
            chat_rows = {
                row["id"]: row
                for row in db.execute(
                    "SELECT id, source, chat_type, chat_id, user_id, cwd FROM sessions"
                )
            }
            channels = set(chat_sources())
            descendants: dict[str, set[str]] = {}
            for sid in sessions:
                for ancestor in _chain(sessions, sid):
                    descendants.setdefault(ancestor, set()).add(sid)
            wanted: set[str] = set()
            for sid, row in chat_rows.items():
                if (
                    row["source"] in channels
                    and row["chat_type"] == "dm"
                    and row["chat_id"]
                    and not row["cwd"]
                ):
                    wanted.update(descendants.get(sid, {sid}))
            _known_roles(db.execute("SELECT role FROM messages"), criteria)
            rows = []
            if wanted:
                cursor = db.execute("SELECT * FROM messages ORDER BY id")
                while batch := cursor.fetchmany(500):
                    rows.extend(row for row in batch if row["session_id"] in wanted)
    except sqlite3.OperationalError as error:
        name = getattr(error, "sqlite_errorname", None)
        if name == "SQLITE_ERROR" or name == "SQLITE_CANTOPEN" and not store.exists():
            return []
        raise
    if not sessions or not wanted:
        return []
    _known_roles(rows, criteria)
    events = _events(Extraction(), rows, sessions, criteria)
    found: dict[str, list] = {}
    for copies in _groups(events, sessions).values():
        holder = min(
            (copy["session"] for copy in copies),
            key=lambda sid: _lineage(sessions, sid)[1],
        )
        row = chat_rows[holder]
        if not (
            row["source"] in channels
            and row["chat_type"] == "dm"
            and row["chat_id"]
            and not row["cwd"]
        ):
            continue
        key = f"{row['source']}:{row['chat_id']}"
        latest_copy = max(copies, key=lambda copy: copy["row"])
        entry = found.setdefault(key, [0, False, -1])
        entry[0] += 1
        if latest_copy["row"] > entry[2]:
            entry[2] = latest_copy["row"]
            latest_row = chat_rows[latest_copy["session"]]
            entry[1] = bool(
                latest_row["chat_id"] and latest_row["chat_id"] == latest_row["user_id"]
            )
    return [(chat, entry[0], entry[1]) for chat, entry in sorted(found.items())]
