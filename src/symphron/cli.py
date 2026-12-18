"""The `symphron` command. `symphron hook claude-code`, `symphron hook codex` and
`symphron hook hermes` read a hook payload on standard input and print the hook's output; they
always exit 0, so that they never block a turn. `symphron install` plans, applies, checks or
uninstalls what Symphron writes into each agent's configuration. `symphron record init` adopts a
body and declares where it is in force; `symphron record status` reports every record.
`symphron proposals --stats` and `symphron proposals --accepted` print the review measures and
the accepted cards the body does not yet quote; `symphron proposals review` stores verdicts;
`symphron --version` names the release that was installed."""

from __future__ import annotations

import json
import os
import shutil
import sys
from importlib import metadata
from pathlib import Path

from symphron import reading


def _home() -> Path:
    return Path(os.environ.get("SYMPHRON_HOME") or Path.home() / ".config" / "symphron")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--version"]:
        return _version()
    if argv[:1] == ["install"]:
        return _install(argv[1:])
    if argv[:1] == ["record"]:
        return _record(argv[1:])
    if argv[:1] == ["proposals"]:
        return _proposals(argv[1:])
    if argv[:2] not in (["hook", "claude-code"], ["hook", "codex"], ["hook", "hermes"]):
        print(
            "usage: symphron hook claude-code|codex|hermes  (reads the hook payload on standard "
            "input)\n       symphron install [--apply|--uninstall|--check] [--reply-form PATH] "
            "[--output-style PATH] [--json]\n"
            "       symphron record init --body PATH (--scope DIR | --session ID | "
            "--conversation ID)... --until YYYY-MM-DD\n"
            "       symphron record extend --name NAME --until YYYY-MM-DD\n"
            "       symphron record status\n"
            "       symphron proposals [--record NAME] [--limit N]\n"
            "       symphron proposals --stats [--record NAME]\n"
            "       symphron proposals --accepted [--record NAME]\n"
            "       symphron proposals review [--record NAME]\n"
            "       symphron --version",
            file=sys.stderr,
        )
        return 2
    which = argv[1]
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
    if output:
        _write(json.dumps(output, ensure_ascii=False) + "\n")
    return 0


def _version() -> int:
    """The version the installed package's metadata states, which the build took from
    `pyproject.toml`; a tree that is not installed has none to state."""
    try:
        print(f"symphron {metadata.version('symphron')}")
    except metadata.PackageNotFoundError:
        print(
            "symphron: version unknown: not installed as a package, so no package metadata "
            "names a version",
            file=sys.stderr,
        )
        return 1
    return 0


def _record(argv: list[str]) -> int:
    """`init` adopts a body and declares where the record is in force; `extend` gives a declared
    record a later end date; `status` reports every record, its body's hashes and its items."""
    from symphron.record import BodyFault, RecordFault, declare, extend, states

    usage = (
        "usage: symphron record init --body PATH (--scope DIR | --session ID | --conversation ID)"
        "... [--name NAME] [--budget CHARS] --until YYYY-MM-DD\n"
        "       symphron record extend --name NAME --until YYYY-MM-DD\n"
        "       symphron record status"
    )
    if not argv or argv[0] not in ("init", "extend", "status"):
        print(usage, file=sys.stderr)
        return 2
    if argv[0] == "status":
        if len(argv) > 1:
            print(usage, file=sys.stderr)
            return 2
        try:
            found = states(_home())
        except RecordFault as fault:
            print(f"symphron record: {fault}", file=sys.stderr)
            return 1
        _write(_status_lines(found))
        return 0
    repeated = {"--scope": "scope", "--session": "sessions", "--conversation": "conversations"}
    fields, index = {field: [] for field in repeated.values()}, 1
    while index < len(argv):
        item = argv[index]
        if item in ("--body", "--name", "--until", "--budget", *repeated):
            if index + 1 >= len(argv) or argv[index + 1].startswith("-"):
                print(usage, file=sys.stderr)
                return 2
            index += 1
            if item in repeated:
                fields[repeated[item]].append(argv[index])
            else:
                fields[item[2:]] = argv[index]
        else:
            print(usage, file=sys.stderr)
            return 2
        index += 1
    if argv[0] == "extend":
        if (
            "body" in fields
            or any(fields[field] for field in repeated.values())
            or "budget" in fields
        ):
            print(usage, file=sys.stderr)
            return 2
        try:
            record = extend(_home(), name=fields.get("name"), until=fields.get("until"))
        except (RecordFault, BodyFault) as fault:
            print(f"symphron record: {fault}", file=sys.stderr)
            return 1
        _write(_status_lines([record]))
        return 0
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
        )
    except (RecordFault, BodyFault) as fault:
        print(f"symphron record: {fault}", file=sys.stderr)
        return 1
    _write(_status_lines([record]))
    return 0


