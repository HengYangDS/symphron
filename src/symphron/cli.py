"""The `symphron` command. `symphron hook claude-code`, `symphron hook codex` and
`symphron hook hermes` read a hook payload on standard input and write the hook's output; they
always exit 0, so that they never block a turn. `symphron install` plans, applies, checks or
uninstalls what Symphron writes into each agent's configuration. `symphron record init` adopts a
body and declares where it is in force; `symphron record status` reports every record.
`symphron destination set` records where one of the person's own typed messages stands in the
body, or that it is not a request; `symphron destination list` lists the messages that still
have no destination; `symphron --version` names the release that was installed."""

from __future__ import annotations

import os
import shutil
import sys
from importlib import metadata
from pathlib import Path

from symphron import reading, screen
from symphron.record import (
    DESTINATION_USAGE,
    ENTRY_USAGE,
    ITEM_USAGE,
    destination_command,
    entry_command,
    item_command,
)
from symphron.screen import Field, Problem, Result, parse_flags

HOOKS = (["hook", "claude-code"], ["hook", "codex"], ["hook", "hermes"])

RECORD_COMMANDS = (
    "symphron record init --body PATH (--scope DIR | --session ID | --conversation ID)... "
    "[--name NAME] [--budget CHARS] [--new] --until YYYY-MM-DD [--json]",
    "symphron record extend --name NAME --until YYYY-MM-DD [--json]",
    "symphron record import --record NAME [--json]",
    "symphron record render --record NAME [--json]",
    "symphron record status [--json]",
)
RECORD_USAGE = "usage: " + "\n       ".join(RECORD_COMMANDS)

INSTALL_USAGE = (
    "symphron install [--apply|--uninstall|--check] [--reply-form PATH] [--output-style PATH] "
    "[--json]"
)


USAGE = (
    "usage: symphron hook claude-code|codex|hermes  (reads the hook payload on standard input)\n"
    f"       {INSTALL_USAGE}\n"
    "       symphron convention [--json]  (prints the convention for agents)\n"
    + "".join(f"       {line}\n" for line in RECORD_COMMANDS)
    + DESTINATION_USAGE
    + ITEM_USAGE
    + ENTRY_USAGE
    + "       symphron --version [--json]"
)


def _home() -> Path:
    return Path(os.environ.get("SYMPHRON_HOME") or Path.home() / ".config" / "symphron")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:2] in HOOKS:
        return _hook(argv[1])
    as_json = "--json" in argv
    leading = argv[:1] == ["--json"]
    words = list(argv[1:]) if leading else list(argv)
    plain = [argument for argument in words if argument != "--json"]
    if plain in (["--version"], ["convention"], []) and argv.count("--json") > 1:
        return screen.refuse_usage("symphron", argv, USAGE, as_json=True, out=sys.stdout)
    if plain == ["--version"]:
        return _version(as_json)
    if plain == ["convention"]:
        return _convention(as_json)
    if not leading and len(words) >= 2 and words[1] == "--json":
        words = [words[0]] + words[2:]
        leading = True
    tail = words[1:]
    if leading:
        if words[:1] in (["record"], ["destination"], ["item"], ["entry"]):
            tail = tail[:1] + ["--json"] + tail[1:]
        else:
            tail = ["--json", *tail]
    if words[:1] == ["install"]:
        return _install(tail)
    if words[:1] == ["record"]:
        return _record(tail)
    if words[:1] == ["destination"]:
        return destination_command(tail, _home(), out=sys.stdout)
    if words[:1] == ["item"]:
        return item_command(tail, _home(), out=sys.stdout)
    if words[:1] == ["entry"]:
        return entry_command(tail, _home(), out=sys.stdout)
    known = (
        "--version",
        "convention",
        "hook",
        "install",
        "record",
        "destination",
        "entry",
        "item",
    )
    if not words:
        title = "no command is named"
        evidence = "(no arguments)"
    elif words[0] in known:
        title = "invalid arguments"
        evidence = " ".join(words)
    else:
        title = f"unknown command {words[0]!r}"
        evidence = " ".join(words)
    problem = Problem(title=title, evidence=evidence, impact="nothing changed", fix=USAGE)
    return screen.refuse("symphron", problem, exit_code=2, as_json=as_json, out=sys.stdout)


