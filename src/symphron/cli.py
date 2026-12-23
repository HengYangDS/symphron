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
from symphron.record import destinations, item_cli
from symphron.screen import Field, Problem, Result

HOOKS = (["hook", "claude-code"], ["hook", "codex"], ["hook", "hermes"])

USAGE = (
    "usage: symphron hook claude-code|codex|hermes  (reads the hook payload on standard input)\n"
    "       symphron install [--apply|--uninstall|--check] [--reply-form PATH] "
    "[--output-style PATH] [--json]\n"
    "       symphron convention [--json]  (prints the convention for agents)\n"
    "       symphron record init --body PATH (--scope DIR | --session ID | --conversation ID)... "
    "[--new] --until YYYY-MM-DD [--json]\n"
    "       symphron record extend --name NAME --until YYYY-MM-DD [--json]\n"
    "       symphron record import --record NAME [--json]\n"
    "       symphron record render --record NAME [--json]\n"
    "       symphron record status [--json]\n"
    + destinations.DESTINATION_USAGE
    + item_cli.ITEM_USAGE
    + "       symphron --version [--json]"
)


def _home() -> Path:
    return Path(os.environ.get("SYMPHRON_HOME") or Path.home() / ".config" / "symphron")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    screen.configure_logging(sys.stderr)
    if argv[:2] in HOOKS:
        return _hook(argv[1])
    as_json = "--json" in argv
    argv = [argument for argument in argv if argument != "--json"]
    if argv == ["--version"]:
        return _version(as_json)
    if argv == ["convention"]:
        return _convention(as_json)
    if argv[:1] == ["install"]:
        return _install(argv[1:], as_json)
    if argv[:1] == ["record"]:
        return _record(argv[1:], as_json)
    if argv[:1] == ["destination"]:
        return destinations.command(argv[1:], _home(), as_json, out=sys.stdout)
    if argv[:1] == ["item"]:
        return item_cli.command(argv[1:], _home(), as_json, out=sys.stdout)
    known = ("--version", "convention", "hook", "install", "record", "destination", "item")
    if not argv:
        title = "no command is named"
        evidence = "(no arguments)"
    elif argv[0] in known:
        title = "invalid arguments"
        evidence = " ".join(argv)
    else:
        title = f"unknown command {argv[0]!r}"
        evidence = " ".join(argv)
    problem = Problem(title=title, evidence=evidence, impact="nothing changed", fix=USAGE)
    return screen.refuse("symphron", problem, exit_code=2, as_json=as_json, out=sys.stdout)


def _hook(which: str) -> int:
    try:
        payload = reading.load(sys.stdin)
    except ValueError, RecursionError:
        return 0
    try:
        from symphron.delivery import hook

        if which == "hermes":
            output = hook.handle_hermes(payload, _home())
        elif which == "codex":
            output = hook.handle_codex(payload, _home())
        else:
            output = hook.handle(payload, _home())
    except Exception as error:
        # never block the turn; where the client shows the output, show the failure to the agent
        event = payload.get("hook_event_name") if isinstance(payload, dict) else None
        if which == "hermes":
            if event != "pre_llm_call":
                return 0
            output = {
                "context": (
                    f"symphron hook failed ({type(error).__name__}: {error}); "
                    "the record was not put in front of you."
                )
            }
        elif event in ("UserPromptSubmit", "SessionStart"):
            output = {
                "hookSpecificOutput": {
                    "hookEventName": event,
                    "additionalContext": (
                        f"symphron hook failed ({type(error).__name__}: {error}); "
                        "the record was not put in front of you."
                    ),
                }
            }
        else:
            return 0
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