def _status_lines(found: list[dict]) -> str:
    if not found:
        return (
            "no record is declared; `symphron record init --body PATH --scope DIR "
            "--until YYYY-MM-DD` declares one\n"
        )
    lines = []
    for record in found:
        scope = ", ".join(str(root) for root in record["scope"]) or "no scope"
        named = [*record["sessions"], *(f"conversation {c}" for c in record["conversations"])]
        sessions = ", ".join(named) or "any session inside the scope"
        lines.append(f"{record['name']}: {record['body']}")
        lines.append(
            f"  scope: {scope}; sessions: {sessions}; until: {record['until']} ({record['expiry']})"
        )
        if record.get("fault"):
            lines.append(f"  {record['fault']}")
        else:
            lines.append(
                f"  body sha256: declared {record['declared']}, now {record['current']}"
                f"{'' if record['unchanged'] else ' (changed outside the product)'}"
            )
        counts = ", ".join(f"{count} {state}" for state, count in record["items"].items())
        lines.append(f"  items: {record['total']} ({counts or 'none'})")
        if not record.get("fault"):
            defects = record["defects"]
            lines.append(f"  body defects: {len(defects) if defects else 'none'}")
            lines.extend(f"    {defect}" for defect in defects)
        size = record.get("delivery_chars")
        delivered = record["delivery"] + (f", {size} characters" if isinstance(size, int) else "")
        carriers = record["carriers"] or "none"
        lines.append(f"  ledger update: {record['update']}; last delivery: {delivered}")
        lines.append(f"  carriers: {carriers}")
        if record["expiry"] == "expired":
            lines.append(
                f"  expired: to give it a later end date, run "
                f"`symphron record extend --name {record['name']} --until <YYYY-MM-DD>`"
            )
    return "\n".join(lines) + "\n"


