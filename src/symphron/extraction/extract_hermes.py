"""Read a Hermes session store read-only and sort its rows by evidence."""

from __future__ import annotations

import contextlib
import json
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path

from symphron import reading

from . import primitives
from .extraction import Extraction, Read, UnknownFormat


def _columns(db: sqlite3.Connection, table: str, wanted: list[str], agent: str) -> None:
    present = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
    missing = [column for column in wanted if column not in present]
    if missing:
        msg = (
            f"table {table} has no column {', '.join(missing)}; "
            f"not a store the criteria for {agent} know"
        )
        raise UnknownFormat(msg)


def _config(session: sqlite3.Row) -> dict:
    """A session's model configuration; stops if the value is present but not a JSON object."""
    raw = session["model_config"]
    if raw is None or raw == "":
        return {}
    try:
        config = reading.loads(raw)
    except (json.JSONDecodeError, RecursionError) as error:
        msg = f"session {session['id']!r} has a model_config that is not valid JSON"
        raise UnknownFormat(msg) from error
    if not isinstance(config, dict):
        msg = f"session {session['id']!r} has a model_config that is not an object"
        raise UnknownFormat(msg)
    return config


def _ask(store: Path, query: str, given: tuple = ()) -> list[tuple]:
    """The rows a store answers, none when there is no store or it lacks a column. A store that is
    there and cannot be read raises."""
    try:
        with contextlib.closing(
            sqlite3.connect(f"{store.resolve().as_uri()}?mode=ro", uri=True, timeout=1)
        ) as db:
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


def hermes_chats(store: Path) -> list[tuple[str, int, bool]]:
    """Every such chat in which a message was typed, how many were, and whether its session in use
    has the id of the person in it, without which it is not served."""
    criteria = primitives.criteria("hermes")
    rows = _ask(
        store,
        "SELECT s.source || ':' || s.chat_id, COUNT(DISTINCT m.message_uid), "
        # beside MAX, SQLite takes a bare column from the row of the maximum: the newest message's
        "COALESCE(s.chat_id = s.user_id, 0), MAX(m.id) FROM sessions s "
        f"JOIN messages m ON m.session_id = s.id WHERE {_direct()} AND m.role = 'user' "
        "AND (m.display_kind IS NULL OR m.display_kind IN (?, ?)) "
        "AND m.observed = 0 AND m._compressed_summary = 0 "
        "GROUP BY 1 ORDER BY 1",
        (criteria["steer_display_kind"], criteria["refused_display_kind"]),
    )
    return [(chat, typed, bool(own)) for chat, typed, own, _ in rows]


def _sessions(db: sqlite3.Connection, criteria: dict) -> dict[str, dict]:
    """Each session's source, whether it is a delegate, and the session it branched from."""
    found: dict[str, dict] = {}
    for session in db.execute("SELECT id, source, model_config FROM sessions"):
        if session["id"] in found:
            raise UnknownFormat(f"two session rows share the id {session['id']!r}")
        config = _config(session)
        parent = config.get(criteria["branch_parent_marker"])
        if parent is not None and (not isinstance(parent, str) or not parent):
            raise UnknownFormat(
                f"session {session['id']!r} names a branch parent that is not a session id"
            )
        found[session["id"]] = {
            "source": session["source"],
            "delegated": criteria["delegate_marker"] in config
            and not any(config.get(marker) for marker in criteria["chat_owned_markers"]),
            "parent": parent,
        }
    for sid, session in found.items():
        if session["parent"] is not None and session["parent"] not in found:
            raise UnknownFormat(
                f"session {sid!r} names {session['parent']!r} as a branch parent, "
                "but that session is not in the store"
            )
    return found


def _known_roles(rows, criteria: dict) -> None:
    """Stop on a role no row this read takes is expected to hold. A row is checked as it is read,
    so a whole read checks every row and a continued one checks the rows it adds."""
    for row in rows:
        role = row["role"]
        if role != criteria["user_role"] and role not in criteria["other_roles"]:
            raise UnknownFormat(
                f"message role {role!r} is not in the criteria for {criteria['agent']}"
            )


def _chain(sessions: dict, session: str) -> list[str]:
    """The session and the branch ancestors it was forked from, its own first."""
    chain, seen = [session], {session}
    while (parent := sessions[session]["parent"]) is not None:
        if parent in seen:
            raise UnknownFormat(f"session {session!r} is its own branch ancestor")
        seen.add(parent)
        chain.append(parent)
        session = parent
    return chain


def _lineage(sessions: dict, session: str) -> tuple[str, int]:
    """The session its branch line starts at, and how many branches lie between."""
    chain = _chain(sessions, session)
    return chain[-1], len(chain) - 1


