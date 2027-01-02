"""Install and uninstall what Symphron writes into each agent's own configuration: the delivery
hook entries that call `symphron hook <agent>`, and the reply-form block holding the person's reply
form followed by the convention generated from the conventions. A plan comes before any write; each
applying run keeps one numbered backup, written beside a manifest before the first write, and
restores every file of the run when a write fails; an uninstall removes only what the run wrote
and checks each file against its recorded hash."""

from __future__ import annotations

import copy
import json
import os
import shutil
from pathlib import Path

from .. import reading
from . import hermes_hooks
from .faults import InstallFault
from .fileio import atomic_bytes, atomic_text, read_text, remove_created, sha256
from .hooks_json import with_entries, without_entries
from .inspect import (
    BEGIN,
    BLOCKS,
    END,
    ENTRIES,
    SKILL_FOLDERS,
    SKILLS,
    TIMEOUT,
    Inspect,
    block_body,
    block_state,
    command,
    read_json,
    skill_path,
    skill_text,
    states,
)
from .install_run import Run, prune_created
from .report import (
    ApplyAgent,
    ApplyReport,
    FileReport,
    PlanAgent,
    PlanReport,
    UninstallReport,
)

_PLAN_SKILL_STATES = {
    "matching": "present",
    "different": "would replace",
    "absent": "would write",
}
_TARGETS = (
    *(Path(spec["file"]) for spec in ENTRIES.values()),
    *(Path(relative) for relative in BLOCKS.values()),
    *(Path(SKILL_FOLDERS[agent]) / name / "SKILL.md" for agent in SKILL_FOLDERS for name in SKILLS),
)


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise InstallFault(f"{path} cannot be read ({error})") from None


def _document_of(path: Path, data: bytes) -> dict:
    try:
        value = reading.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as error:
        raise InstallFault(f"{path} cannot be read as JSON ({error})") from None
    if not isinstance(value, dict):
        raise InstallFault(f"{path} is not a JSON object")
    return value


