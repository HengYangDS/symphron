"""The install reports as screen results: a plan, an apply, an uninstall and a check, each a
declared shape that renders its fields and writes its JSON keys in order."""

from __future__ import annotations

from dataclasses import dataclass, field

from symphron.screen import Field, Result


@dataclass(frozen=True)
class PlanAgent:
    name: str
    file: str
    present: bool
    status: str
    entries: dict = field(default_factory=dict)
    reply_form: str = "not requested"
    skills: dict = field(default_factory=dict)
    block_file: str | None = None

    def to_dict(self) -> dict:
        data = {
            "name": self.name,
            "file": self.file,
            "present": self.present,
            "status": self.status,
            "entries": self.entries,
            "reply_form": self.reply_form,
            "skills": self.skills,
        }
        if self.block_file is not None:
            data["block_file"] = self.block_file
        return data


@dataclass(frozen=True)
class PlanReport:
    agents: tuple[PlanAgent, ...] = ()

    def to_dict(self) -> dict:
        return {"agents": [agent.to_dict() for agent in self.agents]}


@dataclass(frozen=True)
class ApplyAgent:
    name: str
    file: str
    status: str = "apply"

    def to_dict(self) -> dict:
        return {"name": self.name, "file": self.file, "status": self.status}


@dataclass(frozen=True)
class ApplyReport:
    run: str | None = None
    agents: tuple[ApplyAgent, ...] = ()

    def to_dict(self) -> dict:
        return {"run": self.run, "agents": [agent.to_dict() for agent in self.agents]}


@dataclass(frozen=True)
class FileReport:
    file: str
    status: str
    before_sha256: str | None = None
    now_sha256: str | None = None

    def to_dict(self) -> dict:
        data = {"file": self.file, "status": self.status}
        if self.now_sha256 is not None:
            data["before_sha256"] = self.before_sha256
            data["now_sha256"] = self.now_sha256
        return data


@dataclass(frozen=True)
class UninstallReport:
    runs: tuple[str, ...] = ()
    files: tuple[FileReport, ...] = ()

    def to_dict(self) -> dict:
        return {"runs": list(self.runs), "files": [item.to_dict() for item in self.files]}


@dataclass(frozen=True)
class ReplyFormVerdict:
    state: str
    file: str
    source: str | None = None
    block: str | None = None
    fix: str | None = None

    def to_dict(self) -> dict:
        data = {"state": self.state, "file": self.file}
        if self.source is not None:
            data["source"] = self.source
        if self.block is not None:
            data["block"] = self.block
        if self.fix is not None:
            data["fix"] = self.fix
        return data


@dataclass(frozen=True)
class SkillVerdict:
    state: str
    file: str

    def to_dict(self) -> dict:
        return {"state": self.state, "file": self.file}


@dataclass(frozen=True)
class CheckAgent:
    name: str
    present: bool
    entries: dict = field(default_factory=dict)
    reply_form: str = "absent"
    other_entries: dict | None = None
    output_style: object = None
    skills: dict | None = None
    trust: dict | None = None
    trust_fix: str | None = None
    hook_host: str | None = None
    block_file: str | None = None
    reply_form_check: ReplyFormVerdict | None = None

    def to_dict(self) -> dict:
        data = {
            "name": self.name,
            "present": self.present,
            "entries": self.entries,
            "reply_form": self.reply_form,
        }
        if self.other_entries is not None:
            data["other_entries"] = self.other_entries
        if self.output_style is not None:
            data["output_style"] = self.output_style
        if self.skills is not None:
            data["skills"] = {name: verdict.to_dict() for name, verdict in self.skills.items()}
        if self.trust is not None:
            data["trust"] = self.trust
        if self.trust_fix is not None:
            data["trust_fix"] = self.trust_fix
        if self.hook_host is not None:
            data["hook_host"] = self.hook_host
        if self.block_file is not None:
            data["block_file"] = self.block_file
        if self.reply_form_check is not None:
            data["reply_form_check"] = self.reply_form_check.to_dict()
        return data


@dataclass(frozen=True)
class RecordReport:
    raw: dict
    name: str
    fault: str | None = None
    total: int | None = None
    expiry: str | None = None
    current: str | None = None
    chats: tuple = ()
    scope: tuple = ()
    sessions: tuple = ()

    def to_dict(self) -> dict:
        return self.raw


@dataclass(frozen=True)
class ChatReport:
    chat: str
    typed: int
    own: bool

    def to_dict(self) -> list:
        return [self.chat, self.typed, self.own]


@dataclass(frozen=True)
class RunReport:
    name: str
    manifest: bool

    def to_dict(self) -> dict:
        return {"name": self.name, "manifest": self.manifest}


@dataclass(frozen=True)
class CheckReport:
    agents: tuple[CheckAgent, ...] = ()
    chats: tuple[ChatReport, ...] = ()
    chats_fault: str | None = None
    records: tuple[RecordReport, ...] = ()
    records_home: str = ""
    symphron: str | None = None
    fix: str = ""
    runs: tuple[RunReport, ...] = ()
    record_fix: str | None = None

    def to_dict(self) -> dict:
        data = {
            "agents": [agent.to_dict() for agent in self.agents],
            "chats": [chat.to_dict() for chat in self.chats],
        }
        if self.chats_fault is not None:
            data["chats_fault"] = self.chats_fault
        data["records"] = [record.to_dict() for record in self.records]
        data["records_home"] = self.records_home
        data["symphron"] = self.symphron
        data["fix"] = self.fix
        data["runs"] = [run.to_dict() for run in self.runs]
        if self.record_fix is not None:
            data["record_fix"] = self.record_fix
        return data


