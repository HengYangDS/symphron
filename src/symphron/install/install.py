"""Install and uninstall what Symphron writes into each agent's own configuration: the delivery
hook entries that call `symphron hook <agent>`, and the reply-form block holding the person's reply
form followed by the convention generated from the conventions. A plan comes before any write; each
applying run keeps one numbered backup, written beside a manifest before the first write, and
restores every file of the run when a write fails; an uninstall removes only what the run wrote
and checks each file against its recorded hash."""

from __future__ import annotations

import copy
import json
import shutil
from importlib import resources
from pathlib import Path

from .. import reading
from ..extraction import conventions
from . import entry_name, hermes_hooks
from .convention import convention_text
from .faults import InstallFault
from .fileio import atomic_bytes, atomic_text, read_text, remove_created, sha256
from .install_run import Run, prune_created

BEGIN = "<!-- symphron:reply-form:begin -->"
END = "<!-- symphron:reply-form:end -->"
# Each hook entry's timeout, as the conventions declare it for the hook's update to fit inside.
TIMEOUT = conventions()["hook"]["timeout_seconds"]

# The events each agent's delivery answers on; a matcher, when stated, narrows `SessionStart`.
# Both clients state the session's start source as one of `startup`, `resume`, `clear`, `compact`
# or `fork`, and match a matcher against it; the hook projects on the sources after which no
# earlier projection stands, and answers every source when no record covers the directory, so
# `startup` is listed though it receives no projection. Codex opens a new thread for a clear, whose
# first prompt receives the projection, so its entry leaves `clear` out.
START_SOURCES = "startup|resume|compact|fork"
ENTRIES = {
    "claude-code": {
        "file": ".claude/settings.json",
        "events": {
            "UserPromptSubmit": None,
            "SessionStart": f"{START_SOURCES}|clear",
            "Stop": None,
            "StopFailure": None,
            "Interrupt": None,
        },
    },
    "codex": {
        "file": ".codex/hooks.json",
        "events": {
            "UserPromptSubmit": None,
            "SessionStart": START_SOURCES,
            "Stop": None,
            "Interrupt": None,
        },
    },
    "hermes": {
        "file": ".hermes/config.yaml",
        "events": {"pre_llm_call": None, "post_llm_call": None, "on_session_end": None},
        "kind": "yaml",
    },
}
# The carriers that hold the reply form as one marked block; Claude Code's carrier is the person's
# own output style, which this command reports and does not write.
BLOCKS = {"codex": ".codex/AGENTS.md", "hermes": ".hermes/SOUL.md"}

# The agents whose hooks run in a process other than the shell that runs the check.
HOOK_HOSTS = {"hermes": "gateway"}

# The skills the package ships, and the folder each agent reads them from. Each is one SKILL.md
# whose text is the package's own, so the installed copy carries the version of the command.
SKILLS = ("symphron-record", "symphron-closeout")
SKILL_FOLDERS = {
    "claude-code": ".claude/skills",
    "codex": ".codex/skills",
    "hermes": ".hermes/skills",
}


