"""What an installation reports without changing it: each agent's entries and reply-form block,
whether Codex and Hermes will run the entries, the entries other tools hold at the same events,
every record in force, and each reply-form block against its source."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from ..record import RecordFault
from ..record import states as record_states
from . import hermes_hooks, trust
from .faults import InstallFault
from .fileio import read_text
from .install import (
    BEGIN,
    BLOCKS,
    END,
    ENTRIES,
    _agent_entry,
    _block_state,
    _command,
    _other_json,
    _read_json,
    _runs,
    _states,
)


def _block_text(text: str) -> str | None:
    """The text between the reply-form markers, or None when they do not pair."""
    if _block_state(text) != "present":
        return None
    return text[text.index(BEGIN) + len(BEGIN) : text.index(END)].strip()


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


def _compared(
    block: str | None, source: str | None, file: Path, source_file: Path | None = None
) -> dict:
    """One carrier's block against the source it was copied from: matching, different with both
    hashes, absent, or not verified with the file to compare by hand. A source that was named but
    cannot be read is named in the fix, so the person is not left to guess which file failed."""
    if source is None:
        if source_file is not None and source_file.exists():
            fix = (
                f"the file {source_file} cannot be read as UTF-8 text; compare the block with it "
                "by hand"
            )
        else:
            fix = (
                "name the file with `--reply-form` and, for an output style, "
                "`--output-style PATH`; nothing else compares it"
            )
        return {"state": "not verified", "file": str(source_file or file), "fix": fix}
    if block is None:
        return {"state": "absent", "file": str(file), "source": _digest(source.strip())}
    same = block.strip() == source.strip()
    verdict = {
        "state": "matching" if same else "different",
        "file": str(file),
        "source": _digest(source.strip()),
        "block": _digest(block),
    }
    return verdict


def check(
    home: Path,
    state: Path,
    codex: str | None = None,
    *,
    reply_form: Path | None = None,
    output_style: Path | None = None,
) -> dict:
    """Report the state of each agent's delivery and block, whether Codex and Hermes will run the
    entries (asking the `codex` executable given, if any), each agent's other entries at the same
    events, every record in force, whether the reply-form blocks match their source, the command,
    and any unreleased run."""
    source = _source(reply_form)
    agents = []
    for agent, spec in ENTRIES.items():
        path = home / spec["file"]
        if not path.exists():
            agents.append(_agent_entry(agent, present=False, entries={}, reply_form="absent"))
            continue
        text = ""
        other: dict[str, str] = {}
        try:
            style = "—"
            if spec.get("kind") == "yaml":
                text = read_text(path)
                entries = hermes_hooks.states(text, path, spec["events"], _command(agent))
                other = hermes_hooks.other_commands(text, path, _command(agent))
            else:
                document = _read_json(path)
                entries = _states(document, agent)
                other = _other_json(document, agent)
                if agent == "claude-code":
                    style = document.get("outputStyle")
        except InstallFault:
            entries = {event: "unreadable" for event in spec["events"]}
            style = "—"
        agents.append(
            _agent_entry(
                agent,
                present=True,
                entries=entries,
                reply_form="—",
                other_entries=other,
                output_style=style,
                **_trust(agent, home, codex, entries, text, path),
            )
        )
    for carrier, relative in BLOCKS.items():
        path = home / relative
        try:
            state_text = "absent" if not path.exists() else _block_state(read_text(path))
            block = _block_text(read_text(path)) if path.exists() else None
        except InstallFault:
            state_text, block = "unreadable", None
        named = next((a for a in agents if a["name"] == carrier), None)
        verdict = _compared(block, source, path, reply_form)
        if named is None:
            agents.append(
                _agent_entry(
                    carrier,
                    present=path.exists(),
                    entries={},
                    reply_form=state_text,
                    reply_form_check=verdict,
                )
            )
        else:
            named["reply_form"] = state_text
            named["block_file"] = str(path)
            named["reply_form_check"] = verdict
    claude = next(a for a in agents if a["name"] == "claude-code")
    if output_style is None:
        claude["reply_form_check"] = {
            "state": "not verified",
            "file": str(home / ENTRIES["claude-code"]["file"]),
            "fix": (
                "symphron does not write Claude Code's output style; name it with "
                "`--output-style PATH --reply-form PATH` to compare it"
            ),
        }
    else:
        style = _source(output_style)
        claude["reply_form_check"] = (
            _compared(style, source, output_style, reply_form)
            if style is not None
            else {
                "state": "not verified",
                "file": str(output_style),
                "fix": (
                    f"the file {output_style} cannot be read as UTF-8 text; compare it by hand "
                    "with the reply form"
                ),
            }
        )
    try:
        records = record_states(state)
    except RecordFault as fault:
        records = [{"name": "—", "fault": str(fault)}]
    runs = _runs(state)
    report = {
        "agents": agents,
        "records": records,
        "records_home": str(state),
        "command": shutil.which("symphron"),
        "fix": "put `symphron` on PATH before the hooks can run",
        "runs": [{"name": run.name, "manifest": (run / "manifest.json").exists()} for run in runs],
    }
    if not records and any(
        state_of == "present" for agent in agents for state_of in agent.get("entries", {}).values()
    ):
        report["record_fix"] = (
            f"agents hold Symphron's entries and no record is in force; declare one with "
            f"`symphron record init --body PATH --scope DIR --until YYYY-MM-DD` "
            f"(records: {state})"
        )
    return report


def _trust(agent: str, home: Path, codex: str | None, entries: dict, text: str, path: Path) -> dict:
    """Whether Codex and Hermes will run each present entry, and the step that lets them."""
    present = [event for event, value in entries.items() if value == "present"]
    if not present or agent not in trust.FIXES:
        return {}
    if agent == "codex":
        states = trust.codex(home, codex, present, _command(agent))
    else:
        states = trust.hermes(home, text, path, present, _command(agent))
    step = trust.fix(agent, states)
    return {"trust": states, **({"trust_fix": step} if step else {})}
