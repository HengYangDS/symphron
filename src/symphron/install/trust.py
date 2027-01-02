"""Whether Codex and Hermes will run Symphron's hook entries. Codex is asked through its own
app-server, because its trust is bound to a hash this command must not recompute; Hermes's consent
is read from its allowlist and its opt-in the way Hermes reads them. Nothing here grants consent."""

from __future__ import annotations

import json
import os
import queue
import signal
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from .. import reading
from . import hermes_hooks, inspect
from .faults import InstallFault

DEADLINE = 20  # seconds for the whole exchange with Codex's app-server
STATUSES = {"managed", "trusted", "modified", "untrusted"}
INITIALIZE = {
    "clientInfo": {"name": "symphron", "version": "install-check"},
    "capabilities": {"experimentalApi": True},
}
FIXES = {
    "codex": (
        {"untrusted", "modified"},
        "start `codex` in a terminal, in a folder that Codex already trusts, and trust Symphron's "
        "entries when it asks, or with `/hooks`",
    ),
    "hermes": (
        {"not approved"},
        "start `hermes chat` in a terminal and answer y when it asks to allow each Symphron hook",
    ),
}


class Unread(Exception):
    """A consent state that could not be read, with the reason."""


def fix(agent: str, states: dict[str, str]) -> str | None:
    """The step the person takes when an entry waits on them, or None. Only the status tokens
    before any `unread:` reason are read, so free text in a reason cannot look like a status."""
    waiting, step = FIXES[agent]
    parts = {part for state in states.values() for part in state.split("unread:", 1)[0].split("/")}
    return step if parts & waiting else None


def codex(home: Path, executable: str | None, events: list[str], command: str) -> dict[str, str]:
    """Codex's trust state for Symphron's entry under each event, as Codex itself lists it."""
    source = inspect.entry_path(home, "codex")
    try:
        reply = _hooks_list(executable, inspect.agent_home(home, "codex"))
        return _codex_states(reply, source, events, command)
    except Unread as reason:
        return {event: f"unread: {reason}" for event in events}


def _codex_states(reply: object, source: Path, events: list[str], command: str) -> dict:
    names = {event[0].lower() + event[1:]: event for event in events}
    found: dict[str, set[str]] = {event: set() for event in events}
    data = reply.get("data") if isinstance(reply, dict) else None
    if not isinstance(data, list):
        raise Unread("unexpected reply")
    for entry in data:
        hooks = entry.get("hooks") if isinstance(entry, dict) else None
        if not isinstance(hooks, list) or not all(map(_known_shape, hooks)):
            raise Unread("unexpected reply")
        for hook in hooks:
            event = names.get(hook["eventName"])
            if event is None or hook.get("command") != command:
                continue
            try:
                same = os.path.realpath(hook["sourcePath"]) == os.path.realpath(source)
            except ValueError, OSError:
                raise Unread("unexpected reply") from None
            if not same:
                continue
            status = hook["trustStatus"]
            if status not in STATUSES:
                status = f"unread: unknown trust status {status!r}"
            if not hook["enabled"] and not status.startswith("unread:"):
                status = f"disabled/{status}"
            found[event].add(status)
    return {
        event: "/".join(sorted(states, key=lambda state: (state.startswith("unread:"), state)))
        or "not listed"
        for event, states in found.items()
    }


def _known_shape(hook: object) -> bool:
    return (
        isinstance(hook, dict)
        and all(
            isinstance(hook.get(key), str) for key in ("eventName", "sourcePath", "trustStatus")
        )
        and isinstance(hook.get("enabled"), bool)
        and os.path.isabs(hook["sourcePath"])
    )


