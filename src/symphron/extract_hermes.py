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


def _config(session: sqlite3.Row) -> dict:
    """A session's model configuration; a value that is not an object states nothing."""
    try:
        config = json.loads(session["model_config"] or "{}")
    except (json.JSONDecodeError, TypeError):
        return {}
    return config if isinstance(config, dict) else {}


def _uid(row: sqlite3.Row) -> str:
    uid = row["message_uid"]
    if not isinstance(uid, str) or not uid:
        raise UnknownFormat(f"message row {row['id']} has no message uid")
    return uid


def _when(row: sqlite3.Row, message_id: str) -> str:
    try:
        return datetime.fromtimestamp(row["timestamp"], UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (OverflowError, OSError, TypeError, ValueError) as error:
        raise UnknownFormat(f"message {message_id!r} has a timestamp that is not a time") from error


def _text(content: str, prefix: str, message_id: str) -> tuple[str, int]:
    """The text a stored content field holds, and how many of its parts are not text."""
    if not content.startswith(prefix):
        return content, 0
    try:
        parts = json.loads(content[len(prefix) :])
    except (json.JSONDecodeError, RecursionError):
        parts = None
    if not isinstance(parts, list):
        raise UnknownFormat(
            f"message {message_id!r} holds structured content that is not a list of parts"
        )
    texts = [part for part in parts if isinstance(part, dict) and part.get("type") == "text"]
    return _joined_text(texts), len(parts) - len(texts)


def _steered(content: str, message_id: str, opening: str, closing: str) -> str:
    """The person's text inside the client's out-of-band wrapper; any other form stops the run."""
    head, tail = opening + "\n", "\n" + closing
    if not (content.startswith(head) and content.endswith(tail)):
        raise UnknownFormat(
            f"message {message_id!r} is marked as a mid-turn steer but does not hold the "
            "client's wrapper exactly"
        )
    return content[len(head) : -len(tail)]


@_stops_on_an_unexpected_shape
def extract_hermes(path: Path) -> Extraction:
    """Every message a Hermes session store states, read-only. The store states no author for a
    message, so a user row is returned as origin pending with the source of its session as a clue,
    and an answer given through the question control is returned with its question. The store may
    hold several copies of one message: rows of one session that share a message uid are one
    message, and a copy the client made for a branch session is returned once, where it was
    first said."""
    criteria = _criteria("hermes")
    agent, prefix = criteria["agent"], criteria["content_json_prefix"]
    generated = set(criteria["generated_display_kinds"])
    sources = set(criteria["session_sources"])
    steer_kind = criteria["steer_display_kind"]
    controls = {control["tool"]: control for control in criteria.get("control", [])}
    result = Extraction()

    db = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        _columns(db, "messages", criteria["message_columns"], agent)
        _columns(db, "sessions", criteria["session_columns"], agent)
        sessions: dict[str, dict] = {}
        for session in db.execute("SELECT id, source, model_config FROM sessions"):
            if session["id"] in sessions:
                raise UnknownFormat(f"two session rows share the id {session['id']!r}")
            config = _config(session)
            parent = config.get(criteria["branch_parent_marker"])
            if parent is not None and (not isinstance(parent, str) or not parent):
                raise UnknownFormat(
                    f"session {session['id']!r} names a branch parent that is not a session id"
                )
            sessions[session["id"]] = {
                "source": session["source"],
                "delegated": criteria["delegate_marker"] in config,
                "parent": parent,
            }
        for (role,) in db.execute("SELECT DISTINCT role FROM messages"):
            if role != criteria["user_role"] and role not in criteria["other_roles"]:
                raise UnknownFormat(f"message role {role!r} is not in the criteria for {agent}")
        rows = db.execute("SELECT * FROM messages ORDER BY id").fetchall()
    finally:
        db.close()

    def lineage(session_id: str) -> tuple[str, int]:
        """The session its branch line starts at, and how many branches lie between."""
        depth, seen = 0, {session_id}
        while (parent := sessions[session_id]["parent"]) is not None:
            depth += 1
            if parent in seen:
                raise UnknownFormat(f"session {session_id!r} is its own branch ancestor")
            if parent not in sessions:
                return parent, depth
            seen.add(parent)
            session_id = parent
        return session_id, depth

    events: list[dict] = []  # one message each, before copies are grouped
    for row in rows:
        session = sessions.get(row["session_id"])
        if session is None:
            raise UnknownFormat(
                f"message row {row['id']} names session {row['session_id']!r}, "
                "which is not in the store"
            )
        source = session["source"]
        if source not in sources:
            raise UnknownFormat(f"session source {source!r} is not in the criteria for {agent}")
        role, kind = row["role"], row["display_kind"]

        if role == criteria["user_role"]:
            if kind is not None and kind != steer_kind and kind not in generated:
                raise UnknownFormat(f"display kind {kind!r} is not in the criteria for {agent}")
            reasons = {
                "delegate session": session["delegated"],
                f"display kind {kind}": kind in generated,
                "compaction summary": row["_compressed_summary"],
                "observed only": row["observed"],
            }
            if any(reasons.values()):
                _leave_out(result, next(reason for reason, holds in reasons.items() if holds))
                continue
            message_id = _uid(row)
            stored = row["content"] or ""
            steered = kind == steer_kind
            if steered:
                text = _steered(stored, message_id, criteria["steer_open"], criteria["steer_close"])
            else:
                text, _ = _text(stored, prefix, message_id)
            if not text.strip():
                _leave_out(result, "no text")
                continue
            events.append(
                {
                    "session": row["session_id"],
                    "uid": message_id,
                    "question": None,
                    "content": stored,
                    "steer": steered,
                    "timestamp": _when(row, message_id),
                    "source": "pending",
                    "standing": bool(row["active"] or row["compacted"]),
                    "extra": {},
                }
            )
            continue

        control = controls.get(row["tool_name"])
        if control is None or role != control["role"]:
            continue  # another tool's result, not a message the person gave
        message_id = _uid(row)
        if session["delegated"]:
            _leave_out(result, "delegate session")
            continue
        try:
            payload = json.loads(row["content"] or "")
        except (json.JSONDecodeError, RecursionError):
            payload = None
        responses = payload.get(control["responses"]) if isinstance(payload, dict) else None
        outcome = payload.get(control["outcome"]) if isinstance(payload, dict) else None
        if not isinstance(responses, list) or not responses or not isinstance(outcome, str):
            raise UnknownFormat(
                f"question control row {message_id!r} holds no responses with an outcome"
            )
        for response in responses:
            if not isinstance(response, dict):
                raise UnknownFormat(
                    f"question control row {message_id!r} holds a response that is not an object"
                )
            question, status = (
                response.get(control["question"]),
                response.get(control["status"]),
            )
            if not isinstance(question, str) or not question:
                raise UnknownFormat(
                    f"question control row {message_id!r} holds a response without a question"
                )
            if status in control["answered_statuses"]:
                answer = response.get(control["answer"])
                if isinstance(answer, list) and all(isinstance(item, str) for item in answer):
                    answer = "; ".join(answer)
                if not isinstance(answer, str) or not answer:
                    raise UnknownFormat(
                        f"question control row {message_id!r} holds an answered question "
                        "without an answer"
                    )
            elif status in control["unanswered_statuses"]:
                _leave_out(result, "no answer")
                continue
            else:
                raise UnknownFormat(f"answer status {status!r} is not in the criteria for {agent}")
            events.append(
                {
                    "session": row["session_id"],
                    "uid": message_id,
                    "question": question,
                    "content": answer,
                    "text": answer,
                    "timestamp": _when(row, message_id),
                    "source": "control",
                    "standing": True,
                    "evidence": f"question control={control['tool']}; outcome={outcome}; "
                    f"session source={source}",
                    "extra": {"control": control["tool"], "question": question},
                }
            )

    said: dict[tuple, list[dict]] = {}  # one message's copies, in the order they were said
    depths: dict[str, int] = {}
    for event in events:
        root, depth = lineage(event["session"])
        depths[event["session"]] = depth
        said.setdefault((root, event["uid"], event["question"]), []).append(event)

    for copies in said.values():
        if len({copy["content"].strip() for copy in copies}) > 1:
            raise UnknownFormat(
                f"rows that share the message uid {copies[0]['uid']!r} hold different texts"
            )
        holder = min((copy["session"] for copy in copies), key=depths.__getitem__)
        for copy in copies:
            if copy["session"] != holder:
                _leave_out(result, "a copy in a branch session")
        kept = [copy for copy in copies if copy["session"] == holder]
        for _ in kept[1:]:
            _leave_out(result, "another stored copy of the same message")
        standing = [copy for copy in kept if copy["standing"]]
        chosen = (standing or kept)[-1]
        if chosen["source"] == "control":
            text, evidence = chosen["text"], chosen["evidence"]
        else:
            steered = any(copy["steer"] for copy in kept)
            if steered:
                text = _steered(
                    chosen["content"],
                    chosen["uid"],
                    criteria["steer_open"],
                    criteria["steer_close"],
                )
                not_text = 0
            else:
                text, not_text = _text(chosen["content"], prefix, chosen["uid"])
            evidence = f"session source={sessions[holder]['source']}"
            if steered:
                evidence += "; mid-turn steer"
            if not_text:
                evidence += f"; {not_text} content part(s) that are not text"
            if not standing:
                evidence += "; taken back (rewind, edit or retry)"
        _keep(
            result,
            agent,
            holder,
            chosen["uid"],
            chosen["timestamp"],
            chosen["source"],
            text,
            evidence,
            **chosen["extra"],
        )
    return result