def _uid(row: sqlite3.Row) -> str:
    uid = row["message_uid"]
    if not isinstance(uid, str) or not uid:
        msg = f"message row {row['id']} has no message uid"
        raise UnknownFormat(msg)
    return uid


def _when(row: sqlite3.Row, message_id: str) -> str:
    try:
        return datetime.fromtimestamp(row["timestamp"], UTC).strftime(reading.STAMP)
    except (OverflowError, OSError, TypeError, ValueError) as error:
        msg = f"message {message_id!r} has a timestamp that is not a time"
        raise UnknownFormat(msg) from error


def _text(content: str, prefix: str, message_id: str) -> tuple[str, int]:
    """The text a stored content field holds, and how many of its parts are not text."""
    if not content.startswith(prefix):
        return content, 0
    try:
        parts = reading.loads(content[len(prefix) :])
    except json.JSONDecodeError, RecursionError:
        parts = None
    if not isinstance(parts, list):
        msg = f"message {message_id!r} holds structured content that is not a list of parts"
        raise UnknownFormat(msg)
    texts = [
        part
        for part in parts
        if isinstance(part, dict)
        and part.get("type") == "text"
        and isinstance(part.get("text"), str)
    ]
    return primitives.joined_text(texts), len(parts) - len(texts)


def _steered(content: str, message_id: str, opening: str, closing: str) -> str:
    """The person's text inside the client's out-of-band wrapper; any other form stops the run."""
    head, tail = opening + "\n", "\n" + closing
    if not (content.startswith(head) and content.endswith(tail)):
        msg = (
            f"message {message_id!r} is marked as a mid-turn steer but does not hold the "
            "client's wrapper exactly"
        )
        raise UnknownFormat(msg)
    return content[len(head) : -len(tail)]