def plan_result(report: PlanReport) -> Result:
    fields = []
    for agent in report.agents:
        entries = ", ".join(f"{event} {state}" for event, state in agent.entries.items())
        detail = f"; {entries}" if entries else ""
        listed = (
            "; skills " + ", ".join(f"{name} {state}" for name, state in agent.skills.items())
            if agent.present and agent.skills
            else ""
        )
        fields.append(
            Field(
                agent.name,
                f"{agent.file} — {agent.status}{detail}; reply form {agent.reply_form}{listed}",
            )
        )
    return Result(
        command="symphron install",
        state="waiting",
        fields=tuple(fields),
        next="symphron install --apply",
        keys=tuple(report.to_dict().items()),
    )


def apply_result(report: ApplyReport) -> Result:
    fields = []
    refused = False
    for agent in report.agents:
        refused = refused or str(agent.status).startswith("refused")
        fields.append(Field(agent.name, f"{agent.file} — {agent.status}"))
    next_command = None
    if report.run:
        fields.append(Field("run", f"{report.run} recorded"))
        next_command = "symphron install --uninstall"
    return Result(
        command="symphron install",
        state="waiting" if refused else "ok",
        fields=tuple(fields),
        next=next_command,
        keys=tuple(report.to_dict().items()),
    )


def uninstall_result(report: UninstallReport) -> Result:
    fields = []
    waiting = False
    for item in report.files:
        waiting = waiting or item.status != "restored"
        hashes = (
            f" (before {item.before_sha256 or 'absent'}; now {item.now_sha256})"
            if item.now_sha256 is not None
            else ""
        )
        fields.append(Field(item.file, f"{item.status}{hashes}"))
    fields.append(Field("runs", ", ".join(report.runs) or "none"))
    return Result(
        command="symphron install",
        state="waiting" if waiting else "ok",
        fields=tuple(fields),
        keys=tuple(report.to_dict().items()),
    )


def check_result(report: CheckReport) -> Result:
    fields = []
    waiting = False
    for agent in report.agents:
        trust = agent.trust or {}
        entries = ", ".join(
            f"{event} {state}" + (f" ({trust[event]})" if event in trust else "")
            for event, state in agent.entries.items()
        )
        fields.append(
            Field(
                agent.name,
                f"{'present' if agent.present else 'absent'}"
                f"{'; ' + entries if entries else ''}; reply form {agent.reply_form}",
            )
        )
        if agent.present:
            waiting = waiting or any(state != "present" for state in agent.entries.values())
        if agent.trust_fix:
            waiting = True
            fields.append(Field("fix", agent.trust_fix))
        verdict = agent.reply_form_check
        label = f"{agent.name} reply form"
        if verdict and verdict.state != "not verified":
            detail = "".join(
                f"; {key} {value}"
                for key, value in (("source", verdict.source), ("block", verdict.block))
                if value is not None
            )
            fields.append(Field(label, f"{verdict.state} ({verdict.file}{detail})"))
            if verdict.fix and verdict.state == "absent":
                fields.append(Field("fix", verdict.fix))
            waiting = waiting or verdict.state in ("different", "absent")
        elif verdict:
            waiting = True
            fields.append(Field(label, f"not verified; {verdict.fix}"))
        for name, verdict in (agent.skills or {}).items():
            waiting = waiting or verdict.state != "matching"
            fields.append(
                Field(
                    "skill",
                    f"{agent.name} {name} {verdict.state} ({verdict.file})",
                )
            )
        if agent.hook_host == "gateway":
            fields.append(
                Field(
                    "Hermes gateway",
                    "the hooks run in the Hermes gateway process, "
                    "whose environment selects the records folder",
                )
            )
    fields.append(Field("records", report.records_home))
    for record in report.records:
        label = f"record {record.name}"
        if record.fault:
            waiting = True
            fields.append(Field(label, record.fault))
            continue
        parts = [f"{record.total} items", record.expiry or "", f"body {record.current or '—'}"]
        if record.scope:
            parts.append("scope " + ", ".join(record.scope))
        if record.sessions:
            parts.append("sessions " + ", ".join(record.sessions))
        fields.append(Field(label, "; ".join(part for part in parts if part)))
    if report.chats_fault:
        waiting = True
        fields.append(Field("Hermes chats", f"cannot be read ({report.chats_fault})"))
    for chat in report.chats:
        noun = "message" if chat.typed == 1 else "messages"
        how = (
            "served by no record; a record serves it that lists it in `chats` of config.toml"
            if chat.own
            else "no record can serve it, because Hermes does not state whose chat it is"
        )
        fields.append(
            Field(
                "Hermes chat",
                f"{chat.chat}: {chat.typed} {noun}{',' if chat.own else ';'} {how}",
            )
        )
    if report.record_fix:
        waiting = True
        fields.append(Field("fix", report.record_fix))
    for agent in report.agents:
        for event, names in (agent.other_entries or {}).items():
            fields.append(Field(f"{agent.name} {event} also runs", names))
    if report.symphron:
        fields.append(Field("symphron", report.symphron))
    else:
        waiting = True
        fields.append(Field("fix", report.fix))
    for run in report.runs:
        waiting = True
        fields.append(
            Field(
                f"unreleased run {run.name}",
                "manifest present" if run.manifest else "no manifest",
            )
        )
    return Result(
        command="symphron install",
        state="waiting" if waiting else "ok",
        fields=tuple(fields),
        keys=tuple(report.to_dict().items()),
    )