def _hooks_list(executable: str | None, codex_home: Path) -> object:
    """One `hooks/list` exchange with a fresh app-server, ended on every path."""
    if executable is None:
        raise Unread("codex is not on PATH")
    end = time.monotonic() + DEADLINE
    try:
        holder = tempfile.TemporaryDirectory()
    except OSError as error:
        raise Unread(f"no temporary folder for codex ({error.strerror or error})") from None
    with holder as cwd:
        try:
            process = subprocess.Popen(
                [executable, "app-server"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=cwd,
                env={**os.environ, "CODEX_HOME": str(codex_home)},
                text=True,
                encoding="utf-8",
                errors="replace",
                start_new_session=True,
            )
        except OSError as error:
            raise Unread(f"codex did not start ({error.strerror or error})") from None
        lines: queue.Queue[str | None] = queue.Queue()
        reader = threading.Thread(target=_pump, args=(process.stdout, lines), daemon=True)
        reader.start()
        try:
            _send(process, 1, "initialize", INITIALIZE)
            _reply(lines, 1, "initialize", end)
            _send(process, None, "initialized", None)
            _send(process, 2, "hooks/list", {"cwds": [cwd]})
            return _reply(lines, 2, "hooks/list", end)
        finally:
            _stop(process, reader)


def _pump(stream, lines: queue.Queue) -> None:
    try:
        for line in stream:
            lines.put(line)
    except OSError, ValueError:
        pass
    lines.put(None)


def _send(process: subprocess.Popen, ident: int | None, method: str, params: object) -> None:
    message: dict = {"method": method}
    if ident is not None:
        message = {"id": ident, **message}
    if params is not None:
        message["params"] = params
    try:
        process.stdin.write(json.dumps(message) + "\n")
        process.stdin.flush()
    except OSError:
        raise Unread("codex exited before replying") from None


def _reply(lines: queue.Queue, ident: int, method: str, end: float) -> object:
    """The result of request `ident`, skipping notifications and other messages."""
    while True:
        if time.monotonic() >= end:
            raise Unread(f"no reply within {DEADLINE} s")
        try:
            line = lines.get(timeout=max(0.0, end - time.monotonic()))
        except queue.Empty:
            raise Unread(f"no reply within {DEADLINE} s") from None
        if line is None:
            raise Unread("codex exited before replying")
        if not line.strip():
            continue
        try:
            message = reading.loads(line)
        except ValueError:
            raise Unread("unexpected reply") from None
        if not isinstance(message, dict):
            raise Unread("unexpected reply")
        if type(message.get("id")) is not int or message["id"] != ident or "method" in message:
            continue
        error = message.get("error")
        if error is not None:
            detail = error.get("message") if isinstance(error, dict) else error
            raise Unread(f"codex refused {method} ({detail})")
        return message.get("result")


def _stop(process: subprocess.Popen, reader: threading.Thread) -> None:
    """End the app-server and its whole group: SIGTERM, up to 2 s for the pipe to close, then
    SIGKILL. The leader is reaped only after the last signal, so the group id cannot be reused."""
    try:
        process.stdin.close()
    except OSError:
        pass
    _signal(process.pid, signal.SIGTERM)
    reader.join(2)
    _signal(process.pid, signal.SIGKILL)
    process.wait()
    reader.join(2)
    if not reader.is_alive():
        process.stdout.close()


def _signal(group: int, number: int) -> None:
    try:
        os.killpg(group, number)
    except ProcessLookupError, PermissionError:
        pass


def hermes(home: Path, text: str, path: Path, events: list[str], command: str) -> dict:
    """Hermes's consent for Symphron's entry under each event, read as Hermes reads it."""
    allowlist = inspect.agent_home(home, "hermes") / "shell-hooks-allowlist.json"
    approved, readable = _approvals(allowlist)
    unread = ""
    try:
        accepted = hermes_hooks.auto_accept(text, path)
    except InstallFault as fault:
        accepted, unread = False, f"unread: {fault}"
    report = {}
    for event in events:
        if (event, command) in approved:
            report[event] = "approved"
        elif accepted:
            report[event] = "auto-accept"
        elif unread:
            report[event] = unread
        elif not readable:
            report[event] = f"unread: {allowlist.name} cannot be read"
        else:
            report[event] = "not approved"
    return report


def _approvals(path: Path) -> tuple[set[tuple[str, str]], bool]:
    """The approved `(event, command)` pairs and whether the allowlist can be trusted."""
    try:
        raw = reading.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return set(), not path.is_symlink()
    except ValueError, OSError, UnicodeDecodeError:
        return set(), False
    if not isinstance(raw, dict) or not isinstance(raw.get("approvals"), list):
        return set(), False
    pairs = {
        (entry["event"], entry["command"])
        for entry in raw["approvals"]
        if isinstance(entry, dict)
        and isinstance(entry.get("event"), str)
        and isinstance(entry.get("command"), str)
    }
    return pairs, True