def _proposals(argv: list[str]) -> int:
    """`symphron proposals [--record NAME] [--limit N]`: print the proposals the hook stored,
    one card per proposed reading, one line per abstention, and the count of unrelated answers;
    `symphron proposals review [--record NAME]` shows the unreviewed cards one at a time; reads
    only, except review, which stores the person's verdicts in `reviews.jsonl`."""
    import datetime as dt

    from symphron.record import ConfigFault, LedgerFault, records

    usage = (
        "usage: symphron proposals [--record NAME] [--limit N]\n"
        "       symphron proposals --stats [--record NAME]\n"
        "       symphron proposals --accepted [--record NAME]\n"
        "       symphron proposals review [--record NAME]"
    )
    reviewing = argv[:1] == ["review"]
    if reviewing:
        argv = argv[1:]
    mode = None
    if argv[:1] in (["--stats"], ["--accepted"]):
        mode, argv = argv[0][2:], argv[1:]
    if reviewing and mode is not None:
        print(usage, file=sys.stderr)
        return 2
    name, limit, index = None, None, 0
    while index < len(argv):
        item = argv[index]
        if item in ("--record", "--limit"):
            if index + 1 >= len(argv):
                print(usage, file=sys.stderr)
                return 2
            index += 1
            if item == "--record":
                name = argv[index]
            else:
                if reviewing or mode is not None:
                    print(usage, file=sys.stderr)
                    return 2
                try:
                    limit = int(argv[index])
                except ValueError:
                    print(usage, file=sys.stderr)
                    return 2
                if limit < 0:
                    print(usage, file=sys.stderr)
                    return 2
        else:
            print(usage, file=sys.stderr)
            return 2
        index += 1
    home = _home()
    try:
        declared = records(home, dt.date.today())
    except ConfigFault as fault:
        print(f"symphron proposals: {fault}", file=sys.stderr)
        return 1
    if name is not None:
        declared = [record for record in declared if record["name"] == name]
        if not declared:
            print(f"symphron proposals: no record named {name}", file=sys.stderr)
            return 1
    try:
        if reviewing:
            from symphron.delivery import review

            return review.review(home, declared)
        if mode == "stats":
            from symphron.delivery import review

            _write("\n".join(review.measures(declared)) + "\n")
            return 0
        if mode == "accepted":
            from symphron.delivery import review
            from symphron.record import BodyFault

            lines = []
            try:
                for record in declared:
                    waiting = review.accepted_waiting(record)
                    if not waiting:
                        continue
                    lines.append(f"{record['name']}:")
                    for card in waiting:
                        lines.append(f"  {card['level']}: {card['reading']}")
                        if card["text"]:
                            lines.append(f"    message: {card['text']!r}")
                        else:
                            lines.append("    message: not stored")
                        proposed = card.get("proposed") or {}
                        if proposed.get("kind") != card["level"] or (
                            proposed.get("reading") != card["reading"]
                        ):
                            lines.append(
                                f"    proposed: {proposed.get('kind')} — {proposed.get('reading')}"
                            )
            except BodyFault as fault:
                print(f"symphron proposals: {fault}", file=sys.stderr)
                return 1
            text = (
                "\n".join(lines) + "\n" if lines else "no accepted card is waiting for the body\n"
            )
            _write(text)
            return 0
        from symphron.delivery import review

        lines, unrelated, abstentions, stored = [], 0, 0, 0
        for record in declared:
            ledgers = record["ledgers"]
            path = ledgers / "proposals.jsonl"
            if not path.exists():
                continue
            texts = {
                identity: word.get("text", "")
                for identity, word in review.words_by_identity(ledgers / "words.jsonl").items()
            }
            record_lines, cards = [], 0
            for entry in review.latest_answers(path).values():
                stored += 1
                answer = entry.get("answer") or {}
                text = texts.get(review.message_identity(entry), "")
                kind = answer.get("kind")
                if kind == "ambiguous":
                    abstentions += 1
                    record_lines.append(
                        f"  abstain: {text!r} — {answer.get('abstain_reason') or 'no reason given'}"
                    )
                    continue
                if kind == "unrelated":
                    unrelated += 1
                    record_lines.append(f"  unrelated: {text!r}")
                    continue
                if limit is not None and cards >= limit:
                    continue
                cards += 1
                target = answer.get("target")
                where = (
                    f" -> {target['entry']} v{target.get('version')}"
                    if isinstance(target, dict) and target.get("entry")
                    else ""
                )
                confidence = answer.get("confidence")
                shown = f"{confidence:.2f}" if isinstance(confidence, (int, float)) else "—"
                card = [
                    f"[{record['name']}] {text!r}",
                    f"  {kind}{where} (confidence {shown})",
                ]
                if answer.get("reading"):
                    card.append(f"  reading: {answer['reading']}")
                if answer.get("evidence_span"):
                    card.append(f"  evidence: {answer['evidence_span']}")
                for part in answer.get("answers") or []:
                    if isinstance(part, dict):
                        card.append(
                            f"  answer: {part.get('question')} -> {part.get('answer')}"
                            f" ({part.get('verdict')})"
                        )
                record_lines.append("\n".join(card))
            if record_lines:
                lines.append(f"{record['name']}:")
                lines.extend(record_lines)
        if stored == 0:
            _write("no proposal has been stored yet\n")
            return 0
        lines.append(f"unrelated: {unrelated}")
        if abstentions:
            lines.append(f"abstentions: {abstentions}")
        _write("\n".join(lines) + "\n")
        return 0
    except LedgerFault as fault:
        print(f"symphron proposals: {fault}", file=sys.stderr)
        return 1


