"""The install reports as screen results: a plan, an apply, an uninstall and a check."""

from symphron.screen import Field, Result


def plan_result(report: dict) -> Result:
    fields = []
    for agent in report.get("agents", []):
        entries = ", ".join(f"{event} {state}" for event, state in agent.get("entries", {}).items())
        detail = f"; {entries}" if entries else ""
        skills = agent.get("skills", {})
        listed = (
            "; skills " + ", ".join(f"{name} {state}" for name, state in skills.items())
            if agent.get("present") and skills
            else ""
        )
        fields.append(
            Field(
                agent["name"],
                f"{agent['file']} — {agent.get('status', 'plan')}{detail}"
                f"; reply form {agent.get('reply_form')}{listed}",
            )
        )
    return Result(
        command="symphron install",
        state="waiting",
        fields=tuple(fields),
        next="symphron install --apply",
        keys=tuple(report.items()),
    )


def apply_result(report: dict) -> Result:
    fields = []
    refused = False
    for agent in report.get("agents", []):
        status = agent.get("status", "apply")
        refused = refused or str(status).startswith("refused")
        fields.append(Field(agent["name"], f"{agent['file']} — {status}"))
    next_command = None
    if report.get("run"):
        fields.append(Field("run", f"{report['run']} recorded"))
        next_command = "symphron install --uninstall"
    return Result(
        command="symphron install",
        state="waiting" if refused else "ok",
        fields=tuple(fields),
        next=next_command,
        keys=tuple(report.items()),
    )


def uninstall_result(report: dict) -> Result:
    fields = []
    waiting = False
    for item in report.get("files", []):
        status = item["status"]
        waiting = waiting or status != "restored"
        hashes = (
            f" (before {item['before_sha256'] or 'absent'}; now {item['now_sha256']})"
            if "now_sha256" in item
            else ""
        )
        fields.append(Field(item["file"], f"{status}{hashes}"))
    fields.append(Field("runs", ", ".join(report.get("runs", [])) or "none"))
    return Result(
        command="symphron install",
        state="waiting" if waiting else "ok",
        fields=tuple(fields),
        keys=tuple(report.items()),
    )


def check_result(report: dict) -> Result:
    fields = []
    waiting = False
    for agent in report.get("agents", []):
        trust = agent.get("trust", {})
        entries = ", ".join(
            f"{event} {state}" + (f" ({trust[event]})" if event in trust else "")
            for event, state in agent.get("entries", {}).items()
        )
        fields.append(
            Field(
                agent["name"],
                f"{'present' if agent['present'] else 'absent'}"
                f"{'; ' + entries if entries else ''}; reply form {agent.get('reply_form')}",
            )
        )
        if agent.get("trust_fix"):
            waiting = True
            fields.append(Field("fix", agent["trust_fix"]))
        verdict = agent.get("reply_form_check")
        label = f"{agent['name']} reply form"
        if verdict and verdict["state"] != "not verified":
            detail = "".join(
                f"; {key} {verdict[key]}" for key in ("source", "block") if key in verdict
            )
            fields.append(Field(label, f"{verdict['state']} ({verdict.get('file')}{detail})"))
            if verdict.get("fix") and verdict["state"] == "absent":
                fields.append(Field("fix", verdict["fix"]))
            waiting = waiting or verdict["state"] in ("different", "absent")
        elif verdict:
            waiting = True
            fields.append(Field(label, f"not verified; {verdict['fix']}"))
        for name, verdict in agent.get("skills", {}).items():
            waiting = waiting or verdict["state"] != "matching"
            fields.append(
                Field(
                    "skill",
                    f"{agent['name']} {name} {verdict['state']} ({verdict['file']})",
                )
            )
        if agent.get("hook_host") == "gateway":
            fields.append(
                Field(
                    "Hermes gateway",
                    "the hooks run in the Hermes gateway process, "
                    "whose environment selects the records folder",
                )
            )
    fields.append(Field("records", report.get("records_home")))
    for record in report.get("records", []):
        label = f"record {record['name']}"
        if record.get("fault"):
            waiting = True
            fields.append(Field(label, record["fault"]))
            continue
        fields.append(
            Field(
                label,
                f"{record['total']} items; {record['expiry']}; body {record.get('current', '—')}",
            )
        )
    if report.get("chats_fault"):
        fields.append(Field("Hermes chats", f"cannot be read ({report['chats_fault']})"))
    for chat, typed, own in report.get("chats", []):
        noun = "message" if typed == 1 else "messages"
        how = (
            "served by no record; a record serves it that lists it in `chats` of config.toml"
            if own
            else "no record can serve it, because Hermes does not state whose chat it is"
        )
        fields.append(Field("Hermes chat", f"{chat}: {typed} {noun}{',' if own else ';'} {how}"))
    if report.get("record_fix"):
        waiting = True
        fields.append(Field("fix", report["record_fix"]))
    for agent in report.get("agents", []):
        for event, names in agent.get("other_entries", {}).items():
            fields.append(Field(f"{agent['name']} {event} also runs", names))
    found = report.get("symphron")
    if found:
        fields.append(Field("symphron", found))
    else:
        waiting = True
        fields.append(Field("fix", report.get("fix")))
    for run in report.get("runs", []):
        waiting = True
        fields.append(
            Field(
                f"unreleased run {run['name']}",
                "manifest present" if run.get("manifest") else "no manifest",
            )
        )
    return Result(
        command="symphron install",
        state="waiting" if waiting else "ok",
        fields=tuple(fields),
        keys=tuple(report.items()),
    )
