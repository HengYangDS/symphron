"""Install, check and uninstall what Symphron writes into each agent's own configuration: the
delivery hook entries that call `symphron hook <agent>`, and the reply-form block the person
supplies. A plan comes before any write; each applying run keeps one numbered backup and restores
every file of the run when a write fails; an uninstall removes only what the run wrote and checks
each file against its recorded hash."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import time
from pathlib import Path

BEGIN = "<!-- symphron:reply-form:begin -->"
END = "<!-- symphron:reply-form:end -->"
TIMEOUT = 15

# The events each agent's delivery answers on; a matcher, when stated, narrows `SessionStart`.
ENTRIES = {
    "claude-code": {
        "file": ".claude/settings.json",
        "events": {"UserPromptSubmit": None, "SessionStart": "resume|compact", "Stop": None},
    },
    "codex": {
        "file": ".codex/hooks.json",
        "events": {"UserPromptSubmit": None, "SessionStart": "resume|compact", "Stop": None},
    },
}
# The carriers that hold the reply form as one marked block; Claude Code's carrier is the person's
# own output style, which this command reports and does not write.
BLOCKS = {"codex": ".codex/AGENTS.md", "hermes": ".hermes/SOUL.md"}


class InstallFault(Exception):
    """The installation cannot be carried out as asked."""


def _command(agent: str) -> str:
    return f"symphron hook {agent}"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as error:
        raise InstallFault(f"{path} cannot be read as JSON ({error})") from None
    if not isinstance(value, dict):
        raise InstallFault(f"{path} is not a JSON object")
    return value


def _events(document: dict) -> dict:
    hooks = document.get("hooks", {})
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


def _states(document: dict, agent: str) -> dict:
    events = _events(document)
    return {
        event: ("present" if _command(agent) in _commands(events.get(event, [])) else "missing")
        for event in ENTRIES[agent]["events"]
    }


def _with_entries(document: dict, agent: str) -> dict:
    events = _events(document)
    for event, matcher in ENTRIES[agent]["events"].items():
        groups = events.setdefault(event, [])
        if _command(agent) in _commands(groups):
            continue
        entry = {"type": "command", "command": _command(agent), "timeout": TIMEOUT}
        group: dict = {"hooks": [entry]}
        if matcher:
            group = {"matcher": matcher, **group}
        groups.append(group)
    return document


def _without_entries(document: dict, agent: str) -> dict:
    events = _events(document)
    for event in ENTRIES[agent]["events"]:
        groups = events.get(event)
        if not isinstance(groups, list):
            continue
        kept = []
        for group in groups:
            if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
                kept.append(group)
                continue
            group["hooks"] = [
                entry
                for entry in group["hooks"]
                if not (isinstance(entry, dict) and entry.get("command") == _command(agent))
            ]
            kept.append(group)
        events[event] = kept
    return document


def _block_state(text: str) -> str:
    if BEGIN in text or END in text:
        if text.count(BEGIN) == 1 and text.count(END) == 1 and text.index(BEGIN) < text.index(END):
            return "present"
        return "broken"
    return "absent"


def _with_block(text: str, body: str) -> str:
    body = body.strip()
    block = f"{BEGIN}\n{body}\n{END}"
    if _block_state(text) == "broken":
        raise InstallFault("the reply-form markers do not pair")
    if _block_state(text) == "present":
        head = text[: text.index(BEGIN)].rstrip("\n")
        tail = text[text.index(END) + len(END) :].strip("\n")
        parts = [part for part in (head, block, tail) if part]
        return "\n\n".join(parts) + "\n"
    head = text.rstrip("\n")
    return (head + "\n\n" if head else "") + block + "\n"


def _without_block(text: str) -> str:
    if _block_state(text) == "absent":
        return text
    if _block_state(text) == "broken":
        raise InstallFault("the reply-form markers do not pair")
    head = text[: text.index(BEGIN)].rstrip("\n")
    tail = text[text.index(END) + len(END) :].strip("\n")
    parts = [part for part in (head, tail) if part]
    return "\n\n".join(parts) + "\n" if parts else ""


def _write(path: Path, text: str) -> None:
    """Replace a file in one step, so that a reader sees the old text or the new one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    scratch.write_text(text, encoding="utf-8")
    os.replace(scratch, path)