def _events(result: Extraction, rows, sessions: dict, criteria: dict) -> list[dict]:
    """The messages the rows state, one event each, before copies are grouped. A user row is
    returned as origin pending, with the source of its session as a clue; an answer given through
    the question control is returned with its question."""
    agent, prefix = criteria["agent"], criteria["content_json_prefix"]
    generated = set(criteria["generated_display_kinds"])
    sources = set(criteria["session_sources"])
    steer_kind = criteria["steer_display_kind"]
    typed = {None, steer_kind, criteria["refused_display_kind"]}
    controls = {control["tool"]: control for control in criteria.get("control", [])}
    events: list[dict] = []
    for row in rows:
        session = sessions.get(row["session_id"])
        if session is None:
            msg = (
                f"message row {row['id']} names session {row['session_id']!r}, "
                "which is not in the store"
            )
            raise UnknownFormat(msg)
        source = session["source"]
        if source not in sources:
            msg = f"session source {source!r} is not in the criteria for {agent}"
            raise UnknownFormat(msg)
        role, kind = row["role"], row["display_kind"]

        if role == criteria["user_role"]:
            if kind not in typed and kind not in generated:
                msg = f"display kind {kind!r} is not in the criteria for {agent}"
                raise UnknownFormat(msg)
            message_id = _uid(row)
            reasons = {
                "delegate session": session["delegated"],
                f"display kind {kind}": kind in generated,
                "compaction summary": row["_compressed_summary"],
                "observed only": row["observed"],
            }
            if any(reasons.values()):
                primitives.leave_out(
                    result, next(reason for reason, holds in reasons.items() if holds)
                )
                continue
            stored = row["content"] or ""
            steered = kind == steer_kind
            if steered:
                text = _steered(stored, message_id, criteria["steer_open"], criteria["steer_close"])
            else:
                text, _ = _text(stored, prefix, message_id)
            if not text.strip():
                primitives.leave_out(result, "no text")
                continue
            events.append(
                {
                    "row": row["id"],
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
        client_marks = {
            "delegate session": session["delegated"],
            f"display kind {kind}": kind in generated,
            "compaction summary": row["_compressed_summary"],
            "observed only": row["observed"],
        }
        if any(client_marks.values()):
            primitives.leave_out(
                result, next(reason for reason, holds in client_marks.items() if holds)
            )
            continue
        try:
            payload = reading.loads(row["content"] or "")
        except json.JSONDecodeError, RecursionError:
            payload = None
        if not isinstance(payload, dict):
            msg = f"question control row {message_id!r} holds content that is not an object"
            raise UnknownFormat(msg)
        outcome = payload.get(control["outcome"])
        responses = payload.get(control["responses"])
        if not isinstance(outcome, str):
            msg = f"question control row {message_id!r} holds no outcome"
            raise UnknownFormat(msg)
        if outcome not in control["outcomes"]:
            msg = f"question control outcome {outcome!r} is not in the criteria for {agent}"
            raise UnknownFormat(msg)
        if responses is None:
            continue  # a known outcome with no responses states nothing
        if not isinstance(responses, list):
            msg = f"question control row {message_id!r} holds responses that are not a list"
            raise UnknownFormat(msg)
        if not responses:
            continue  # a known outcome with no responses states nothing
        for response in responses:
            if not isinstance(response, dict):
                msg = f"question control row {message_id!r} holds a response that is not an object"
                raise UnknownFormat(msg)
            question, status = (
                response.get(control["question"]),
                response.get(control["status"]),
            )
            if not isinstance(question, str) or not question:
                msg = f"question control row {message_id!r} holds a response without a question"
                raise UnknownFormat(msg)
            if status in control["answered_statuses"]:
                answer = response.get(control["answer"])
                if isinstance(answer, list) and all(isinstance(item, str) for item in answer):
                    answer = "; ".join(answer)
                if not isinstance(answer, str) or not answer:
                    msg = (
                        f"question control row {message_id!r} holds an answered question "
                        "without an answer"
                    )
                    raise UnknownFormat(msg)
            elif status in control["unanswered_statuses"]:
                primitives.leave_out(result, "no answer")
                continue
            else:
                msg = f"answer status {status!r} is not in the criteria for {agent}"
                raise UnknownFormat(msg)
            events.append(
                {
                    "row": row["id"],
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
    return events


def _copy_text(copy: dict, criteria: dict) -> str:
    """The text a copy shows the reader: an archived copy of a steer keeps the wrapper though its
    display kind is gone."""
    if copy["source"] == "control":
        return copy["text"]
    opening, closing = criteria["steer_open"] + "\n", "\n" + criteria["steer_close"]
    content = copy["content"]
    if copy["steer"] or (content.startswith(opening) and content.endswith(closing)):
        return _steered(content, copy["uid"], criteria["steer_open"], criteria["steer_close"])
    return _text(content, criteria["content_json_prefix"], copy["uid"])[0]


def _groups(events: list[dict], sessions: dict) -> dict[tuple, list[dict]]:
    """The copies of each message, in the order they were said."""
    said: dict[tuple, list[dict]] = {}
    lineage: dict[str, tuple[str, int]] = {}
    for event in events:
        sid = event["session"]
        if sid not in lineage:
            lineage[sid] = _lineage(sessions, sid)
        root, _ = lineage[sid]
        said.setdefault((root, event["uid"], event["question"]), []).append(event)
    return said


def _said(
    result: Extraction,
    events: list[dict],
    sessions: dict,
    criteria: dict,
    wanted: set | None,
    *,
    session: str | None = None,
    through: int = 0,
    prior: set[str] | None = None,
) -> None:
    """Return the one message each group of copies states, where it was first said. `wanted` limits
    this to the groups whose returned copy is one of these rows; None returns every group. A
    group whose copy was already returned by `session` (its uid in `prior`) counts its new rows
    as another stored copy, not as the message again."""
    agent = criteria["agent"]
    lineage: dict[str, tuple[str, int]] = {}

    def depth(sid: str) -> int:
        if sid not in lineage:
            lineage[sid] = _lineage(sessions, sid)
        return lineage[sid][1]

    for copies in _groups(events, sessions).values():
        shown = {_copy_text(copy, criteria).strip() for copy in copies}
        if len(shown) > 1:
            msg = f"rows that share the message uid {copies[0]['uid']!r} hold different texts"
            raise UnknownFormat(msg)
        holder = min((copy["session"] for copy in copies), key=depth)
        kept = [copy for copy in copies if copy["session"] == holder]
        standing = [copy for copy in kept if copy["standing"]]
        chosen = (standing or kept)[-1]
        if session is not None and holder == session and chosen["uid"] in (prior or ()):
            for copy in kept:
                if copy["row"] > through:
                    primitives.leave_out(result, "another stored copy of the same message")
            continue
        if wanted is not None and chosen["row"] not in wanted:
            continue
        for copy in copies:
            if copy["session"] != holder:
                primitives.leave_out(result, "a copy in a branch session")
        for _ in kept[1:]:
            primitives.leave_out(result, "another stored copy of the same message")
        if chosen["source"] == "control":
            text, evidence = chosen["text"], chosen["evidence"]
        else:
            steered = any(copy["steer"] for copy in copies)
            if steered:
                marked = next(copy for copy in copies if copy["steer"])
                text = _steered(
                    marked["content"],
                    chosen["uid"],
                    criteria["steer_open"],
                    criteria["steer_close"],
                )
                not_text = 0
            else:
                text, not_text = _text(
                    chosen["content"], criteria["content_json_prefix"], chosen["uid"]
                )
            evidence = f"session source={sessions[holder]['source']}"
            if steered:
                evidence += "; mid-turn steer"
            if not_text:
                evidence += f"; {not_text} content part(s) that are not text"
            if not standing:
                evidence += "; taken back (rewind, edit or retry)"
        primitives.keep(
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


@primitives.stops_on_an_unexpected_shape
def extract_hermes(path: Path) -> Extraction:
    """Every message a Hermes session store states, read-only. The store states no author for a
    message, so a user row is returned as origin pending with the source of its session as a clue,
    and an answer given through the question control is returned with its question. The store may
    hold several copies of one message: rows of one session that share a message uid are one
    message, and a copy the client made for a branch session is returned once, where it was
    first said.
    """
    criteria = primitives.criteria("hermes")
    result = Extraction()
    db = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        _columns(db, "messages", criteria["message_columns"], criteria["agent"])
        _columns(db, "sessions", criteria["session_columns"], criteria["agent"])
        sessions = _sessions(db, criteria)
        rows = db.execute("SELECT * FROM messages ORDER BY id").fetchall()
        _known_roles(rows, criteria)
    finally:
        db.close()
    _said(result, _events(result, rows, sessions, criteria), sessions, criteria, None)
    return result


def _copies(db: sqlite3.Connection, chain: list[str], uids: list[str]) -> list:
    """The rows of `uids` in the chain of sessions, bound in chunks within SQLite's variable
    limit and merged by row id."""
    copies: list = []
    for start in range(0, len(chain), 500):
        sessions_chunk = chain[start : start + 500]
        batch = 999 - len(sessions_chunk)
        for first in range(0, len(uids), batch):
            chunk = uids[first : first + batch]
            copies.extend(
                db.execute(
                    "SELECT * FROM messages WHERE session_id IN ("
                    + ", ".join("?" * len(sessions_chunk))
                    + ") AND message_uid IN ("
                    + ", ".join("?" * len(chunk))
                    + ") ORDER BY id",
                    (*sessions_chunk, *chunk),
                ).fetchall()
            )
    copies.sort(key=lambda row: row["id"])
    return copies


def _rows_until(db: sqlite3.Connection, session: str, through: int, deadline: float | None):
    """The rows a read takes now and how many it leaves. The rows are streamed, and past
    `deadline` (a `time.monotonic()` value) a read stops where the message changes, so that a
    message's copies are decided together, and it takes at least one message, so that every read
    moves."""
    total = db.execute(
        "SELECT COUNT(*) FROM messages WHERE session_id = ? AND id > ?", (session, through)
    ).fetchone()[0]
    rows, last = [], None
    for row in db.execute(
        "SELECT * FROM messages WHERE session_id = ? AND id > ? ORDER BY id", (session, through)
    ):
        if rows and row["message_uid"] != last and deadline is not None:
            if time.monotonic() >= deadline:
                break
        rows.append(row)
        last = row["message_uid"]
    return rows, total - len(rows)


@primitives.stops_on_an_unexpected_shape
def read_hermes(
    path: Path,
    session: str,
    place: dict | None = None,
    *,
    deadline: float | None = None,
) -> Read:
    """Read what one session's store gained since `place`, or all of that session's rows when it
    was never read, until its end or `deadline` (a `time.monotonic()` value), and return the
    messages whose returned copy is among the rows read. A store may hold a message twice: the
    copies of a message this read sees are the store's rows of that message in the session and the
    sessions it branched from, the ones the client writes a branch's copy beside. A row changed in
    place states the same text, so it is not read again."""
    criteria = primitives.criteria("hermes")
    through = int(place["through"]) if place is not None else 0
    result = Extraction()
    db = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        _columns(db, "messages", criteria["message_columns"], criteria["agent"])
        _columns(db, "sessions", criteria["session_columns"], criteria["agent"])
        sessions = _sessions(db, criteria)
        rows, left_over = (
            _rows_until(db, session, through, deadline) if session in sessions else ([], 0)
        )
        _known_roles(rows, criteria)
        chain = _chain(sessions, session) if session in sessions else []
        uids = sorted(
            {
                row["message_uid"]
                for row in rows
                if isinstance(row["message_uid"], str) and row["message_uid"]
            }
        )
        copies = _copies(db, chain, uids)
    finally:
        db.close()
    prior = {
        row["message_uid"]
        for row in copies
        if row["session_id"] == session and row["id"] <= through
    }
    # a new row with no uid is not one of the copies asked for, and the whole read stops on it or
    # leaves it out; it is handed over at the end, so that this read does the same
    stray = [
        row for row in rows if not (isinstance(row["message_uid"], str) and row["message_uid"])
    ]
    new = [row["id"] for row in rows]
    _said(
        result,
        _events(result, [*copies, *stray], sessions, criteria),
        sessions,
        criteria,
        set(new),
        session=session,
        through=through,
        prior=prior,
    )
    place = {"through": max(new, default=through)}
    return Read(result.messages, result.unreadable_lines, place, left_over == 0, left_over)
