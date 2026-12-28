"""The private chats of a Hermes session store: which one a session is in, and which chats have
typed messages, under the extraction's criteria."""

from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path

from . import primitives
from .extract_hermes import _delegated, _known_roles, _user_event
from .extraction import UnknownFormat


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
    has the id of the person in it, without which it is not served. The rows counted are the ones
    extraction returns, under the same criteria."""
    criteria = primitives.criteria("hermes")
    sessions = {
        row["id"]: row
        for row in _ask(
            store,
            "SELECT id, source, model_config, chat_type, chat_id, user_id, cwd FROM sessions",
        )
    }
    if not sessions:
        return []
    rows = _ask(
        store,
        "SELECT m.* FROM sessions s JOIN messages m ON m.session_id = s.id "
        f"WHERE {_direct()} ORDER BY m.id",
    )
    _known_roles(rows, criteria)
    delegated: dict[str, bool] = {}
    found: dict[str, list] = {}
    for row in rows:
        if row["role"] != criteria["user_role"]:
            continue
        session = sessions[row["session_id"]]
        if session["id"] not in delegated:
            delegated[session["id"]] = _delegated(session, criteria)
        reason, _ = _user_event(row, {"delegated": delegated[session["id"]]}, criteria)
        if reason is not None:
            continue
        entry = found.setdefault(f"{session['source']}:{session['chat_id']}", [set(), 0, False])
        entry[0].add(row["message_uid"])
        if row["id"] > entry[1]:
            entry[1] = row["id"]
            entry[2] = bool(session["chat_id"] == session["user_id"])
    return [(chat, len(entry[0]), entry[2]) for chat, entry in sorted(found.items())]