def _text_of(path: Path, data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise InstallFault(f"{path} cannot be read as UTF-8 text ({error})") from None


def _with_block(text: str, body: str) -> str:
    if BEGIN in body or END in body:
        raise InstallFault("the reply-form file contains a Symphron marker")
    state = block_state(text)
    if state == "broken":
        raise InstallFault("the reply-form markers do not pair")
    newline = "\r\n" if "\r\n" in text else "\n"
    block = newline.join([BEGIN, *body.replace("\r\n", "\n").rstrip("\n").split("\n"), END])
    if state == "present":
        return text[: text.index(BEGIN)] + block + text[text.index(END) + len(END) :]
    base = text.rstrip("\r\n")
    return (base + newline * 2 if base else "") + block + newline


def _without_block(text: str, ending: str | None = None) -> str:
    state = block_state(text)
    if state == "absent":
        return text
    if state == "broken":
        raise InstallFault("the reply-form markers do not pair")
    start, end = text.index(BEGIN), text.index(END) + len(END)
    before = text[:start].rstrip("\r\n")
    after = text[end:].lstrip("\r\n")
    newline = "\r\n" if "\r\n" in text[:start] + text[end:] else "\n"
    remainder = f"{before}{newline}{after}" if before else after
    if ending is not None:
        body = remainder.rstrip("\r\n")
        return body + ending if body else ""
    if remainder and not remainder.endswith("\n"):
        remainder += newline
    return remainder


def _plan_skills(states: dict[str, str]) -> dict[str, str]:
    return {name: _PLAN_SKILL_STATES.get(state, "refused") for name, state in states.items()}


def _plan_agents(home: Path, reply_form: Path | None, body: str | None = None) -> list[dict]:
    inspect = Inspect(home)
    agents = []
    for agent in ENTRIES:
        each = inspect.agent(agent)
        if not each.present:
            status, entries, skills = (
                "absent",
                each.entries,
                {name: "absent" for name in SKILLS},
            )
        elif each.fault is not None:
            status = "refused"
            entries = {event: "unknown" for event in ENTRIES[agent]["events"]}
            skills = _plan_skills(each.skills)
        else:
            status, entries = "present", each.entries
            skills = _plan_skills(each.skills)
        agents.append(
            {
                "name": agent,
                "file": str(each.path),
                "present": each.present,
                "status": status,
                "entries": entries,
                "reply_form": "not requested",
                "skills": skills,
            }
        )
    for carrier in BLOCKS:
        block = inspect.agent(carrier).block
        if reply_form is None:
            state_text = "not requested"
        elif not block.exists:
            state_text = "would create"
        elif (
            block.state == "present"
            and body is not None
            and _with_block(block.text, body) == block.text
        ):
            state_text = "present"
        else:
            state_text = {
                "present": "would replace",
                "absent": "would write",
                "broken": "broken",
                "unreadable": "refused",
            }[block.state]
        named = next(a for a in agents if a["name"] == carrier)
        named["reply_form"] = state_text
        named["block_file"] = str(block.path)
    return agents


def plan(home: Path, *, reply_form: Path | None = None) -> PlanReport:
    """The report of what an apply would do; nothing is written."""
    body = None
    if reply_form is not None:
        source = read_text(reply_form)
        if BEGIN in source or END in source:
            raise InstallFault(f"{reply_form} contains a Symphron marker")
        body = block_body(source)
    return PlanReport(
        agents=tuple(PlanAgent(**agent) for agent in _plan_agents(home, reply_form, body))
    )


def apply(home: Path, state: Path, *, reply_form: Path | None = None) -> ApplyReport:
    """Write the entries and the block, one backup for the whole run; restore everything on a
    failure."""
    body = None
    if reply_form is not None:
        source = read_text(reply_form)
        if BEGIN in source or END in source:
            raise InstallFault(f"{reply_form} contains a Symphron marker")
        body = block_body(source)
    inspect = Inspect(home)
    run = Run(state)
    results = []
    try:
        for agent, spec in ENTRIES.items():
            path = home / spec["file"]
            each = inspect.agent(agent)
            if not each.present:
                results.append({"name": agent, "file": str(path), "status": "absent"})
                continue
            try:
                data = _read_bytes(path)
                if spec.get("kind") == "yaml":
                    text = _text_of(path, data)
                    updated, added, created, block = hermes_hooks.with_entries(
                        text, path, spec["events"], command(agent), TIMEOUT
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
                        data=data,
                    )
                    atomic_text(path, updated)
                    run.wrote(path, updated.encode("utf-8"))
                    results.append({"name": agent, "file": str(path), "status": "written"})
                    continue
                if each.fault is not None:
                    raise InstallFault(each.fault)
                document = _document_of(path, data)
                added = [e for e, s in states(document, agent).items() if s != "present"]
                if not added:
                    results.append({"name": agent, "file": str(path), "status": "present"})
                    continue
                wanted = with_entries(copy.deepcopy(document), agent, added)
            except InstallFault as fault:
                results.append({"name": agent, "file": str(path), "status": f"refused: {fault}"})
                continue
            run.record(path, kind="hooks", agent=agent, added=added, data=data)
            written = _json_text(wanted)
            atomic_text(path, written)
            run.wrote(path, written.encode("utf-8"))
            results.append({"name": agent, "file": str(path), "status": "written"})
        for agent in ENTRIES:
            try:
                os.stat(home / ENTRIES[agent]["file"])
            except FileNotFoundError:
                continue
            except OSError as error:
                results.append(
                    {
                        "name": agent,
                        "file": str(home / ENTRIES[agent]["file"]),
                        "status": f"refused: cannot be read ({error})",
                    }
                )
                continue
            for name in SKILLS:
                path = skill_path(home, agent, name)
                wanted = skill_text(name)
                written = False
                try:
                    if path.exists() and read_text(path) == wanted:
                        results.append({"name": "skill", "file": str(path), "status": "present"})
                        continue
                    base = path.resolve()
                    folders = [p for p in (base.parent.parent, base.parent) if not p.exists()]
                    run.record(path, kind="skill", agent=agent, added=[name], folders=folders)
                    atomic_text(path, wanted)
                    written = True
                except (InstallFault, OSError) as fault:
                    if not written:
                        run.forget(path)
                    results.append(
                        {
                            "name": "skill",
                            "file": str(path),
                            "status": f"refused: {fault}",
                        }
                    )
                    continue
                run.wrote(path, wanted.encode("utf-8"))
                results.append({"name": "skill", "file": str(path), "status": "written"})
        if body is not None:
            for carrier, relative in BLOCKS.items():
                path = home / relative
                try:
                    try:
                        os.stat(path)
                    except FileNotFoundError:
                        data = None
                    except OSError as error:
                        raise InstallFault(f"{path} cannot be read ({error})") from None
                    else:
                        data = _read_bytes(path)
                    text = _text_of(path, data) if data is not None else ""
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
                base = path.resolve()
                folders = [base.parent] if not base.parent.exists() else []
                run.record(
                    path,
                    kind="block",
                    agent=carrier,
                    added=[],
                    folders=folders,
                    data=data,
                    extra={"before_ending": text[len(text.rstrip("\r\n")) :]},
                )
                atomic_text(path, updated)
                run.wrote(path, updated.encode("utf-8"))
                results.append({"name": carrier, "file": str(path), "status": "written"})
        run.finish()
    except BaseException as error:
        try:
            run.rollback()
        except InstallFault as rollback:
            if isinstance(error, Exception):
                raise InstallFault(
                    f"the apply failed ({type(error).__name__}: {error}); {rollback}",
                    impact=rollback.impact,
                ) from error
            raise error from rollback
        if not isinstance(error, Exception):
            raise
        raise InstallFault(
            f"the apply failed ({type(error).__name__}: {error}); "
            "every file of the run was restored"
        ) from error
    return ApplyReport(
        run=run.name if run.items else None,
        agents=tuple(ApplyAgent(**item) for item in results),
    )


def target_home(value: object) -> Path | None:
    """The home a manifest path lies under, when it names one of the install's targets."""
    if not isinstance(value, str) or not Path(value).is_absolute():
        return None
    path = Path(value)
    for target in _TARGETS:
        if path.parts[-len(target.parts) :] == target.parts:
            return Path(*path.parts[: -len(target.parts)])
    return None


def _backup_name(item: dict) -> str | None:
    """The backup file name an item names, refusing any name that leaves its run directory."""
    name = item.get("before")
    if name is not None and (
        not isinstance(name, str) or not name or Path(name).name != name or name in (".", "..")
    ):
        raise InstallFault(f"the manifest names a backup outside its run: {name!r}")
    return name


def uninstall(state: Path, home: Path) -> UninstallReport:
    """Remove what every recorded run wrote and check each file against its recorded hash; every
    path must be under `home`, the home the run was applied to."""
    runs = Inspect(Path(), state).runs()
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
            files.append(FileReport(file=str(manifest_path), status=f"interrupted: {error}"))
            continue
        drift = False

        for item in manifest["items"]:
            named = item.get("file") if isinstance(item, dict) else None
            try:
                path = Path(item["file"])
                if target_home(item["file"]) != home:
                    raise InstallFault(f"{item['file']} is not under the install's home")
                _backup_name(item)
                result = _remove_item(run, item, path)
            except Exception as error:
                drift = True
                files.append(
                    FileReport(
                        file=named if isinstance(named, str) else str(manifest_path),
                        status=f"refused: {type(error).__name__}: {error}",
                    )
                )
                continue
            files.append(FileReport(**result))
            if result["status"] == "mismatch":
                drift = True
        prune_created(
            [
                item
                for item in manifest["items"]
                if isinstance(item, dict) and target_home(item.get("file")) == home
            ]
        )
        if not drift and run.exists():
            try:
                shutil.rmtree(run)
            except OSError as error:
                files.append(FileReport(file=str(run), status=f"refused: {error}"))
    left = tuple(path.name for path in runs if path.exists())
    return UninstallReport(runs=left, files=tuple(files))


def _before_had_hooks(run: Path, item: dict) -> bool:
    """Whether the document before the run held a `hooks` key of its own, even an empty one."""
    name = _backup_name(item)
    if not name:
        return False
    try:
        earlier = reading.loads((run / name).read_text(encoding="utf-8"))
    except OSError, ValueError:
        return False
    return isinstance(earlier, dict) and "hooks" in earlier


def _before_event_keys(run: Path, item: dict) -> tuple[str, ...]:
    """The hook event keys the document had before the run, even with an empty list."""
    name = _backup_name(item)
    if not name:
        return ()
    try:
        earlier = reading.loads((run / name).read_text(encoding="utf-8"))
    except OSError, ValueError:
        return ()
    hooks = earlier.get("hooks") if isinstance(earlier, dict) else None
    return tuple(hooks) if isinstance(hooks, dict) else ()


def _json_text(document: object) -> str:
    """JSON text for a hooks file another tool owns; a kept value holding a lone surrogate, which
    UTF-8 cannot encode, is written with its escape so the document stays whole."""
    text = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return json.dumps(document, indent=2, ensure_ascii=True) + "\n"
    return text


def _remove_item(run: Path, item: dict, path: Path) -> dict:
    link = item.get("link")
    moved = "real" in item and str(path.resolve()) != item["real"]
    if moved or (
        path.is_symlink() and (link is False or (link is None and not item.get("before_exists")))
    ):
        return {
            "file": str(path),
            "status": "mismatch",
            "before_sha256": item["before_sha256"],
            "now_sha256": sha256(path.read_bytes()) if path.exists() else None,
        }
    if not path.exists():
        if item["before_exists"]:
            atomic_bytes(path, (run / _backup_name(item)).read_bytes(), item["mode"])
        return {"file": str(path), "status": "restored"}
    current = sha256(path.read_bytes())
    if item["before_exists"] and current == item["before_sha256"]:
        return {"file": str(path), "status": "restored"}
    if item.get("after_sha256") and current == item["after_sha256"]:
        if item["before_exists"]:
            atomic_bytes(path, (run / _backup_name(item)).read_bytes(), item["mode"])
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
    kind = item.get("kind")
    if kind == "skill":
        return {
            "file": str(path),
            "status": "mismatch",
            "before_sha256": item["before_sha256"],
            "now_sha256": current,
        }
    original = None
    if kind == "hooks":
        document, changed = without_entries(
            copy.deepcopy(read_json(path)),
            item["agent"],
            item["added"],
            keep_empty_hooks=_before_had_hooks(run, item),
            keep_events=_before_event_keys(run, item),
            single=True,
        )
        if not changed:
            return {
                "file": str(path),
                "status": "mismatch",
                "before_sha256": item["before_sha256"],
                "now_sha256": current,
            }
        text = _json_text(document)
    elif kind == "hooks-yaml":
        original = read_text(path)
        text = hermes_hooks.without_entries(
            original,
            path,
            ENTRIES[item["agent"]]["events"],
            command(item["agent"]),
            item["added"],
            item.get("created", []),
            item.get("block_created", False),
        )
    elif kind == "block":
        original = read_text(path)
        text = _without_block(original, item.get("before_ending"))
    else:
        raise InstallFault(
            f"the manifest names an item of a kind this command does not know: {kind!r}"
        )
    if original is not None and text == original:
        return {
            "file": str(path),
            "status": "mismatch",
            "before_sha256": item["before_sha256"],
            "now_sha256": current,
        }
    atomic_text(path, text)
    digest = sha256(path.read_bytes())
    if item["before_exists"] and digest == item["before_sha256"]:
        return {"file": str(path), "status": "restored"}
    return {
        "file": str(path),
        "status": "mismatch",
        "before_sha256": item["before_sha256"],
        "now_sha256": digest,
    }