def _events_of_file():
    """The event table read from its file when the delivery package cannot be imported."""
    import importlib.util

    path = Path(__file__).resolve().parent / "delivery" / "events.py"
    spec = importlib.util.spec_from_file_location("_symphron_delivery_events", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module.EVENTS


def _hook(which: str) -> int:
    try:
        payload = reading.load(sys.stdin)
    except ValueError, RecursionError, OSError, AttributeError:
        return 0
    try:
        from symphron.delivery import EVENTS, handle, handle_codex, handle_hermes

        if which == "hermes":
            output = handle_hermes(payload, _home())
        elif which == "codex":
            output = handle_codex(payload, _home())
        else:
            output = handle(payload, _home())
    except Exception as error:
        # never block the turn; where the client shows the output, show the failure to the agent
        event = payload.get("hook_event_name") if isinstance(payload, dict) else None
        try:
            from symphron.delivery import EVENTS
        except Exception:
            try:
                EVENTS = _events_of_file()
            except Exception:
                return 0
        agent = which if which in EVENTS else "claude-code"
        each = EVENTS[agent]
        if not (event in each.prompts or (each.start is not None and event == each.start)):
            return 0
        failure = (
            f"symphron hook failed ({type(error).__name__}: {error}); "
            "the record was not put in front of you."
        )
        if which == "hermes":
            output = {"context": failure}
        else:
            output = {
                "hookSpecificOutput": {
                    "hookEventName": event,
                    "additionalContext": failure,
                }
            }
    screen.emit_hook(output, out=sys.stdout)
    return 0


def _convention(as_json: bool) -> int:
    from symphron.install import convention_text

    text = convention_text()
    if as_json:
        result = Result(command="symphron convention", keys=(("text", text),))
        return screen.emit(result, as_json=True, out=sys.stdout)
    screen.emit_text(text, out=sys.stdout)
    return 0


def _version(as_json: bool) -> int:
    """The version the installed package's metadata states, which the build took from
    `pyproject.toml`; a tree that is not installed has none to state."""
    try:
        version = metadata.version("symphron")
    except metadata.PackageNotFoundError:
        problem = Problem(
            title=(
                "version unknown: not installed as a package, so no package metadata names a "
                "version"
            ),
            impact="no version was printed",
            fix="run symphron from an installed package",
        )
        return screen.refuse(
            "symphron --version", problem, exit_code=1, as_json=as_json, out=sys.stdout
        )
    if as_json:
        result = Result(command="symphron --version", keys=(("version", version),))
        return screen.emit(result, as_json=True, out=sys.stdout)
    screen.emit_text(f"symphron {version}\n", out=sys.stdout)
    return 0


def _record(argv: list[str]) -> int:
    """`init` adopts a body and declares where the record is in force; `extend` gives a declared
    record a later end date; `status` reports every record, its body's hashes and its items."""
    from symphron.record import BodyFault, RecordFault, declare, extend, states

    as_json = screen.asks_json(
        argv,
        {
            "--body",
            "--name",
            "--until",
            "--budget",
            "--scope",
            "--session",
            "--conversation",
            "--record",
        },
    )
    usage = RECORD_USAGE
    if not argv or argv[0] not in ("init", "extend", "status", "import", "render"):
        return screen.refuse_usage("symphron record", argv, usage, as_json=as_json, out=sys.stdout)
    sub = argv[0]
    name = f"symphron record {sub}"
    if sub in ("import", "render"):
        from symphron.record import (
            ItemFault,
            LedgerBusy,
            LedgerFault,
            RewrittenWords,
            adopt,
            in_force,
            render_body,
        )

        rest = [argument for argument in argv[1:] if argument != "--json"]
        if (
            len(rest) != 2
            or rest[0] != "--record"
            or rest[1].startswith("-")
            or len(argv[1:]) - len(rest) > 1
        ):
            return screen.refuse_usage(name, argv, usage, as_json=as_json, out=sys.stdout)
        try:
            record = in_force(_home(), rest[1])
            if sub == "import":
                count = adopt(record["ledgers"], record["body"], reading.now_stamp())
                result = Result(
                    command=name,
                    reasons=(f"imported {count} items into {record['name']}",),
                    keys=(("record", record["name"]), ("imported", count)),
                )
            else:
                count, kept = render_body(record["ledgers"], record["body"])
                result = Result(
                    command=name,
                    reasons=(
                        f"wrote {count} items to {record['body']}",
                        *((f"kept the body it replaced at {kept}",) if kept else ()),
                    ),
                    keys=(
                        ("record", record["name"]),
                        ("wrote", count),
                        ("body", str(record["body"])),
                        ("kept", str(kept) if kept else None),
                    ),
                )
        except (
            RecordFault,
            BodyFault,
            ItemFault,
            LedgerFault,
            RewrittenWords,
            LedgerBusy,
            OSError,
        ) as fault:
            return screen.refuse_fault(
                name,
                fault,
                "the record was not changed",
                as_json=as_json,
                out=sys.stdout,
            )
        return screen.emit(result, as_json=as_json, out=sys.stdout)
    if sub == "status":
        rest = [argument for argument in argv[1:] if argument != "--json"]
        if rest or len(argv[1:]) - len(rest) > 1:
            return screen.refuse_usage(name, argv, usage, as_json=as_json, out=sys.stdout)
        try:
            found = states(_home())
        except RecordFault as fault:
            return screen.refuse_fault(
                name, fault, "nothing changed", as_json=as_json, out=sys.stdout
            )
        return screen.emit(_status_result(found, name), as_json=as_json, out=sys.stdout)
    parsed = parse_flags(
        argv[1:],
        flags=("--body", "--name", "--until", "--budget"),
        repeated=("--scope", "--session", "--conversation"),
        switches=("--new", "--json"),
    )
    if parsed is None:
        return screen.refuse_usage(name, argv, usage, as_json=as_json, out=sys.stdout)
    fields, lists, chosen = parsed
    if sub == "extend":
        if set(fields) - {"--name", "--until"} or any(lists.values()) or chosen - {"--json"}:
            return screen.refuse_usage(name, argv, usage, as_json=as_json, out=sys.stdout)
        try:
            record = extend(_home(), name=fields.get("--name"), until=fields.get("--until"))
        except (RecordFault, BodyFault) as fault:
            return screen.refuse_fault(
                name,
                fault,
                "the record was not changed",
                as_json=as_json,
                out=sys.stdout,
            )
        return screen.emit(
            _status_result([record], name, single=True), as_json=as_json, out=sys.stdout
        )
    try:
        record = declare(
            _home(),
            body=fields.get("--body"),
            scope=lists["--scope"],
            name=fields.get("--name"),
            until=fields.get("--until"),
            sessions=lists["--session"],
            conversations=lists["--conversation"],
            budget=fields.get("--budget"),
            new="--new" in chosen,
        )
    except (RecordFault, BodyFault) as fault:
        return screen.refuse_fault(
            name, fault, "the record was not changed", as_json=as_json, out=sys.stdout
        )
    return screen.emit(_status_result([record], name, single=True), as_json=as_json, out=sys.stdout)


def _destinations_field(found: dict) -> Field:
    if "fault" in found:
        return Field("destinations", f"cannot be read ({found['fault']})")
    return Field(
        "destinations",
        f"{found['destined']} with one, {found['undestined']} without, {found['rule']} by rule",
    )


def _unresolved_field(found: dict) -> Field:
    if "fault" in found:
        return Field("unresolved restatements", f"cannot be read ({found['fault']})")
    items = found["items"]
    if not items:
        return Field("unresolved restatements", "none")
    details = tuple(
        f"{item['message_id']} fits {', '.join(item['entries'])}: {item['text']}" for item in items
    )
    return Field("unresolved restatements", str(len(items)), details)


def _record_fields(record: dict) -> list[Field]:
    scope = ", ".join(str(root) for root in record["scope"]) or "no scope"
    named = [
        *record["sessions"],
        *(f"conversation {c}" for c in record["conversations"]),
    ]
    sessions = ", ".join(named) or "any session inside the scope that no other record names"
    if record["chats"]:
        sessions += f"; chats: {', '.join(record['chats'])}"
    fields = [
        Field("record", f"{record['name']}: {record['body']}"),
        Field(
            "scope",
            f"{scope}; sessions: {sessions}; until: {record['until']} ({record['expiry']})",
        ),
    ]
    if record.get("fault"):
        fields.append(Field("fault", record["fault"]))
    else:
        changed = "" if record["unchanged"] else " (changed outside the product)"
        fields.append(
            Field(
                "body sha256",
                f"declared {record['declared']}, now {record['current']}{changed}",
            )
        )
        if record.get("changed"):
            fields.append(Field("body changed outside the product", record["changed"]))
    if record.get("items") is not None:
        counts = ", ".join(f"{count} {state}" for state, count in record["items"].items())
        fields.append(Field("items", f"{record['total']} ({counts or 'none'})"))
    fields.append(_destinations_field(record["destinations"]))
    fields.append(_unresolved_field(record["unresolved"]))
    if not record.get("fault") and record.get("items") is not None:
        defects = record["defects"]
        fields.append(
            Field("body defects", str(len(defects)) if defects else "none", tuple(defects))
        )
    size = record.get("delivery_chars")
    delivered = record["delivery"] + (f", {size} characters" if isinstance(size, int) else "")
    fields.append(Field("ledger update", f"{record['update']}; last delivery: {delivered}"))
    fields.append(Field("carriers", record["carriers"] or "none"))
    if record["expiry"] == "expired":
        fields.append(
            Field(
                "expired",
                f"to give it a later end date, run "
                f"`symphron record extend --name {record['name']} --until <YYYY-MM-DD>`",
            )
        )
    return fields


def _status_result(found: list[dict], command: str, *, single: bool = False) -> Result:
    if not found:
        return Result(
            command=command,
            reasons=("no record is declared",),
            next="symphron record init --body PATH --scope DIR --until YYYY-MM-DD",
            keys=(("records", []),),
        )
    fields = tuple(field for record in found for field in _record_fields(record))
    key = "record" if single else "records"
    value = found[0] if single else found
    return Result(command=command, fields=fields, keys=((key, value),))


def _install(argv: list[str]) -> int:
    """Plan by default; `--apply`, `--uninstall` or `--check` choose the operation."""
    from symphron import install as installer

    as_json = screen.asks_json(argv, {"--reply-form", "--output-style"})
    usage = "usage: " + INSTALL_USAGE
    given = ["install", *argv]
    parsed = parse_flags(
        argv,
        flags=("--reply-form", "--output-style"),
        switches=("--apply", "--uninstall", "--check", "--json"),
    )
    if parsed is None:
        return screen.refuse_usage(
            "symphron install", given, usage, as_json=as_json, out=sys.stdout
        )
    fields, _, chosen = parsed
    operations = [flag for flag in ("--apply", "--uninstall", "--check") if flag in chosen]
    if len(operations) > 1:
        return screen.refuse_usage(
            "symphron install", given, usage, as_json=as_json, out=sys.stdout
        )
    reply_form = Path(fields["--reply-form"]) if "--reply-form" in fields else None
    output_style = Path(fields["--output-style"]) if "--output-style" in fields else None
    operation = {
        "--apply": "apply",
        "--uninstall": "uninstall",
        "--check": "check",
    }.get(operations[0] if operations else "", "plan")
    if (output_style is not None and operation != "check") or (
        reply_form is not None and operation == "uninstall"
    ):
        return screen.refuse_usage(
            "symphron install", given, usage, as_json=as_json, out=sys.stdout
        )
    try:
        if operation == "apply":
            report = installer.apply(Path.home(), _home(), reply_form=reply_form)
        elif operation == "uninstall":
            report = installer.uninstall(_home(), Path.home())
        elif operation == "check":
            report = installer.check(
                Path.home(),
                _home(),
                codex=shutil.which("codex"),
                reply_form=reply_form,
                output_style=output_style,
            )
        else:
            report = installer.plan(Path.home(), reply_form=reply_form)
    except installer.InstallFault as fault:
        impact = "the installation was not changed" if operation == "apply" else "nothing changed"
        return screen.refuse_fault(
            "symphron install", fault, impact, as_json=as_json, out=sys.stdout
        )
    builders = {
        "plan": installer.plan_result,
        "apply": installer.apply_result,
        "uninstall": installer.uninstall_result,
        "check": installer.check_result,
    }
    return screen.emit(builders[operation](report), as_json=as_json, out=sys.stdout)


if __name__ == "__main__":
    sys.exit(main())