class _Run:
    """One applying run's backup: each touched file's bytes before the first write of it."""

    def __init__(self, state: Path):
        self.state = state
        self.name = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + f"-{os.getpid()}"
        self.root = state / "install" / self.name
        self.items: list[dict] = []
        self.finished = False

    def record(self, path: Path, kind: str, agent: str | None) -> None:
        if any(item["file"] == str(path) for item in self.items):
            return
        exists = path.exists()
        before = path.read_bytes() if exists else None
        if self.root.exists() is False:
            self.root.mkdir(parents=True, exist_ok=True)
        index = len(self.items)
        name = f"before-{index}"
        if before is not None:
            (self.root / name).write_bytes(before)
        self.items.append(
            {
                "file": str(path),
                "kind": kind,
                "agent": agent,
                "before_exists": exists,
                "before_sha256": _sha256(before) if before is not None else None,
                "before": name if before is not None else None,
            }
        )

    def finish(self) -> None:
        if not self.items:
            return
        for item in self.items:
            path = Path(item["file"])
            item["after_sha256"] = _sha256(path.read_bytes()) if path.exists() else None
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "manifest.json").write_text(
            json.dumps({"run": self.name, "items": self.items}, indent=2) + "\n",
            encoding="utf-8",
        )
        self.finished = True

    def rollback(self) -> None:
        for item in reversed(self.items):
            path = Path(item["file"])
            unchanged = (
                _sha256(path.read_bytes()) == item["before_sha256"]
                if path.exists() and item["before_exists"]
                else not path.exists() and not item["before_exists"]
            )
            if unchanged:
                continue
            if item["before_exists"]:
                _write(path, (self.root / item["before"]).read_text(encoding="utf-8"))
            else:
                path.unlink(missing_ok=True)
        if self.root.exists():
            shutil.rmtree(self.root)


def _plan_agents(home: Path, reply_form: Path | None) -> list[dict]:
    agents = []
    for agent, spec in ENTRIES.items():
        path = home / spec["file"]
        present = path.exists()
        entries: dict[str, str] = {event: "absent" for event in spec["events"]}
        status = "absent"
        if present:
            try:
                entries = _states(_load_json(path), agent)
                status = "present"
            except InstallFault:
                status = "refused"
        agents.append(
            {
                "name": agent,
                "file": str(path),
                "present": present,
                "status": status,
                "entries": entries,
                "reply_form": "unsupported",
            }
        )
    soul = home / BLOCKS["hermes"]
    agents.append(
        {
            "name": "hermes",
            "file": str(soul),
            "present": soul.exists(),
            "status": "block only",
            "entries": {},
            "reply_form": "absent"
            if not soul.exists()
            else _block_state(soul.read_text(encoding="utf-8")),
        }
    )
    codex = next(agent for agent in agents if agent["name"] == "codex")
    block = home / BLOCKS["codex"]
    codex["reply_form"] = (
        "absent" if not block.exists() else _block_state(block.read_text(encoding="utf-8"))
    )
    if reply_form is None:
        for agent in agents:
            agent["reply_form"] = "not requested"
    return agents


def plan(home: Path, state: Path, *, reply_form: Path | None = None) -> dict:
    """The report of what an apply would do; nothing is written."""
    return {"agents": _plan_agents(home, reply_form)}


