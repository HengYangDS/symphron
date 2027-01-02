"""What an installation reports without changing it: each agent's entries and reply-form block,
whether Codex and Hermes will run the entries, the entries other tools hold at the same events,
every record in force, and each reply-form block against its source."""

from __future__ import annotations

import hashlib
import os
import shutil
import sqlite3
from dataclasses import replace
from pathlib import Path

from ..extraction import UnknownFormat, hermes_chats
from ..record import RecordFault
from ..record import states as record_states
from . import trust
from .faults import InstallFault
from .fileio import read_text
from .inspect import (
    BEGIN,
    BLOCKS,
    END,
    ENTRIES,
    Inspect,
    agent_entry,
    agent_home,
    block_body,
    block_path,
    command,
    entry_path,
    skill_path,
)
from .report import (
    ChatReport,
    CheckReport,
    RecordReport,
    ReplyFormVerdict,
    RunReport,
    SkillVerdict,
)


def _missing(path: Path) -> bool:
    """Whether the path is absent; a path that cannot be looked at is not missing."""
    try:
        os.stat(path)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


def _source(path: Path | None) -> str | None:
    """A file named as a source, or None when it is absent or cannot be read: a source this run
    cannot read makes a comparison "not verified", never a failed check."""
    if path is None:
        return None
    try:
        return read_text(path)
    except InstallFault:
        return None