def _install(argv: list[str]) -> int:
    """Plan by default; `--apply`, `--uninstall` or `--check` choose the operation."""
    from symphron import install as installer

    operations, reply_form, output_style, as_json, index = [], None, None, False, 0
    usage = (
        "usage: symphron install [--apply|--uninstall|--check] [--reply-form PATH] "
        "[--output-style PATH] [--json]"
    )
    while index < len(argv):
        item = argv[index]
        if item in ("--apply", "--uninstall", "--check"):
            operations.append(item)
        elif item == "--json":
            as_json = True
        elif item in ("--reply-form", "--output-style"):
            if index + 1 >= len(argv) or argv[index + 1].startswith("-"):
                print(usage, file=sys.stderr)
                return 2
            index += 1
            if item == "--reply-form":
                reply_form = Path(argv[index])
            else:
                output_style = Path(argv[index])
        else:
            print(usage, file=sys.stderr)
            return 2
        index += 1
    if len(operations) > 1:
        print(usage, file=sys.stderr)
        return 2
    operation = {"--apply": "apply", "--uninstall": "uninstall", "--check": "check"}.get(
        operations[0] if operations else "", "plan"
    )
    if (output_style is not None and operation != "check") or (
        reply_form is not None and operation == "uninstall"
    ):
        print(usage, file=sys.stderr)
        return 2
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
        print(f"symphron install: {fault}", file=sys.stderr)
        return 1
    if as_json:
        _write(json.dumps(report, ensure_ascii=False) + "\n")
        return 0
    _write(_install_lines(operation, report))
    return 0


def _install_lines(operation: str, report: dict) -> str:
    lines = []
    if operation in ("plan", "apply"):
        for agent in report.get("agents", []):
            entries = ", ".join(
                f"{event} {state}" for event, state in agent.get("entries", {}).items()
            )
            detail = f"; {entries}" if entries else ""
            reply = f"; reply form {agent.get('reply_form')}" if operation == "plan" else ""
            lines.append(
                f"{agent['name']}: {agent['file']} — {agent.get('status', operation)}"
                f"{detail}{reply}"
            )
        if report.get("run"):
            lines.append(f"run {report['run']} recorded; `symphron install --uninstall` removes it")
    elif operation == "uninstall":
        for item in report.get("files", []):
            hashes = (
                f" (before {item['before_sha256'] or 'absent'}; now {item['now_sha256']})"
                if "now_sha256" in item
                else ""
            )
            lines.append(f"{item['file']}: {item['status']}{hashes}")
        lines.append(f"runs: {', '.join(report.get('runs', []))}")
    else:
        for agent in report.get("agents", []):
            trust = agent.get("trust", {})
            entries = ", ".join(
                f"{event} {state}" + (f" ({trust[event]})" if event in trust else "")
                for event, state in agent.get("entries", {}).items()
            )
            lines.append(
                f"{agent['name']}: {'present' if agent['present'] else 'absent'}"
                f"{'; ' + entries if entries else ''}; reply form {agent.get('reply_form')}"
            )
            if agent.get("trust_fix"):
                lines.append(f"fix: {agent['trust_fix']}")
            verdict = agent.get("reply_form_check")
            if verdict and verdict["state"] != "not verified":
                detail = "".join(
                    f"; {key} {verdict[key]}" for key in ("source", "block") if key in verdict
                )
                lines.append(
                    f"{agent['name']} reply form: {verdict['state']} "
                    f"({verdict.get('file')}{detail})"
                )
            elif verdict:
                lines.append(f"{agent['name']} reply form: not verified; {verdict['fix']}")
            if agent.get("hook_host") == "gateway":
                lines.append(
                    "Hermes gateway: the hooks run in the Hermes gateway process, "
                    "whose environment selects the records folder"
                )
        lines.append(f"records: {report.get('records_home')}")
        for record in report.get("records", []):
            if record.get("fault"):
                lines.append(f"  record {record['name']}: {record['fault']}")
                continue
            lines.append(
                f"  record {record['name']}: {record['total']} items; {record['expiry']}; "
                f"body {record.get('current', '—')}"
            )
        if report.get("record_fix"):
            lines.append(f"fix: {report['record_fix']}")
        for agent in report.get("agents", []):
            for event, names in agent.get("other_entries", {}).items():
                lines.append(f"{agent['name']} {event} also runs: {names}")
        found = report.get("command")
        lines.append(f"symphron: {found}" if found else f"fix: {report.get('fix')}")
        for run in report.get("runs", []):
            missing = "" if run.get("manifest") else " (no manifest)"
            lines.append(f"unreleased run {run['name']}{missing}")
    return "\n".join(lines) + "\n"


def _write(text: str) -> None:
    """Write UTF-8 whatever encoding standard output was opened with, since the agent reads UTF-8
    JSON."""
    stream = getattr(sys.stdout, "buffer", None)
    if stream is None:
        sys.stdout.write(text)
        return
    sys.stdout.flush()
    stream.write(text.encode("utf-8"))
    stream.flush()


if __name__ == "__main__":
    sys.exit(main())