def apply(home: Path, state: Path, *, reply_form: Path | None = None) -> dict:
    """Write the entries and the block, one backup for the whole run; restore everything on a
    failure."""
    run = _Run(state)
    results = []
    try:
        for agent, spec in ENTRIES.items():
            path = home / spec["file"]
            if not path.exists():
                results.append({"name": agent, "file": str(path), "status": "absent"})
                continue
            try:
                document = _load_json(path)
                wanted = _with_entries(copy.deepcopy(document), agent)
            except InstallFault as fault:
                results.append({"name": agent, "file": str(path), "status": f"refused: {fault}"})
                continue
            if wanted == document:
                results.append({"name": agent, "file": str(path), "status": "present"})
                continue
            run.record(path, "hooks", agent)
            _write(path, json.dumps(wanted, indent=2, ensure_ascii=False) + "\n")
            results.append({"name": agent, "file": str(path), "status": "written"})
        if reply_form is not None:
            try:
                body = reply_form.read_text(encoding="utf-8")
            except OSError as error:
                raise InstallFault(f"{reply_form} cannot be read ({error})") from None
            for carrier, relative in BLOCKS.items():
                path = home / relative
                text = path.read_text(encoding="utf-8") if path.exists() else ""
                try:
                    updated = _with_block(text, body)
                except InstallFault as fault:
                    results.append(
                        {"name": carrier, "file": str(path), "status": f"refused: {fault}"}
                    )
                    continue
                if updated == text:
                    results.append({"name": carrier, "file": str(path), "status": "present"})
                    continue
                run.record(path, "block", carrier)
                _write(path, updated)
                results.append({"name": carrier, "file": str(path), "status": "written"})
        run.finish()
    except OSError as error:
        run.rollback()
        raise InstallFault(
            f"a write failed ({error}); every file of the run was restored"
        ) from None
    return {"run": run.name if run.finished else None, "agents": results}


def _latest_run(state: Path) -> Path:
    root = state / "install"
    runs = sorted(path for path in root.iterdir() if path.is_dir()) if root.exists() else []
    if not runs:
        raise InstallFault(f"no installation run is recorded under {root}")
    return runs[-1]


def uninstall(state: Path) -> dict:
    """Remove what the newest run wrote and check every file against its recorded hash."""
    run = _latest_run(state)
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    files = []
    for item in manifest["items"]:
        path = Path(item["file"])
        if not path.exists():
            files.append({"file": str(path), "status": "missing"})
            continue
        current = _sha256(path.read_bytes())
        if current == item.get("after_sha256"):
            if item["before_exists"]:
                _write(path, (run / item["before"]).read_text(encoding="utf-8"))
                files.append({"file": str(path), "status": "restored"})
            else:
                path.unlink(missing_ok=True)
                files.append({"file": str(path), "status": "restored"})
            continue
        if item["kind"] == "hooks":
            text = (
                json.dumps(
                    _without_entries(copy.deepcopy(_load_json(path)), item["agent"]),
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n"
            )
        else:
            text = _without_block(path.read_text(encoding="utf-8"))
        _write(path, text)
        files.append(
            {
                "file": str(path),
                "status": "mismatch",
                "before_sha256": item["before_sha256"],
                "now_sha256": _sha256(path.read_bytes()),
            }
        )
    shutil.rmtree(run)
    return {"run": manifest["run"], "files": files}


def check(home: Path, state: Path) -> dict:
    """Report the state of each agent's delivery and block, the command, and any unreleased run."""
    agents = []
    for agent, spec in ENTRIES.items():
        path = home / spec["file"]
        if not path.exists():
            agents.append({"name": agent, "present": False, "entries": {}, "reply_form": "absent"})
            continue
        try:
            entries = _states(_load_json(path), agent)
        except InstallFault:
            entries = {event: "unreadable" for event in spec["events"]}
        agents.append({"name": agent, "present": True, "entries": entries, "reply_form": "—"})
    for agent, relative in BLOCKS.items():
        path = home / relative
        state_text = (
            "absent" if not path.exists() else _block_state(path.read_text(encoding="utf-8"))
        )
        named = next((a for a in agents if a["name"] == agent), None)
        if named is None:
            named = {
                "name": agent,
                "present": path.exists(),
                "entries": {},
                "reply_form": state_text,
            }
            agents.append(named)
        named["reply_form"] = state_text
    hermes = next(agent for agent in agents if agent["name"] == "hermes")
    hermes["supported"] = False
    runs = state / "install"
    return {
        "agents": agents,
        "command": shutil.which("symphron"),
        "fix": "put `symphron` on PATH before the hooks can run",
        "runs": sorted(path.name for path in runs.iterdir()) if runs.exists() else [],
    }