def skill_text(name: str) -> str:
    """The text of one packaged skill."""
    return (resources.files("symphron") / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


def _skill_path(home: Path, agent: str, name: str) -> Path:
    return home / SKILL_FOLDERS[agent] / name / "SKILL.md"


def _skill_states(home: Path, agent: str) -> dict[str, str]:
    """Each skill's installed file against the package's text: matching, different, absent or
    unreadable."""
    states = {}
    for name in SKILLS:
        path = _skill_path(home, agent, name)
        if not path.exists():
            states[name] = "absent"
            continue
        try:
            states[name] = "matching" if read_text(path) == skill_text(name) else "different"
        except InstallFault:
            states[name] = "unreadable"
    return states


_PLAN_SKILL_STATES = {"matching": "present", "different": "would replace", "absent": "would write"}


def _agent_entry(agent: str, **fields) -> dict:
    """One agent's entry in the report, naming the process that runs its hooks where it is not the
    shell that runs the check."""
    host = HOOK_HOSTS.get(agent)
    entry = {"name": agent, **fields}
    if host:
        entry["hook_host"] = host
    return entry


def _command(agent: str) -> str:
    return f"symphron hook {agent}"


def _read_json(path: Path) -> dict:
    try:
        value = reading.loads(read_text(path))
    except ValueError as error:
        raise InstallFault(f"{path} cannot be read as JSON ({error})") from None
    if not isinstance(value, dict):
        raise InstallFault(f"{path} is not a JSON object")
    return value


def _events(document: dict) -> dict:
    """The document's `hooks` object, created in the document when absent."""
    hooks = document.get("hooks")
    if hooks is None:
        document["hooks"] = {}
        hooks = document["hooks"]
    if not isinstance(hooks, dict):
        raise InstallFault("the `hooks` value is not an object")
    return hooks


def _commands(groups: object) -> list[str]:
    if not isinstance(groups, list):
        raise InstallFault("a hook event is not a list of matcher groups")
    commands = []
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
            raise InstallFault("a matcher group has no `hooks` list")
        for entry in group["hooks"]:
            if isinstance(entry, dict) and isinstance(entry.get("command"), str):
                commands.append(entry["command"])
    return commands


def _held_as_declared(groups: list, agent: str, event: str) -> bool:
    """Whether a group at this event holds the agent's entry exactly as `ENTRIES` declares it
    now: the declared matcher (none when none is declared), type, command and timeout. An entry
    under another matcher, or with another type or timeout, is reported stale and replaced."""
    wanted = ENTRIES[agent]["events"][event]
    declared = {"type": "command", "command": _command(agent), "timeout": TIMEOUT}
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
            continue
        if group.get("matcher") != wanted:
            continue
        if any(
            isinstance(entry, dict)
            and all(entry.get(key) == value for key, value in declared.items())
            for entry in group["hooks"]
        ):
            return True
    return False


def _hook_events(document: dict) -> dict:
    """The document's `hooks` object, every event in it checked to be a list of matcher groups."""
    events = document.get("hooks")
    if events is None:
        return {}
    if not isinstance(events, dict):
        raise InstallFault("the `hooks` value is not an object")
    for groups in events.values():
        _commands(groups)
    return events


def _states(document: dict, agent: str) -> dict:
    events = _hook_events(document)
    report = {}
    for event in ENTRIES[agent]["events"]:
        groups = events.get(event, [])
        commands = _commands(groups)
        if _held_as_declared(groups, agent, event):
            report[event] = "present"
        elif _command(agent) in commands:
            report[event] = "stale"
        else:
            report[event] = "missing"
    return report


def _other_json(document: dict, agent: str) -> dict[str, str]:
    """Every event the document holds, and the programs the entries there run that are not
    Symphron's, joined in the order they sit."""
    events = _hook_events(document)
    own, found = _command(agent), {}
    for event, groups in events.items():
        names = sorted(
            {entry_name.program(command) for command in _commands(groups) if command != own}
        )
        if names:
            found[event] = ", ".join(names)
    return found


def _with_entries(document: dict, agent: str, events: list[str]) -> dict:
    for event in events:
        matcher = ENTRIES[agent]["events"][event]
        # An entry of this agent declared another way would run beside the one written now; the
        # declared entry replaces it at this event.
        hooks = _events(_without_entries(document, agent, [event]))
        entry = {"type": "command", "command": _command(agent), "timeout": TIMEOUT}
        group: dict = {"hooks": [entry]}
        if matcher:
            group = {"matcher": matcher, **group}
        hooks.setdefault(event, []).append(group)
    return document


def _without_entries(document: dict, agent: str, events: list[str]) -> dict:
    hooks = document.get("hooks")
    if not isinstance(hooks, dict):
        return document
    for event in events:
        groups = hooks.get(event)
        if not isinstance(groups, list):
            continue
        kept = []
        for group in groups:
            if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
                kept.append(group)
                continue
            remaining = [
                entry
                for entry in group["hooks"]
                if not (isinstance(entry, dict) and entry.get("command") == _command(agent))
            ]
            if remaining:
                group["hooks"] = remaining
                kept.append(group)
        if kept:
            hooks[event] = kept
        else:
            hooks.pop(event, None)
    if not hooks:
        document.pop("hooks", None)
    return document


def block_body(reply_form: str) -> str:
    """The text of the reply-form block: the person's reply form, then the convention generated
    from the conventions, separated by a blank line."""
    return reply_form.strip() + "\n\n" + convention_text().strip()


def _block_state(text: str) -> str:
    if BEGIN in text or END in text:
        if text.count(BEGIN) == 1 and text.count(END) == 1 and text.index(BEGIN) < text.index(END):
            return "present"
        return "broken"
    return "absent"


def _with_block(text: str, body: str) -> str:
    if BEGIN in body or END in body:
        raise InstallFault("the reply-form file contains a Symphron marker")
    block = f"{BEGIN}\n{body.strip()}\n{END}"
    state = _block_state(text)
    if state == "broken":
        raise InstallFault("the reply-form markers do not pair")
    if state == "present":
        return text[: text.index(BEGIN)] + block + text[text.index(END) + len(END) :]
    base = text.rstrip("\n")
    return (base + "\n\n" if base else "") + block + "\n"


def _without_block(text: str) -> str:
    state = _block_state(text)
    if state == "absent":
        return text
    if state == "broken":
        raise InstallFault("the reply-form markers do not pair")
    before = text[: text.index(BEGIN)].rstrip("\r\n")
    after = text[text.index(END) + len(END) :].lstrip("\r\n")
    remainder = f"{before}\n{after}" if before else after
    if remainder and not remainder.endswith("\n"):
        remainder += "\n"
    return remainder


def _plan_agents(home: Path, reply_form: Path | None) -> list[dict]:
    agents = []
    for agent, spec in ENTRIES.items():
        path = home / spec["file"]
        present = path.exists()
        entries: dict[str, str] = {event: "absent" for event in spec["events"]}
        status = "absent"
        if present:
            try:
                if spec.get("kind") == "yaml":
                    entries = hermes_hooks.states(
                        read_text(path), path, spec["events"], _command(agent), TIMEOUT
                    )
                else:
                    entries = _states(_read_json(path), agent)
                status = "present"
            except InstallFault:
                status = "refused"
                entries = {event: "unknown" for event in spec["events"]}
        if present:
            skills = {
                name: _PLAN_SKILL_STATES.get(state, "refused")
                for name, state in _skill_states(home, agent).items()
            }
        else:
            skills = {name: "absent" for name in SKILLS}
        agents.append(
            {
                "name": agent,
                "file": str(path),
                "present": present,
                "status": status,
                "entries": entries,
                "reply_form": "not requested",
                "skills": skills,
            }
        )
    for carrier, relative in BLOCKS.items():
        path = home / relative
        if reply_form is None:
            state_text = "not requested"
        elif not path.exists():
            state_text = "would create"
        else:
            try:
                state_text = _block_state(read_text(path))
                state_text = {"present": "would replace", "absent": "would write"}.get(
                    state_text, state_text
                )
            except InstallFault:
                state_text = "refused"
        named = next(a for a in agents if a["name"] == carrier)
        named["reply_form"] = state_text
        named["block_file"] = str(path)
    return agents


def plan(home: Path, *, reply_form: Path | None = None) -> dict:
    """The report of what an apply would do; nothing is written."""
    if reply_form is not None:
        source = read_text(reply_form)
        if BEGIN in source or END in source:
            raise InstallFault(f"{reply_form} contains a Symphron marker")
    return {"agents": _plan_agents(home, reply_form)}


def apply(home: Path, state: Path, *, reply_form: Path | None = None) -> dict:
    """Write the entries and the block, one backup for the whole run; restore everything on a
    failure."""
    body = None
    if reply_form is not None:
        source = read_text(reply_form)
        if BEGIN in source or END in source:
            raise InstallFault(f"{reply_form} contains a Symphron marker")
        body = block_body(source)
    run = Run(state)
    results = []
    try:
        for agent, spec in ENTRIES.items():
            path = home / spec["file"]
            if not path.exists():
                results.append({"name": agent, "file": str(path), "status": "absent"})
                continue
            try:
                if spec.get("kind") == "yaml":
                    text = read_text(path)
                    updated, added, created, block = hermes_hooks.with_entries(
                        text, path, spec["events"], _command(agent), TIMEOUT
                    )
                    if not added:
                        results.append({"name": agent, "file": str(path), "status": "present"})
                        continue
                    run.record(
                        path,
                        kind="hooks-yaml",
                        agent=agent,
                        added=added,
                        created=created,
                        block=block,
                    )
                    atomic_text(path, updated)
                    run.wrote(path)
                    results.append({"name": agent, "file": str(path), "status": "written"})
                    continue
                document = _read_json(path)
                added = [e for e, s in _states(document, agent).items() if s != "present"]
                if not added:
                    results.append({"name": agent, "file": str(path), "status": "present"})
                    continue
                wanted = _with_entries(copy.deepcopy(document), agent, added)
            except InstallFault as fault:
                results.append({"name": agent, "file": str(path), "status": f"refused: {fault}"})
                continue
            run.record(path, kind="hooks", agent=agent, added=added)
            atomic_text(path, json.dumps(wanted, indent=2, ensure_ascii=False) + "\n")
            run.wrote(path)
            results.append({"name": agent, "file": str(path), "status": "written"})
        for agent in ENTRIES:
            if not (home / ENTRIES[agent]["file"]).exists():
                continue
            for name in SKILLS:
                path = _skill_path(home, agent, name)
                wanted = skill_text(name)
                try:
                    if path.exists() and read_text(path) == wanted:
                        results.append({"name": "skill", "file": str(path), "status": "present"})
                        continue
                except InstallFault as fault:
                    results.append(
                        {"name": "skill", "file": str(path), "status": f"refused: {fault}"}
                    )
                    continue
                folders = [p for p in (path.parent.parent, path.parent) if not p.exists()]
                run.record(path, kind="skill", agent=agent, added=[name], folders=folders)
                atomic_text(path, wanted)
                run.wrote(path)
                results.append({"name": "skill", "file": str(path), "status": "written"})
        if body is not None:
            for carrier, relative in BLOCKS.items():
                path = home / relative
                try:
                    text = read_text(path) if path.exists() else ""
                    updated = _with_block(text, body)
                except InstallFault as fault:
                    results.append(
                        {
                            "name": carrier,
                            "file": str(path),
                            "status": f"refused: {fault}",
                        }
                    )
                    continue
                if updated == text:
                    results.append({"name": carrier, "file": str(path), "status": "present"})
                    continue
                run.record(path, kind="block", agent=carrier, added=[])
                atomic_text(path, updated)
                run.wrote(path)
                results.append({"name": carrier, "file": str(path), "status": "written"})
        run.finish()
    except InstallFault:
        run.rollback()
        raise
    except BaseException as error:
        run.rollback()
        if not isinstance(error, Exception):
            raise
        raise InstallFault(
            f"the apply failed ({type(error).__name__}: {error}); "
            "every file of the run was restored"
        ) from error
    return {"run": run.name if run.items else None, "agents": results}


def _runs(state: Path) -> list[Path]:
    root = state / "install"
    return sorted(path for path in root.iterdir() if path.is_dir()) if root.exists() else []


def uninstall(state: Path) -> dict:
    """Remove what every recorded run wrote and check each file against its recorded hash."""
    runs = _runs(state)
    if not runs:
        raise InstallFault(f"no installation run is recorded under {state / 'install'}")
    files = []
    for run in reversed(runs):
        manifest_path = run / "manifest.json"
        try:
            manifest = reading.loads(manifest_path.read_text(encoding="utf-8"))
            if not (isinstance(manifest, dict) and isinstance(manifest.get("items"), list)):
                raise ValueError("the manifest has no list of items")
        except (OSError, ValueError) as error:
            files.append({"file": str(manifest_path), "status": f"interrupted: {error}"})
            continue
        drift = False
        for item in manifest["items"]:
            named = item.get("file") if isinstance(item, dict) else None
            try:
                path = Path(item["file"])
                result = _remove_item(run, item, path)
            except Exception as error:
                drift = True
                files.append(
                    {
                        "file": named if isinstance(named, str) else str(manifest_path),
                        "status": f"refused: {type(error).__name__}: {error}",
                    }
                )
                continue
            files.append(result)
            if result["status"] == "mismatch":
                drift = True
        prune_created([item for item in manifest["items"] if isinstance(item, dict)])
        if not drift and run.exists():
            shutil.rmtree(run)
    return {"runs": [path.name for path in runs if path.exists()], "files": files}


def _remove_item(run: Path, item: dict, path: Path) -> dict:
    if not path.exists():
        if item["before_exists"]:
            atomic_bytes(path, (run / item["before"]).read_bytes(), item["mode"])
        return {"file": str(path), "status": "restored"}
    current = sha256(path.read_bytes())
    if item["before_exists"] and current == item["before_sha256"]:
        return {"file": str(path), "status": "restored"}
    if item.get("after_sha256") and current == item["after_sha256"]:
        if item["before_exists"]:
            atomic_bytes(path, (run / item["before"]).read_bytes(), item["mode"])
            digest = sha256(path.read_bytes())
            status = "restored" if digest == item["before_sha256"] else "mismatch"
            return {
                "file": str(path),
                "status": status,
                "before_sha256": item["before_sha256"],
                "now_sha256": digest,
            }
        remove_created(path)
        return {"file": str(path), "status": "restored"}
    if item["kind"] == "skill":
        return {
            "file": str(path),
            "status": "mismatch",
            "before_sha256": item["before_sha256"],
            "now_sha256": current,
        }
    if item["kind"] == "hooks":
        document = _without_entries(copy.deepcopy(_read_json(path)), item["agent"], item["added"])
        text = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
    elif item["kind"] == "hooks-yaml":
        text = hermes_hooks.without_entries(
            read_text(path),
            path,
            ENTRIES[item["agent"]]["events"],
            _command(item["agent"]),
            item["added"],
            item.get("created", []),
            item.get("block_created", False),
        )
    else:
        text = _without_block(read_text(path))
    atomic_text(path, text)
    digest = sha256(path.read_bytes())
    if item["before_exists"] and digest == item["before_sha256"]:
        return {"file": str(path), "status": "restored"}
    if not item["before_exists"] and text.strip() == "":
        remove_created(path)
        return {"file": str(path), "status": "restored"}
    return {
        "file": str(path),
        "status": "mismatch",
        "before_sha256": item["before_sha256"],
        "now_sha256": digest,
    }