def _digest(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _source_fix(source_file: Path | None) -> str:
    """The fix for a reply-form source this run cannot compare with: not named, missing, or
    unreadable."""
    if source_file is None:
        return (
            "name the file with `--reply-form` and, for an output style, "
            "`--output-style PATH`; nothing else compares it"
        )
    if _missing(source_file):
        return f"the file {source_file} does not exist; name an existing file with `--reply-form`"
    return f"the file {source_file} cannot be read; compare the block with it by hand"


def _normal(text: str) -> str:
    """The text with host line endings folded and its ends trimmed."""
    return text.replace("\r\n", "\n").strip()


def _compared(
    block: str | None,
    source: str | None,
    file: Path,
    source_file: Path | None = None,
    state: str = "absent",
) -> ReplyFormVerdict:
    """One carrier's block against the source it was copied from: matching, different with both
    hashes, absent, or not verified with the file to compare by hand. A block the check cannot
    read or that does not pair is not verified, and names the file."""
    if state in ("broken", "unreadable"):
        if state == "broken":
            fix = f"the reply-form markers in {file} do not pair; compare the block by hand"
        else:
            fix = f"the file {file} cannot be read; compare the block by hand"
        return ReplyFormVerdict(state="not verified", file=str(file), fix=fix)
    if source is None:
        return ReplyFormVerdict(
            state="not verified",
            file=str(source_file or file),
            fix=_source_fix(source_file),
        )
    if block is None:
        return ReplyFormVerdict(
            state="absent",
            file=str(file),
            source=_digest(_normal(source)),
            block=_digest(""),
            fix=f"the block is not installed in {file}; run `symphron install --apply`",
        )
    same = _normal(block) == _normal(source)
    return ReplyFormVerdict(
        state="matching" if same else "different",
        file=str(file),
        source=_digest(_normal(source)),
        block=_digest(_normal(block)),
    )


def check(
    home: Path,
    state: Path,
    codex: str | None = None,
    *,
    reply_form: Path | None = None,
    output_style: Path | None = None,
) -> CheckReport:
    """Report the state of each agent's delivery and block, whether Codex and Hermes will run the
    entries (asking the `codex` executable given, if any), each agent's other entries at the same
    events, every record in force, whether the reply-form blocks match their source, the command,
    and any unreleased run."""
    source = _source(reply_form)
    if source is not None and (BEGIN in source or END in source):
        raise InstallFault(f"{reply_form} contains a Symphron marker")
    expected = block_body(source) if source is not None else None
    inspect = Inspect(home, state)
    agents = []
    for agent in ENTRIES:
        each = inspect.agent(agent)
        if not each.present:
            agents.append(agent_entry(agent, present=False, entries={}, reply_form="absent"))
            continue
        skills = {
            name: SkillVerdict(state=found, file=str(skill_path(home, agent, name)))
            for name, found in each.skills.items()
        }
        agents.append(
            agent_entry(
                agent,
                present=True,
                entries=each.entries,
                reply_form="—",
                other_entries=each.other,
                output_style=each.output_style,
                skills=skills,
                **_trust(agent, home, codex, each.entries, each.text, each.path),
            )
        )
    for carrier in BLOCKS:
        block = inspect.agent(carrier).block
        state_text, body = (block.state, block.body) if block.exists else ("absent", None)
        verdict = _compared(body, expected, block.path, reply_form, state_text)
        index = next(i for i, a in enumerate(agents) if a.name == carrier)
        agents[index] = replace(
            agents[index],
            reply_form=state_text,
            block_file=str(block.path),
            reply_form_check=verdict,
        )
    claude = next(i for i, a in enumerate(agents) if a.name == "claude-code")
    if output_style is None:
        settings = entry_path(home, "claude-code")
        carriers = ", ".join(str(block_path(home, carrier)) for carrier in BLOCKS)
        claude_verdict = ReplyFormVerdict(
            state="not verified",
            file=str(settings),
            fix=(
                f"Claude Code's output style is the `outputStyle` setting in {settings}, and its "
                "reply form is the block inside that style; compare it by hand with the blocks in "
                f"{carriers}, or name the style file with `--output-style PATH --reply-form PATH`"
            ),
        )
    elif (style := _source(output_style)) is not None:
        claude_verdict = _compared(style, expected, output_style, reply_form)
    elif _missing(output_style):
        claude_verdict = ReplyFormVerdict(
            state="not verified",
            file=str(output_style),
            fix=(
                f"the file {output_style} does not exist; "
                "name an existing file with `--output-style`"
            ),
        )
    else:
        claude_verdict = ReplyFormVerdict(
            state="not verified",
            file=str(output_style),
            fix=(f"the file {output_style} cannot be read; compare it by hand with the reply form"),
        )
    agents[claude] = replace(agents[claude], reply_form_check=claude_verdict)
    record_fault = None
    try:
        record_dicts = record_states(state)
    except RecordFault as fault:
        record_dicts = [{"name": "—", "fault": str(fault)}]
        record_fault = str(fault)
    records = tuple(
        RecordReport(
            raw=record,
            name=record["name"],
            fault=record.get("fault"),
            total=record.get("total"),
            expiry=record.get("expiry"),
            current=record.get("current"),
            chats=tuple(record.get("chats", ())),
            scope=tuple(record.get("scope", ())),
            sessions=tuple(record.get("sessions", ())),
        )
        for record in record_dicts
    )
    served = {chat for record in records if record.expiry == "in force" for chat in record.chats}
    store, chats, chats_fault = agent_home(home, "hermes") / "state.db", [], None
    if record_fault is not None:
        chats_fault = f"the records cannot be read ({record_fault}), so no chat can be checked"
    else:
        try:
            chats = [each for each in hermes_chats(store) if each[0] not in served or not each[2]]
        except (sqlite3.Error, UnknownFormat) as fault:
            chats_fault = str(fault)
    runs = inspect.runs()
    record_fix = None
    if not records and any(
        state_of in ("present", "stale") for agent in agents for state_of in agent.entries.values()
    ):
        record_fix = (
            f"agents hold Symphron's entries and no record is in force; declare one with "
            f"`symphron record init --body PATH --scope DIR --until YYYY-MM-DD` "
            f"(records: {state})"
        )
    return CheckReport(
        agents=tuple(agents),
        chats=tuple(ChatReport(chat=chat, typed=typed, own=own) for chat, typed, own in chats),
        chats_fault=chats_fault,
        records=records,
        records_home=str(state),
        symphron=shutil.which("symphron"),
        fix="put `symphron` on PATH before the hooks can run",
        runs=tuple(
            RunReport(name=run.name, manifest=(run / "manifest.json").exists()) for run in runs
        ),
        record_fix=record_fix,
    )


def _trust(agent: str, home: Path, codex: str | None, entries: dict, text: str, path: Path) -> dict:
    """Whether Codex and Hermes will run each present entry, and the step that lets them."""
    present = [event for event, value in entries.items() if value == "present"]
    if not present or agent not in trust.FIXES:
        return {}
    if agent == "codex":
        states = trust.codex(home, codex, present, command(agent))
    else:
        states = trust.hermes(home, text, path, present, command(agent))
    step = trust.fix(agent, states)
    return {"trust": states, **({"trust_fix": step} if step else {})}