def _record(argv: list[str], as_json: bool) -> int:
    """`init` adopts a body and declares where the record is in force; `extend` gives a declared
    record a later end date; `status` reports every record, its body's hashes and its items."""
    from symphron.record import BodyFault, RecordFault, declare, extend, states

    usage = (
        "usage: symphron record init --body PATH (--scope DIR | --session ID | --conversation ID)"
        "... [--name NAME] [--budget CHARS] [--new] --until YYYY-MM-DD [--json]\n"
        "       symphron record extend --name NAME --until YYYY-MM-DD [--json]\n"
        "       symphron record import --record NAME [--json]\n"
        "       symphron record render --record NAME [--json]\n"
        "       symphron record status [--json]"
    )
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

        if len(argv) != 3 or argv[1] != "--record" or argv[2].startswith("-"):
            return screen.refuse_usage(name, argv, usage, as_json=as_json, out=sys.stdout)
        try:
            record = in_force(_home(), argv[2])
            if sub == "import":
                count = adopt(record["ledgers"], record["body"], _now())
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
                name, fault, "the record was not changed", as_json=as_json, out=sys.stdout
            )
        return screen.emit(result, as_json=as_json, out=sys.stdout)
    if sub == "status":
        if len(argv) > 1:
            return screen.refuse_usage(name, argv, usage, as_json=as_json, out=sys.stdout)
        try:
            found = states(_home())
        except RecordFault as fault:
            return screen.refuse_fault(
                name, fault, "nothing changed", as_json=as_json, out=sys.stdout
            )
        return screen.emit(_status_result(found, name), as_json=as_json, out=sys.stdout)
    repeated = {
        "--scope": "scope",
        "--session": "sessions",
        "--conversation": "conversations",
    }
    fields, index = {field: [] for field in repeated.values()}, 1
    while index < len(argv):
        item = argv[index]
        if item == "--new":
            if "new" in fields:
                return screen.refuse_usage(name, argv, usage, as_json=as_json, out=sys.stdout)
            fields["new"] = True
        elif item in ("--body", "--name", "--until", "--budget", *repeated):
            if index + 1 >= len(argv) or argv[index + 1].startswith("-"):
                return screen.refuse_usage(name, argv, usage, as_json=as_json, out=sys.stdout)
            index += 1
            if item in repeated:
                fields[repeated[item]].append(argv[index])
            else:
                fields[item[2:]] = argv[index]
        else:
            return screen.refuse_usage(name, argv, usage, as_json=as_json, out=sys.stdout)
        index += 1
    if sub == "extend":
        if (
            "body" in fields
            or any(fields[field] for field in repeated.values())
            or "budget" in fields
            or "new" in fields
        ):
            return screen.refuse_usage(name, argv, usage, as_json=as_json, out=sys.stdout)
        try:
            record = extend(_home(), name=fields.get("name"), until=fields.get("until"))
        except (RecordFault, BodyFault) as fault:
            return screen.refuse_fault(
                name, fault, "the record was not changed", as_json=as_json, out=sys.stdout
            )
        return screen.emit(
            _status_result([record], name, single=True), as_json=as_json, out=sys.stdout
        )
    try:
        record = declare(
            _home(),
            body=fields.get("body"),
            scope=fields["scope"],
            name=fields.get("name"),
            until=fields.get("until"),
            sessions=fields["sessions"],
            conversations=fields["conversations"],
            budget=fields.get("budget"),
            new=fields.get("new", False),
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


def _install(argv: list[str], as_json: bool) -> int:
    """Plan by default; `--apply`, `--uninstall` or `--check` choose the operation."""
    from symphron import install as installer

    operations, reply_form, output_style, index = [], None, None, 0
    usage = (
        "usage: symphron install [--apply|--uninstall|--check] [--reply-form PATH] "
        "[--output-style PATH] [--json]"
    )
    given = ["install", *argv]
    while index < len(argv):
        item = argv[index]
        if item in ("--apply", "--uninstall", "--check"):
            operations.append(item)
        elif item in ("--reply-form", "--output-style"):
            if index + 1 >= len(argv) or argv[index + 1].startswith("-"):
                return screen.refuse_usage(
                    "symphron install", given, usage, as_json=as_json, out=sys.stdout
                )
            index += 1
            if item == "--reply-form":
                reply_form = Path(argv[index])
            else:
                output_style = Path(argv[index])
        else:
            return screen.refuse_usage(
                "symphron install", given, usage, as_json=as_json, out=sys.stdout
            )
        index += 1
    if len(operations) > 1:
        return screen.refuse_usage(
            "symphron install", given, usage, as_json=as_json, out=sys.stdout
        )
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
            report = installer.uninstall(_home())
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


def _now() -> str:
    import datetime as dt

    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


if __name__ == "__main__":
    sys.exit(main())
