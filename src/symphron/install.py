"""Install, check and uninstall what Symphron writes into each agent's own configuration: the
delivery hook entries that call `symphron hook <agent>`, and the reply-form block the person
supplies. A plan comes before any write; each applying run keeps one numbered backup, written
beside a manifest before the first write, and restores every file of the run when a write fails; an
uninstall removes only what the run wrote and checks each file against its recorded hash."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import tempfile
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


def _atomic_bytes(path: Path, data: bytes, mode: int | None = None) -> None:
    """Replace a file's bytes in one step, keeping its mode and its symbolic link."""
    target = path.resolve() if path.is_symlink() else path
    target.parent.mkdir(parents=True, exist_ok=True)
    if mode is None and target.exists():
        mode = target.stat().st_mode & 0o7777
    descriptor, scratch = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    scratch_path = Path(scratch)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(scratch_path, mode if mode is not None else 0o600)
        os.replace(scratch_path, target)
    except BaseException:
        scratch_path.unlink(missing_ok=True)
        raise


def _atomic_text(path: Path, text: str) -> None:
    _atomic_bytes(path, text.encode("utf-8"))


def _read_text(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise InstallFault(f"{path} cannot be read as UTF-8 text ({error})") from None


def _read_json(path: Path) -> dict:
    try:
        value = json.loads(_read_text(path))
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


def _states(document: dict, agent: str) -> dict:
    events = document.get("hooks")
    events = events if isinstance(events, dict) else {}
    report = {}
    for event in ENTRIES[agent]["events"]:
        groups = events.get(event, [])
        report[event] = "present" if _command(agent) in _commands(groups) else "missing"
    return report


def _with_entries(document: dict, agent: str, events: list[str]) -> dict:
    hooks = _events(document)
    for event in events:
        matcher = ENTRIES[agent]["events"][event]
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
            elif len(groups) > 1 or group.get("matcher"):
                group["hooks"] = []
                kept.append(group)
        if kept:
            hooks[event] = kept
        else:
            hooks.pop(event, None)
    if not hooks:
        document.pop("hooks", None)
    return document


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
    if not text:
        return block + "\n"
    separator = "\n" if text.endswith("\n\n") else "\n\n"
    return text + separator + block + "\n"


def _without_block(text: str) -> str:
    state = _block_state(text)
    if state == "absent":
        return text
    if state == "broken":
        raise InstallFault("the reply-form markers do not pair")
    return text[: text.index(BEGIN)] + text[text.index(END) + len(END) :]


class _Run:
    """One applying run's backup. The manifest is written before the first write of each file, so
    an interrupted run can always be restored."""

    def __init__(self, state: Path):
        self.name = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + f"-{os.getpid()}"
        self.root = state / "install" / self.name
        self.items: list[dict] = []

    def _persist(self) -> None:
        if not self.items:
            return
        self.root.mkdir(parents=True, exist_ok=True)
        os.chmod(self.root, 0o700)
        payload = json.dumps({"run": self.name, "items": self.items}, indent=2) + "\n"
        _atomic_bytes(self.root / "manifest.json", payload.encode("utf-8"), 0o600)

    def record(self, path: Path, *, kind: str, agent: str | None, added: list[str]) -> None:
        if any(item["file"] == str(path) for item in self.items):
            return
        exists = path.exists()
        data = path.read_bytes() if exists else None
        item = {
            "file": str(path),
            "kind": kind,
            "agent": agent,
            "added": added,
            "before_exists": exists,
            "before_sha256": _sha256(data) if data is not None else None,
            "mode": (path.stat().st_mode & 0o7777) if exists else None,
            "before": None,
            "after_sha256": None,
        }
        if data is not None:
            name = f"before-{len(self.items)}"
            self.root.mkdir(parents=True, exist_ok=True)
            os.chmod(self.root, 0o700)
            _atomic_bytes(self.root / name, data, 0o600)
            item["before"] = name
        self.items.append(item)
        self._persist()

    def wrote(self, path: Path) -> None:
        for item in self.items:
            if item["file"] == str(path):
                item["after_sha256"] = _sha256(path.read_bytes())
        self._persist()

    def finish(self) -> None:
        self._persist()

    def restore(self, item: dict) -> None:
        path = Path(item["file"])
        if item["before_exists"]:
            _atomic_bytes(path, (self.root / item["before"]).read_bytes(), item["mode"])
        else:
            path.unlink(missing_ok=True)

    def rollback(self) -> None:
        errors = []
        for item in reversed(self.items):
            try:
                path = Path(item["file"])
                unchanged = (
                    _sha256(path.read_bytes()) == item["before_sha256"]
                    if path.exists() and item["before_exists"]
                    else not path.exists() and not item["before_exists"]
                )
                if unchanged:
                    continue
                self.restore(item)
                if item["before_exists"] and _sha256(path.read_bytes()) != item["before_sha256"]:
                    errors.append(str(path))
            except OSError as error:
                errors.append(f"{item['file']} ({error})")
        if self.root.exists():
            shutil.rmtree(self.root)
        if errors:
            raise InstallFault(f"the run could not be restored at: {', '.join(errors)}")


def _plan_agents(home: Path, reply_form: Path | None) -> list[dict]:
    agents = []
    for agent, spec in ENTRIES.items():
        path = home / spec["file"]
        present = path.exists()
        entries: dict[str, str] = {event: "absent" for event in spec["events"]}
        status = "absent"
        if present:
            try:
                entries = _states(_read_json(path), agent)
                status = "present"
            except InstallFault:
                status = "refused"
                entries = {event: "unknown" for event in spec["events"]}
        agents.append(
            {
                "name": agent,
                "file": str(path),
                "present": present,
                "status": status,
                "entries": entries,
                "reply_form": "not requested",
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
                state_text = _block_state(_read_text(path))
                state_text = "would replace" if state_text == "present" else state_text
            except InstallFault:
                state_text = "refused"
        named = next((a for a in agents if a["name"] == carrier), None)
        if named is None:
            agents.append(
                {
                    "name": carrier,
                    "file": str(path),
                    "present": path.exists(),
                    "status": "block only",
                    "entries": {},
                    "reply_form": state_text,
                }
            )
        else:
            named["reply_form"] = state_text
            named["block_file"] = str(path)
    return agents


def plan(home: Path, state: Path, *, reply_form: Path | None = None) -> dict:
    """The report of what an apply would do; nothing is written."""
    if reply_form is not None:
        body = _read_text(reply_form)
        if BEGIN in body or END in body:
            raise InstallFault(f"{reply_form} contains a Symphron marker")
    return {"agents": _plan_agents(home, reply_form)}


def apply(home: Path, state: Path, *, reply_form: Path | None = None) -> dict:
    """Write the entries and the block, one backup for the whole run; restore everything on a
    failure."""
    body = None
    if reply_form is not None:
        body = _read_text(reply_form)
        if BEGIN in body or END in body:
            raise InstallFault(f"{reply_form} contains a Symphron marker")
    run = _Run(state)
    results = []
    try:
        for agent, spec in ENTRIES.items():
            path = home / spec["file"]
            if not path.exists():
                results.append({"name": agent, "file": str(path), "status": "absent"})
                continue
            try:
                document = _read_json(path)
                added = [e for e, s in _states(document, agent).items() if s == "missing"]
                if not added:
                    results.append({"name": agent, "file": str(path), "status": "present"})
                    continue
                wanted = _with_entries(copy.deepcopy(document), agent, added)
            except InstallFault as fault:
                results.append({"name": agent, "file": str(path), "status": f"refused: {fault}"})
                continue
            run.record(path, kind="hooks", agent=agent, added=added)
            _atomic_text(path, json.dumps(wanted, indent=2, ensure_ascii=False) + "\n")
            run.wrote(path)
            results.append({"name": agent, "file": str(path), "status": "written"})
        if body is not None:
            for carrier, relative in BLOCKS.items():
                path = home / relative
                try:
                    text = _read_text(path) if path.exists() else ""
                    updated = _with_block(text, body)
                except InstallFault as fault:
                    results.append(
                        {"name": carrier, "file": str(path), "status": f"refused: {fault}"}
                    )
                    continue
                if updated == text:
                    results.append({"name": carrier, "file": str(path), "status": "present"})
                    continue
                run.record(path, kind="block", agent=carrier, added=[])
                _atomic_text(path, updated)
                run.wrote(path)
                results.append({"name": carrier, "file": str(path), "status": "written"})
        run.finish()
    except InstallFault:
        run.rollback()
        raise
    except OSError as error:
        run.rollback()
        raise InstallFault(
            f"a write failed ({error}); every file of the run was restored"
        ) from None
    return {"run": run.name if run.items else None, "agents": results}


def _runs(state: Path) -> list[Path]:
    root = state / "install"
    return sorted(path for path in root.iterdir() if path.is_dir()) if root.exists() else []


def uninstall(state: Path) -> dict:
    """Remove what every recorded run wrote and check each file against its recorded hash."""
    runs = _runs(state)
    if not runs:
        raise InstallFault(f"no installation run is recorded under {state / 'install'}")
    files, kept = [], []
    for run in reversed(runs):
        manifest_path = run / "manifest.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            kept.append(run.name)
            files.append({"file": str(manifest_path), "status": f"interrupted: {error}"})
            continue
        drift = False
        for item in manifest["items"]:
            path = Path(item["file"])
            try:
                result = _remove_item(run, item, path)
            except InstallFault as fault:
                drift = True
                files.append({"file": str(path), "status": f"refused: {fault}"})
                continue
            files.append(result)
            if result["status"] in ("mismatch", "missing"):
                drift = True
        if drift:
            kept.append(run.name)
        elif run.exists():
            shutil.rmtree(run)
    return {"runs": [path.name for path in runs], "files": files}


def _remove_item(run: Path, item: dict, path: Path) -> dict:
    if not path.exists():
        if item["before_exists"]:
            _atomic_bytes(path, (run / item["before"]).read_bytes(), item["mode"])
            return {"file": str(path), "status": "restored"}
        return {"file": str(path), "status": "missing"}
    current = _sha256(path.read_bytes())
    if item.get("after_sha256") and current == item["after_sha256"]:
        if item["before_exists"]:
            _atomic_bytes(path, (run / item["before"]).read_bytes(), item["mode"])
            digest = _sha256(path.read_bytes())
            status = "restored" if digest == item["before_sha256"] else "mismatch"
            return {
                "file": str(path),
                "status": status,
                "before_sha256": item["before_sha256"],
                "now_sha256": digest,
            }
        path.unlink(missing_ok=True)
        return {"file": str(path), "status": "restored"}
    if item["kind"] == "hooks":
        document = _without_entries(copy.deepcopy(_read_json(path)), item["agent"], item["added"])
        text = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
    else:
        text = _without_block(_read_text(path))
    _atomic_text(path, text)
    digest = _sha256(path.read_bytes())
    if item["before_exists"] and digest == item["before_sha256"]:
        return {"file": str(path), "status": "restored"}
    if not item["before_exists"] and text.strip() == "":
        path.unlink(missing_ok=True)
        return {"file": str(path), "status": "restored"}
    return {
        "file": str(path),
        "status": "mismatch",
        "before_sha256": item["before_sha256"],
        "now_sha256": digest,
    }


def check(home: Path, state: Path) -> dict:
    """Report the state of each agent's delivery and block, the command, and any unreleased run."""
    agents = []
    for agent, spec in ENTRIES.items():
        path = home / spec["file"]
        if not path.exists():
            agents.append({"name": agent, "present": False, "entries": {}, "reply_form": "absent"})
            continue
        try:
            document = _read_json(path)
            entries = _states(document, agent)
            style = document.get("outputStyle") if agent == "claude-code" else "—"
        except InstallFault:
            entries = {event: "unreadable" for event in spec["events"]}
            style = "—"
        agents.append(
            {
                "name": agent,
                "present": True,
                "entries": entries,
                "reply_form": "—",
                "output_style": style,
            }
        )
    for carrier, relative in BLOCKS.items():
        path = home / relative
        try:
            state_text = "absent" if not path.exists() else _block_state(_read_text(path))
        except InstallFault:
            state_text = "unreadable"
        named = next((a for a in agents if a["name"] == carrier), None)
        if named is None:
            agents.append(
                {
                    "name": carrier,
                    "present": path.exists(),
                    "entries": {},
                    "reply_form": state_text,
                }
            )
        else:
            named["reply_form"] = state_text
            named["block_file"] = str(path)
    hermes = next(agent for agent in agents if agent["name"] == "hermes")
    hermes["supported"] = False
    runs = _runs(state)
    return {
        "agents": agents,
        "command": shutil.which("symphron"),
        "fix": "put `symphron` on PATH before the hooks can run",
        "runs": [{"name": run.name, "manifest": (run / "manifest.json").exists()} for run in runs],
    }
