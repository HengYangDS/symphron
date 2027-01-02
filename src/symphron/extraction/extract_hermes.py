"""Read a Hermes session store read-only and sort its rows by evidence."""

from __future__ import annotations

import json
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path

from symphron import reading

from . import companion, primitives
from .extraction import Extraction, Read, UnknownFormat
from .hermes_text import _copy_text, _is_steer, _steered, _text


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


def _delegated(config: dict, criteria: dict) -> bool:
    """Whether a session's config is one delegated from another and not a chat's own since."""
    return criteria["delegate_marker"] in config and not any(
        config.get(marker) for marker in criteria["chat_owned_markers"]
    )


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
            "delegated": _delegated(config, criteria),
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


def _display_kinds(criteria: dict) -> tuple[set[str | None], set[str | None]]:
    """The display kinds the criteria state the client generated, and the ones a person typed."""
    generated = set(criteria["generated_display_kinds"])
    typed = {None, criteria["steer_display_kind"], criteria["refused_display_kind"]}
    return generated, typed


def _user_event(row: sqlite3.Row, session: dict, criteria: dict) -> tuple[str | None, dict | None]:
    """Whether a user-role row is a message the read returns: the reason it is left out, or the
    fields of its event. A display kind or a message uid the criteria do not know stops the run."""
    agent, kind = criteria["agent"], row["display_kind"]
    generated, typed = _display_kinds(criteria)
    if kind not in typed and kind not in generated:
        msg = f"display kind {kind!r} is not in the criteria for {agent}"
        raise UnknownFormat(msg)
    message_id = _uid(row)
    timestamp = _when(row, message_id)
    stored = row["content"] or ""
    steered = kind == criteria["steer_display_kind"]
    if steered:
        text = _steered(stored, message_id, criteria["steer_open"], criteria["steer_close"])
    else:
        text, _ = _text(stored, criteria["content_json_prefix"], message_id)
    reasons = {
        "delegate session": session["delegated"],
        f"display kind {kind}": kind in generated,
        "compaction summary": row["_compressed_summary"],
        "observed only": row["observed"],
    }
    if any(reasons.values()):
        return next(reason for reason, holds in reasons.items() if holds), None
    if not text.strip():
        return "no text", None
    return None, {
        "row": row["id"],
        "session": row["session_id"],
        "uid": message_id,
        "question": None,
        "content": stored,
        "steer": steered,
        "timestamp": timestamp,
        "source": "pending",
        "standing": bool(row["active"] or row["compacted"]),
        "extra": {},
    }


def _left_out(result: Extraction, row: sqlite3.Row, reason: str, fresh: set[int] | None) -> None:
    """Count a row extraction leaves out, when this read is the one that counts it."""
    if fresh is None or row["id"] in fresh:
        primitives.leave_out(result, reason)


def _events(
    result: Extraction,
    rows,
    sessions: dict,
    criteria: dict,
    fresh: set[int] | None = None,
) -> list[dict]:
    """The messages the rows state, one event each, before copies are grouped. A user row is
    returned as origin pending, with the source of its session as a clue; an answer given through
    the question control is returned with its question. Only rows in `fresh` are counted as left
    out; None counts every row."""
    agent = criteria["agent"]
    generated, typed = _display_kinds(criteria)
    sources = set(criteria["session_sources"])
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
            reason, event = _user_event(row, session, criteria)
            if reason is not None:
                _left_out(result, row, reason, fresh)
                continue
            events.append(event)
            continue

        control = controls.get(row["tool_name"])
        if control is None or role != control["role"]:
            continue  # another tool's result, not a message the person gave
        if kind not in typed and kind not in generated:
            msg = f"display kind {kind!r} is not in the criteria for {agent}"
            raise UnknownFormat(msg)
        message_id = _uid(row)
        client_marks = {
            "delegate session": session["delegated"],
            f"display kind {kind}": kind in generated,
            "compaction summary": row["_compressed_summary"],
            "observed only": row["observed"],
        }
        if any(client_marks.values()):
            _left_out(
                result,
                row,
                next(reason for reason, holds in client_marks.items() if holds),
                fresh,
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
        for position, response in enumerate(responses):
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
                if not isinstance(answer, str):
                    msg = (
                        f"question control row {message_id!r} holds an answered question "
                        "without an answer"
                    )
                    raise UnknownFormat(msg)
                if not answer.strip():
                    _left_out(result, row, "no answer", fresh)
                    continue
            elif status in control["unanswered_statuses"]:
                _left_out(result, row, "no answer", fresh)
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
                    "standing": bool(row["active"] or row["compacted"]),
                    "evidence": f"question control={control['tool']}; outcome={outcome}; "
                    f"session source={source}",
                    "index": position,
                    "extra": {"control": control["tool"], "question": question, "index": position},
                }
            )
    return events


def _groups(events: list[dict], sessions: dict) -> dict[tuple, list[dict]]:
    """The copies of each message, in the order they were said."""
    said: dict[tuple, list[dict]] = {}
    lineage: dict[str, tuple[str, int]] = {}
    for event in events:
        sid = event["session"]
        if sid not in lineage:
            lineage[sid] = _lineage(sessions, sid)
        root, _ = lineage[sid]
        said.setdefault((root, event["uid"], event["question"], event.get("index")), []).append(
            event
        )
    return said


