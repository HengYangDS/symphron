"""The hook entry: at the end of each turn it updates the ledgers from the session's own record;
when a session's conversation holds no projection that stands it puts one in front of the model,
and on later prompts only what is new. It acts only for sessions a record in the person's
configuration lists, until that record's end date. It never blocks a turn, and a failure is shown,
never hidden: a configuration that cannot be used is named to the person; a failed or unfinished
update is stated at the next prompt of that session; a failed projection is replaced by a line
naming the failure and the body."""

from __future__ import annotations

import os
from datetime import UTC, date, datetime
from pathlib import Path

from ..extraction import claude_code_conversation
from ..record.config import NAME
from ..record.registry import STAMP
from . import session_state
from .context import context_of, deliver
from .events import EVENTS, PROJECTED_STARTS
from .sources import (
    ClaudeCodeSource,
    CodexSource,
    HermesSource,
    hermes_served,
    served,
    update_session,
)


def _now() -> str:
    return datetime.now(UTC).strftime(STAMP)


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _path(value: object) -> Path | None:
    return Path(value) if isinstance(value, str) else None


def _unusable(home: Path, fault: str) -> str:
    return (
        f"symphron: {home / 'config.toml'} cannot be used: {fault}. "
        "No record is projected until it is fixed."
    )


def handle(
    payload: dict, home: Path, *, today: str | None = None, now: str | None = None
) -> dict | None:
    """The hook's output for one Claude Code payload, or None when there is nothing to say."""
    if not isinstance(payload, dict):
        return None
    event, session = payload.get("hook_event_name"), payload.get("session_id")
    if not (isinstance(event, str) and isinstance(session, str) and NAME.fullmatch(session)):
        return None
    each = EVENTS["claude-code"]
    if event == each.start:
        session_state.forget(home, "claude-code", session)
    source = payload.get("source") if isinstance(payload.get("source"), str) else None
    projects = event in each.prompts or (event == each.start and source in PROJECTED_STARTS)
    day = date.fromisoformat(today) if today else date.today()
    conversation = claude_code_conversation()
    conversation = conversation if conversation and NAME.fullmatch(conversation) else None
    found = served(home, session, day, payload.get("cwd"), conversation)
    if found.fault is not None:
        return (
            {"systemMessage": _unusable(home, found.fault)}
            if projects or event == each.start
            else None
        )
    if found.record is None:
        line = found.outside_note if event == each.start else None
        return {"systemMessage": line} if line else None
    now = now or _now()
    record = found.record
    if event in each.updates:
        transcript = payload.get("transcript_path")
        if isinstance(transcript, str):
            elsewhere = frozenset(
                name for each in found.declared if each.in_force(day) for name in each["sessions"]
            )
            update_session(record, session, now, ClaudeCodeSource(Path(transcript), elsewhere))
        return None
    if projects:
        prompt = payload.get("prompt") if event in each.prompts else None
        return deliver(
            home,
            record,
            "claude-code",
            event,
            source,
            session,
            now,
            cwd=_text(payload.get("cwd")),
            prompt=_text(prompt),
            transcript=_path(payload.get("transcript_path")),
        )
    return None


def _hermes_store() -> Path:
    """The session store this host's Hermes writes."""
    return Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes") / "state.db"


def handle_hermes(
    payload: dict,
    home: Path,
    *,
    store: Path | None = None,
    today: str | None = None,
    now: str | None = None,
) -> dict | None:
    """The hook's output for one Hermes shell-hook payload, or None when there is nothing to say.
    Hermes reads `context` from the output of `pre_llm_call` and ignores the output of
    `post_llm_call`, where the turn's update runs."""
    if not isinstance(payload, dict):
        return None
    event, session = payload.get("hook_event_name"), payload.get("session_id")
    each = EVENTS["hermes"]
    if not (
        isinstance(event, str)
        and event in (*each.prompts, *each.updates)
        and isinstance(session, str)
        and NAME.fullmatch(session)
    ):
        return None
    projects = event in each.prompts
    day = date.fromisoformat(today) if today else date.today()
    store = store or _hermes_store()
    found = hermes_served(home, session, day, store, payload.get("cwd"))
    extra = payload.get("extra")
    if found.fault is not None:
        return (
            {
                # the fault may name a chat or the setting, and someone else may write in this one
                "context": "symphron: its configuration cannot be used; no record is projected."
            }
            if projects
            else None
        )
    if found.record is None:
        # Hermes has no session-start event: its first `pre_llm_call` is the session's start, and
        # `extra.is_first_turn` is how the client states that this is it.
        first = isinstance(extra, dict) and extra.get("is_first_turn") is True
        line = found.outside_note if projects and first else None
        scoped = any(
            each["scope"] or each["chats"] for each in found.declared if each.in_force(day)
        )
        if projects and first and _text(found.cwd) is None and scoped:
            line = (
                "symphron: Hermes states no directory for this conversation, so no record that "
                "serves by directory serves it, and nothing said in it is stored."
            )
        return {"context": line} if line else None
    now = now or _now()
    record = found.record
    if event in each.updates:
        update_session(record, session, now, HermesSource(store))
        return None
    context, _ = context_of(
        home,
        record,
        "hermes",
        event,
        None,
        session,
        now,
        cwd=_text(found.cwd),
        prompt=_text(extra.get("user_message")) if isinstance(extra, dict) else None,
        every_turn=True,  # Hermes adds a hook's text to one request and does not keep it
        no_directory=found.no_directory,
    )
    return {"context": context}


def handle_codex(
    payload: dict, home: Path, *, today: str | None = None, now: str | None = None
) -> dict | None:
    """The hook's output for one Codex payload, or None when there is nothing to say. Codex reads
    `hookSpecificOutput.additionalContext` from `SessionStart` and `UserPromptSubmit`, and treats an
    empty output from `Stop` as success, where the turn's update runs."""
    if not isinstance(payload, dict):
        return None
    event, session = payload.get("hook_event_name"), payload.get("session_id")
    each = EVENTS["codex"]
    if not (
        isinstance(event, str)
        and (event == each.start or event in (*each.prompts, *each.updates))
        and isinstance(session, str)
        and NAME.fullmatch(session)
    ):
        return None
    if event == each.start:
        session_state.forget(home, "codex", session)
    source = payload.get("source") if isinstance(payload.get("source"), str) else None
    projects = event in each.prompts or (event == each.start and source in PROJECTED_STARTS)
    day = date.fromisoformat(today) if today else date.today()
    found = served(home, session, day, payload.get("cwd"))
    if found.fault is not None:
        return (
            {"systemMessage": _unusable(home, found.fault)}
            if projects or event == each.start
            else None
        )
    if found.record is None:
        line = found.outside_note if event == each.start else None
        return {"systemMessage": line} if line else None
    now = now or _now()
    record = found.record
    if event in each.updates:
        transcript = payload.get("transcript_path")
        if isinstance(transcript, str):
            update_session(record, session, now, CodexSource(Path(transcript)))
        return None
    if projects:
        prompt = payload.get("prompt") if event in each.prompts else None
        return deliver(
            home,
            record,
            "codex",
            event,
            source,
            session,
            now,
            cwd=_text(payload.get("cwd")),
            prompt=_text(prompt),
            transcript=_path(payload.get("transcript_path")),
        )
    return None
