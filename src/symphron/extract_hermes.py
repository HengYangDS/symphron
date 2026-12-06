"""Read a Hermes session store read-only and sort its rows by evidence."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from symphron.extraction import (
    Extraction,
    UnknownFormat,
    _criteria,
    _joined_text,
    _keep,
    _leave_out,
    _stops_on_an_unexpected_shape,
)


def _columns(db: sqlite3.Connection, table: str, wanted: list[str], agent: str) -> None:
    present = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
    missing = [column for column in wanted if column not in present]
    if missing:
        raise UnknownFormat(
            f"table {table} has no column {', '.join(missing)}; "
            f"not a store the criteria for {agent} know"
        )


@_stops_on_an_unexpected_shape
def extract_hermes(path: Path) -> Extraction:
    """Every user message of a Hermes session store, read-only. The store states no author for a
    message, so each one is returned as origin pending with the source of its session as a clue.
    The store may hold several copies of one message (a rewritten transcript keeps the old rows);
    rows that share a session and a message uid are one message."""
    criteria = _criteria("hermes")
    agent, prefix = criteria["agent"], criteria["content_json_prefix"]
    generated, sources = set(criteria["generated_display_kinds"]), set(criteria["session_sources"])
    result = Extraction()

    db = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        _columns(db, "messages", criteria["message_columns"], agent)
        _columns(db, "sessions", criteria["session_columns"], agent)
        sessions: dict[str, sqlite3.Row] = {}
        for session in db.execute("SELECT id, source, model_config FROM sessions"):
            if sessions.setdefault(session["id"], session) is not session:
                raise UnknownFormat(f"two session rows share the id {session['id']!r}")
        for (role,) in db.execute("SELECT DISTINCT role FROM messages"):
            if role != criteria["user_role"] and role not in criteria["other_roles"]:
                raise UnknownFormat(f"message role {role!r} is not in the criteria for {agent}")
        rows = db.execute(
            "SELECT * FROM messages WHERE role = ? ORDER BY id", (criteria["user_role"],)
        ).fetchall()
    finally:
        db.close()

    said: dict[
        tuple[str, str], list[sqlite3.Row]
    ] = {}  # (session, message uid) -> the stored copies of one message
    for row in rows:
        session, kind = sessions.get(row["session_id"]), row["display_kind"]
        if session is None:
            raise UnknownFormat(
                f"message row {row['id']} names session {row['session_id']!r}, "
                "which is not in the store"
            )
        source = session["source"]
        if source not in sources:
            raise UnknownFormat(f"session source {source!r} is not in the criteria for {agent}")
        if kind is not None and kind not in generated:
            raise UnknownFormat(f"display kind {kind!r} is not in the criteria for {agent}")
        try:
            delegated = criteria["delegate_marker"] in json.loads(session["model_config"] or "{}")
        except (json.JSONDecodeError, TypeError):
            delegated = False
        reasons = {
            "delegate session": delegated,
            f"display kind {kind}": kind in generated,
            "compaction summary": row["_compressed_summary"],
            "observed only": row["observed"],
        }
        if any(reasons.values()):
            _leave_out(result, next(reason for reason, holds in reasons.items() if holds))
            continue
        if not isinstance(row["message_uid"], str) or not row["message_uid"]:
            raise UnknownFormat(f"message row {row['id']} has no message uid")
        said.setdefault((row["session_id"], row["message_uid"]), []).append(row)

    for (session, message_id), copies in said.items():
        if len({(copy["content"] or "").strip() for copy in copies}) > 1:
            raise UnknownFormat(
                f"rows that share the message uid {message_id!r} hold different texts"
            )
        for _ in copies[1:]:
            _leave_out(result, "another stored copy of the same message")
        standing = [copy for copy in copies if copy["active"] or copy["compacted"]]
        row = (standing or copies)[-1]
        content, not_text = row["content"] or "", 0
        if content.startswith(prefix):
            try:
                parts = json.loads(content[len(prefix) :])
            except (json.JSONDecodeError, RecursionError):
                parts = None
            if not isinstance(parts, list):
                raise UnknownFormat(
                    f"message {message_id!r} holds structured content that is not a list of parts"
                )
            texts = [
                part for part in parts if isinstance(part, dict) and part.get("type") == "text"
            ]
            content, not_text = _joined_text(texts), len(parts) - len(texts)
        if not content.strip():
            _leave_out(result, "no text")
            continue
        evidence = f"session source={sessions[session]['source']}"
        if not_text:
            evidence += f"; {not_text} content part(s) that are not text"
        if not standing:
            evidence += "; taken back (rewind, edit or retry)"
        try:
            stamp = datetime.fromtimestamp(row["timestamp"], UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        except (OverflowError, OSError, TypeError, ValueError) as error:
            raise UnknownFormat(
                f"message {message_id!r} has a timestamp that is not a time"
            ) from error
        _keep(result, agent, session, message_id, stamp, "pending", content, evidence)
    return result