def _said(
    result: Extraction,
    events: list[dict],
    sessions: dict,
    criteria: dict,
    wanted: set | None,
    *,
    session: str | None = None,
    prior: set[str] | None = None,
    fresh: set[int] | None = None,
) -> set[str]:
    """Return the one message each group of copies states, where it was first said, and the uids
    returned. `wanted` limits this to the groups whose returned copy is one of these rows; None
    returns every group. A group whose copy was already returned by `session` (its uid in
    `prior`) counts its new rows as another stored copy, not as the message again. Only copies in
    `fresh` are counted as left out; None counts every copy."""
    agent = criteria["agent"]
    returned: set[str] = set()
    lineage: dict[str, tuple[str, int]] = {}

    def depth(sid: str) -> int:
        if sid not in lineage:
            lineage[sid] = _lineage(sessions, sid)
        return lineage[sid][1]

    def counted(copy: dict) -> bool:
        return fresh is None or copy["row"] in fresh

    for copies in _groups(events, sessions).values():
        shown = {_copy_text(copy, criteria).strip() for copy in copies}
        if len(shown) > 1:
            msg = f"rows that share the message uid {copies[0]['uid']!r} hold different texts"
            raise UnknownFormat(msg)
        holder = min((copy["session"] for copy in copies), key=depth)
        kept = [copy for copy in copies if copy["session"] == holder]
        standing = any(copy["standing"] for copy in copies)
        chosen = ([copy for copy in kept if copy["standing"]] or kept)[-1]
        if session is not None and holder == session and chosen["uid"] in (prior or ()):
            for copy in kept:
                if counted(copy):
                    primitives.leave_out(result, "another stored copy of the same message")
            continue
        for copy in copies:
            if copy["session"] != holder and counted(copy):
                primitives.leave_out(result, "a copy in a branch session")
        if wanted is not None and chosen["row"] not in wanted:
            continue
        for copy in kept:
            if copy is not chosen and counted(copy):
                primitives.leave_out(result, "another stored copy of the same message")
        if chosen["source"] == "control":
            text, evidence = chosen["text"], chosen["evidence"]
            if not standing:
                evidence += "; taken back (rewind, edit or retry)"
        else:
            steered = any(_is_steer(copy, criteria) for copy in copies)
            if steered:
                marked = next(copy for copy in copies if _is_steer(copy, criteria))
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
        returned.add(chosen["uid"])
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
    return returned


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
        "SELECT COUNT(*) FROM messages WHERE session_id = ? AND id > ?",
        (session, through),
    ).fetchone()[0]
    rows, last = [], None
    for row in db.execute(
        "SELECT * FROM messages WHERE session_id = ? AND id > ? ORDER BY id",
        (session, through),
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
    history_path: Path | None = None,
) -> Read:
    """Read what one session's store gained since `place`, or all of that session's rows when it
    was never read, until its end or `deadline` (a `time.monotonic()` value), and return the
    messages whose returned copy is among the rows read. A store may hold a message twice: the
    copies of a message this read sees are the store's rows of that message in the session and the
    sessions it branched from, the ones the client writes a branch's copy beside. A row changed in
    place states the same text, so it is not read again."""
    criteria = primitives.criteria("hermes")
    through = int(place["through"]) if place is not None else 0
    prior, from_file = companion.hermes_prior(history_path, place)
    rebuild = prior is None
    result = Extraction()
    db = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        _columns(db, "messages", criteria["message_columns"], criteria["agent"])
        _columns(db, "sessions", criteria["session_columns"], criteria["agent"])
        if through and isinstance(place.get("last_uid"), str):
            kept = db.execute(
                "SELECT message_uid FROM messages WHERE session_id = ? AND id = ?",
                (session, through),
            ).fetchone()
            if kept is None or kept["message_uid"] != place["last_uid"]:
                through = 0  # the store was replaced or rolled back: read again from its start
        sessions = _sessions(db, criteria)
        if session in sessions:
            rows, left_over = _rows_until(db, session, through, deadline)
        else:
            orphan = db.execute(
                "SELECT 1 FROM messages WHERE session_id = ? AND id > ? LIMIT 1",
                (session, through),
            ).fetchone()
            if orphan is not None:
                raise UnknownFormat(
                    f"a message row names session {session!r}, which is not in the store"
                )
            rows, left_over = [], 0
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
        known = (
            db.execute(
                "SELECT DISTINCT message_uid FROM messages WHERE session_id = ? AND id <= ?",
                (session, through),
            ).fetchall()
            if rebuild
            else []
        )
    finally:
        db.close()
    bound = max((row["id"] for row in rows), default=through)
    copies = [row for row in copies if not (row["session_id"] == session and row["id"] > bound)]
    _known_roles(copies, criteria)
    if prior is None:
        prior = {row[0] for row in known if isinstance(row[0], str) and row[0]}
    # a new row with no uid is not one of the copies asked for, and the whole read stops on it or
    # leaves it out; it is handed over at the end, so that this read does the same
    stray = [
        row for row in rows if not (isinstance(row["message_uid"], str) and row["message_uid"])
    ]
    new = [row["id"] for row in rows]
    read_rows = set(new)
    returned = _said(
        result,
        _events(result, [*copies, *stray], sessions, criteria, read_rows),
        sessions,
        criteria,
        read_rows,
        session=session,
        prior=prior,
        fresh=read_rows,
    )
    if new:
        last_uid = {row["id"]: row["message_uid"] for row in rows}[max(new)]
    else:
        last_uid = place.get("last_uid") if place is not None else None
    place = {
        "through": max(new, default=through),
        "last_uid": last_uid,
    }
    added: list[list[str]] = []
    if history_path is not None:
        place["history"] = True
        added = [["said", uid] for uid in sorted(prior | returned) if uid not in from_file]
    else:
        place["said"] = sorted(prior | returned)
    return Read(result.messages, result.unreadable_lines, place, left_over == 0, left_over, added)
