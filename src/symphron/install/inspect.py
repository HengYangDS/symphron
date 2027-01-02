"""One walk of the files an install touches: what one agent holds now — its hook entries, the
other tools' entries at the same events, its skills, its reply-form block and Claude Code's output
style — read once for plan, check and apply. The declarations of what an install writes live here
too, so every caller names the same events, files and limits."""

from __future__ import annotations

import os
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from .. import reading
from ..delivery import EVENTS
from ..extraction import conventions
from . import entry_name, hermes_hooks
from .faults import InstallFault
from .fileio import read_text
from .report import CheckAgent

BEGIN = "<!-- symphron:reply-form:begin -->"
END = "<!-- symphron:reply-form:end -->"
# Each hook entry's timeout, as the conventions declare it for the hook's update to fit inside.
TIMEOUT = conventions()["hook"]["timeout_seconds"]


def _events(agent: str) -> dict:
    """The events one agent's installed hook entries name, with the start entry's matcher, as
    `delivery.events` declares the events the hook answers."""
    each = EVENTS[agent]
    events: dict[str, str | None] = {event: None for event in each.prompts}
    if each.start is not None:
        events[each.start] = "|".join(each.start_sources)
    for event in each.updates:
        events[event] = None
    return events


# The events each agent's installed hook entries name; a matcher, when stated, narrows
# `SessionStart`. Both clients state the session's start source as one of `startup`, `resume`,
# `clear`, `compact` or `fork`, and match a matcher against it; the hook projects on the sources
# after which no earlier projection stands, and answers every source when no record covers the
# directory, so `startup` is listed though it receives no projection. Codex opens a new thread for
# a clear, whose first prompt receives the projection, so its entry leaves `clear` out.
ENTRIES = {
    "claude-code": {"file": ".claude/settings.json", "events": _events("claude-code")},
    "codex": {"file": ".codex/hooks.json", "events": _events("codex")},
    "hermes": {
        "file": ".hermes/config.yaml",
        "events": _events("hermes"),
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


AGENT_HOMES = {"claude-code": ".claude", "codex": ".codex", "hermes": ".hermes"}
AGENT_HOME_VARIABLES = {"codex": "CODEX_HOME", "hermes": "HERMES_HOME"}


def agent_home(home: Path, agent: str) -> Path:
    """Where an agent keeps its configuration: its own home variable when set, else its folder
    under home."""
    variable = AGENT_HOME_VARIABLES.get(agent)
    if variable and os.environ.get(variable):
        return Path(os.environ[variable])
    return home / AGENT_HOMES[agent]


def entry_path(home: Path, agent: str) -> Path:
    """The hooks file an agent reads."""
    return agent_home(home, agent) / Path(ENTRIES[agent]["file"]).name


def block_path(home: Path, agent: str) -> Path:
    """The reply-form carrier an agent reads."""
    return agent_home(home, agent) / Path(BLOCKS[agent]).name


def skill_path(home: Path, agent: str, name: str) -> Path:
    return agent_home(home, agent) / "skills" / name / "SKILL.md"


def skill_states(home: Path, agent: str) -> dict[str, str]:
    """Each skill's installed file against the package's text: matching, different, absent or
    unreadable."""
    states = {}
    for name in SKILLS:
        path = skill_path(home, agent, name)
        try:
            os.stat(path)
        except FileNotFoundError:
            states[name] = "absent"
            continue
        except OSError:
            # a folder the user cannot search reads as absent; stat tells the two apart
            states[name] = "unreadable"
            continue
        try:
            states[name] = "matching" if read_text(path) == skill_text(name) else "different"
        except InstallFault:
            states[name] = "unreadable"
    return states


def agent_entry(agent: str, **fields) -> CheckAgent:
    """One agent's entry in the report, naming the process that runs its hooks where it is not the
    shell that runs the check."""
    return CheckAgent(name=agent, hook_host=HOOK_HOSTS.get(agent), **fields)


def command(agent: str) -> str:
    return f"symphron hook {agent}"


def read_json(path: Path) -> dict:
    try:
        value = reading.loads(read_text(path))
    except ValueError as error:
        raise InstallFault(f"{path} cannot be read as JSON ({error})") from None
    if not isinstance(value, dict):
        raise InstallFault(f"{path} is not a JSON object")
    return value


def _commands(groups: object) -> list[str]:
    if not isinstance(groups, list):
        raise InstallFault("a hook event is not a list of matcher groups")
    commands = []
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
            raise InstallFault("a matcher group has no `hooks` list")
        for entry in group["hooks"]:
            if not isinstance(entry, dict) or not isinstance(entry.get("command"), str):
                raise InstallFault("a hook entry has no string `command`")
            commands.append(entry["command"])
    return commands


def _held_as_declared(groups: list, agent: str, event: str) -> bool:
    """Whether a group at this event holds the agent's entry exactly as `ENTRIES` declares it
    now: the declared matcher (none when none is declared), type, command and timeout. An entry
    under another matcher, or with another type or timeout, is reported stale and replaced."""
    wanted = ENTRIES[agent]["events"][event]
    declared = {"type": "command", "command": command(agent), "timeout": TIMEOUT}
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
            continue
        if group.get("matcher") != wanted:
            continue
        if any(isinstance(entry, dict) and entry == declared for entry in group["hooks"]):
            return True
    return False


def hook_events(document: dict) -> dict:
    """The document's `hooks` object, every event in it checked to be a list of matcher groups."""
    if "hooks" not in document:
        return {}
    events = document["hooks"]
    if not isinstance(events, dict):
        raise InstallFault("the `hooks` value is not an object")
    for groups in events.values():
        _commands(groups)
    return events


def states(document: dict, agent: str) -> dict:
    """Each declared event as `present` (exactly one entry of this agent, the declared one),
    `stale` (any other number of entries of this agent, or one that is not the declared one) or
    `missing` (none). A second entry would run the hook twice, so the apply replaces it."""
    events = hook_events(document)
    report = {}
    for event in ENTRIES[agent]["events"]:
        groups = events.get(event, [])
        own = [entry for entry in _commands(groups) if entry == command(agent)]
        if len(own) == 1 and _held_as_declared(groups, agent, event):
            report[event] = "present"
        elif own:
            report[event] = "stale"
        else:
            report[event] = "missing"
    return report


def other_json(document: dict, agent: str) -> dict[str, str]:
    """Every event the document holds, and the programs the entries there run that are not
    Symphron's, sorted by name."""
    events = hook_events(document)
    own, found = command(agent), {}
    for event, groups in events.items():
        names = sorted(
            {entry_name.program(command) for command in _commands(groups) if command != own}
        )
        if names:
            found[event] = ", ".join(names)
    return found


def block_state(text: str) -> str:
    if BEGIN in text or END in text:
        if text.count(BEGIN) == 1 and text.count(END) == 1 and text.index(BEGIN) < text.index(END):
            return "present"
        return "broken"
    return "absent"


def block_body(reply_form: str) -> str:
    """The text of the reply-form block: the person's reply form, then the convention generated
    from the conventions, separated by a blank line."""
    from .convention import convention_text

    return reply_form.rstrip("\r\n") + "\n\n" + convention_text().strip()


@dataclass(frozen=True)
class Block:
    """The reply-form block in one carrier's file: whether the file exists, the marker state
    (absent, present, broken or unreadable), the file's text, and the text between the markers
    when they pair."""

    path: Path
    exists: bool
    state: str
    text: str
    body: str | None


@dataclass(frozen=True)
class Agent:
    """What one agent's installed files hold now: its hooks file's presence, text and parsed JSON
    document, its entries and the other tools' entries by event, its skills' states, Claude Code's
    output style, the fault that keeps the hooks file from being read, and its reply-form block."""

    name: str
    path: Path
    present: bool
    text: str
    document: dict | None
    entries: dict[str, str]
    other: dict[str, str]
    output_style: object
    skills: dict[str, str]
    fault: str | None
    block: Block | None


class Inspect:
    """One read of the installed files: `agent(name)` gives one agent's state, read once, and
    `runs()` the installation runs recorded under the state folder."""

    def __init__(self, home: Path, state: Path | None = None):
        self.home, self.state = home, state
        self._agents: dict[str, Agent] = {}

    def agent(self, name: str) -> Agent:
        if name not in self._agents:
            self._agents[name] = self._read_agent(name)
        return self._agents[name]

    def runs(self) -> list[Path]:
        root = self.state / "install" if self.state is not None else None
        if root is None or not root.is_dir():
            return []
        try:
            children = list(root.iterdir())
        except OSError:
            return []
        return sorted(path for path in children if path.is_dir() and not path.is_symlink())

    def _read_agent(self, name: str) -> Agent:
        spec = ENTRIES[name]
        path = entry_path(self.home, name)
        try:
            os.stat(path)
            present, fault = True, None
        except FileNotFoundError:
            present, fault = False, None
        except OSError as error:
            present, fault = True, f"{path} cannot be read ({error})"
        text, document = "", None
        entries = {
            event: ("unreadable" if fault is not None else "absent") for event in spec["events"]
        }
        other: dict[str, str] = {}
        style: object = None
        if present and fault is None:
            try:
                if spec.get("kind") == "yaml":
                    text = read_text(path)
                    entries = hermes_hooks.states(
                        text, path, spec["events"], command(name), TIMEOUT
                    )
                    other = hermes_hooks.other_commands(text, path, command(name))
                else:
                    document = read_json(path)
                    entries = states(document, name)
                    other = other_json(document, name)
                    if name == "claude-code":
                        style = document.get("outputStyle")
            except InstallFault as error:
                fault = str(error)
                entries = {event: "unreadable" for event in spec["events"]}
        skills = skill_states(self.home, name) if present else {s: "absent" for s in SKILLS}
        block = self._read_block(name) if name in BLOCKS else None
        return Agent(
            name,
            path,
            present,
            text,
            document,
            entries,
            other,
            style,
            skills,
            fault,
            block,
        )

    def _read_block(self, agent: str) -> Block:
        path = block_path(self.home, agent)
        try:
            os.stat(path)
        except FileNotFoundError:
            return Block(path, False, "absent", "", None)
        except OSError:
            return Block(path, True, "unreadable", "", None)
        try:
            text = read_text(path)
        except InstallFault:
            return Block(path, True, "unreadable", "", None)
        state = block_state(text)
        body = None
        if state == "present":
            body = text[text.index(BEGIN) + len(BEGIN) : text.index(END)].strip()
        return Block(path, True, state, text, body)
