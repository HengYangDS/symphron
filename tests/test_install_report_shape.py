"""The install reports as declared shapes: each value renders its fields and writes only the keys
it declares, in order."""

import unittest

from symphron.install import report as report_shape
from symphron.screen import Field


def keys_of(value: dict) -> list:
    return list(value)


class Plan(unittest.TestCase):
    def test_the_plan_renders_its_agents_and_writes_block_file_only_when_set(self):
        report = report_shape.PlanReport(
            agents=(
                report_shape.PlanAgent(
                    name="claude-code",
                    file="/invented/.claude/settings.json",
                    present=True,
                    status="present",
                    entries={"Stop": "present"},
                    reply_form="present",
                    skills={"skill-a": "matching"},
                    block_file="/invented/style.md",
                ),
                report_shape.PlanAgent(
                    name="codex",
                    file="/invented/codex/hooks.json",
                    present=False,
                    status="absent",
                    entries={},
                    reply_form="not requested",
                    skills={"skill-a": "absent"},
                ),
            )
        )
        result = report_shape.plan_result(report)
        self.assertEqual(result.state, "waiting")
        self.assertEqual(result.next, "symphron install --apply")
        self.assertEqual(
            result.fields,
            (
                Field(
                    "claude-code",
                    "/invented/.claude/settings.json — present; Stop present"
                    "; reply form present; skills skill-a matching",
                ),
                Field(
                    "codex",
                    "/invented/codex/hooks.json — absent; reply form not requested",
                ),
            ),
        )
        written = report.to_dict()
        self.assertEqual(keys_of(written), ["agents"])
        self.assertEqual(
            keys_of(written["agents"][0]),
            ["name", "file", "present", "status", "entries", "reply_form", "skills", "block_file"],
        )
        self.assertEqual(
            keys_of(written["agents"][1]),
            ["name", "file", "present", "status", "entries", "reply_form", "skills"],
        )
        self.assertEqual(result.keys, tuple(written.items()))


class Apply(unittest.TestCase):
    def test_the_apply_keeps_run_and_names_the_uninstall_when_a_run_was_recorded(self):
        report = report_shape.ApplyReport(
            run="20260101T000000Z-1",
            agents=(
                report_shape.ApplyAgent(
                    name="codex", file="/invented/hooks.json", status="written"
                ),
            ),
        )
        result = report_shape.apply_result(report)
        self.assertEqual(result.state, "ok")
        self.assertEqual(result.next, "symphron install --uninstall")
        self.assertEqual(
            result.fields,
            (
                Field("codex", "/invented/hooks.json — written"),
                Field("run", "20260101T000000Z-1 recorded"),
            ),
        )
        written = report.to_dict()
        self.assertEqual(keys_of(written), ["run", "agents"])
        self.assertEqual(keys_of(written["agents"][0]), ["name", "file", "status"])
        self.assertEqual(written["run"], "20260101T000000Z-1")
        self.assertEqual(result.keys, tuple(written.items()))

    def test_the_apply_writes_run_as_none_and_waits_on_a_refused_agent(self):
        report = report_shape.ApplyReport(
            agents=(
                report_shape.ApplyAgent(
                    name="claude-code", file="/invented/settings.json", status="refused: broken"
                ),
            )
        )
        result = report_shape.apply_result(report)
        self.assertEqual(result.state, "waiting")
        self.assertIsNone(result.next)
        written = report.to_dict()
        self.assertEqual(keys_of(written), ["run", "agents"])
        self.assertIsNone(written["run"])
        self.assertEqual(result.keys, tuple(written.items()))


class Uninstall(unittest.TestCase):
    def test_the_uninstall_renders_hashes_only_where_the_record_carries_them(self):
        report = report_shape.UninstallReport(
            runs=("20260101T000000Z-1",),
            files=(
                report_shape.FileReport(file="/invented/one.json", status="restored"),
                report_shape.FileReport(
                    file="/invented/two.json",
                    status="mismatch",
                    before_sha256=None,
                    now_sha256="now-two",
                ),
            ),
        )
        result = report_shape.uninstall_result(report)
        self.assertEqual(result.state, "waiting")
        self.assertEqual(
            result.fields,
            (
                Field("/invented/one.json", "restored"),
                Field("/invented/two.json", "mismatch (before absent; now now-two)"),
                Field("runs", "20260101T000000Z-1"),
            ),
        )
        written = report.to_dict()
        self.assertEqual(keys_of(written), ["runs", "files"])
        self.assertEqual(keys_of(written["files"][0]), ["file", "status"])
        self.assertEqual(
            keys_of(written["files"][1]), ["file", "status", "before_sha256", "now_sha256"]
        )
        self.assertEqual(written["runs"], ["20260101T000000Z-1"])
        self.assertEqual(result.keys, tuple(written.items()))

    def test_the_uninstall_without_files_or_runs_is_ok(self):
        result = report_shape.uninstall_result(report_shape.UninstallReport())
        self.assertEqual(result.state, "ok")
        self.assertEqual(result.fields, (Field("runs", "none"),))
        self.assertEqual(result.keys, (("runs", []), ("files", [])))


class Check(unittest.TestCase):
    def agent(self, **fields):
        defaults = {"name": "claude-code", "present": True, "entries": {}, "reply_form": "—"}
        return report_shape.CheckAgent(**{**defaults, **fields})

    def test_the_check_renders_a_present_agent_and_omits_unset_options(self):
        report = report_shape.CheckReport(
            agents=(
                self.agent(
                    entries={"Stop": "present"},
                    trust={"Stop": "trusted"},
                    trust_fix="trust codex",
                    other_entries={"Stop": "other-tool"},
                    output_style="kept",
                    skills={
                        "skill-a": report_shape.SkillVerdict(
                            state="matching", file="/invented/skill.md"
                        )
                    },
                    reply_form_check=report_shape.ReplyFormVerdict(
                        state="different",
                        file="/invented/style.md",
                        source="sha256:a",
                        block="sha256:b",
                    ),
                ),
                self.agent(
                    name="hermes",
                    present=False,
                    entries={},
                    reply_form="absent",
                    hook_host="gateway",
                ),
            ),
            chats=(report_shape.ChatReport(chat="chat-a", typed=2, own=True),),
            records=(
                report_shape.RecordReport(
                    raw={
                        "name": "invented",
                        "total": 3,
                        "expiry": "in force",
                        "current": "v1",
                        "chats": ["chat-b"],
                        "scope": [],
                    },
                    name="invented",
                    total=3,
                    expiry="in force",
                    current="v1",
                    chats=("chat-b",),
                ),
            ),
            records_home="/invented/records",
            symphron="/invented/bin/symphron",
            fix="put `symphron` on PATH before the hooks can run",
            runs=(report_shape.RunReport(name="20260101T000000Z-1", manifest=False),),
        )
        result = report_shape.check_result(report)
        self.assertEqual(result.state, "waiting")
        self.assertEqual(
            result.fields,
            (
                Field("claude-code", "present; Stop present (trusted); reply form —"),
                Field("fix", "trust codex"),
                Field(
                    "claude-code reply form",
                    "different (/invented/style.md; source sha256:a; block sha256:b)",
                ),
                Field("skill", "claude-code skill-a matching (/invented/skill.md)"),
                Field("hermes", "absent; reply form absent"),
                Field(
                    "Hermes gateway",
                    "the hooks run in the Hermes gateway process, "
                    "whose environment selects the records folder",
                ),
                Field("records", "/invented/records"),
                Field("record invented", "3 items; in force; body v1"),
                Field(
                    "Hermes chat",
                    "chat-a: 2 messages, served by no record; a record serves it that lists it "
                    "in `chats` of config.toml",
                ),
                Field("claude-code Stop also runs", "other-tool"),
                Field("symphron", "/invented/bin/symphron"),
                Field("unreleased run 20260101T000000Z-1", "no manifest"),
            ),
        )
        written = report.to_dict()
        self.assertEqual(
            keys_of(written),
            [
                "agents",
                "chats",
                "records",
                "records_home",
                "symphron",
                "fix",
                "runs",
            ],
        )
        self.assertEqual(
            keys_of(written["agents"][0]),
            [
                "name",
                "present",
                "entries",
                "reply_form",
                "other_entries",
                "output_style",
                "skills",
                "trust",
                "trust_fix",
                "reply_form_check",
            ],
        )
        self.assertEqual(
            keys_of(written["agents"][1]),
            ["name", "present", "entries", "reply_form", "hook_host"],
        )
        self.assertEqual(
            written["agents"][0]["skills"],
            {"skill-a": {"state": "matching", "file": "/invented/skill.md"}},
        )
        self.assertEqual(
            written["agents"][0]["reply_form_check"],
            {
                "state": "different",
                "file": "/invented/style.md",
                "source": "sha256:a",
                "block": "sha256:b",
            },
        )
        self.assertEqual(
            written["records"],
            [
                {
                    "name": "invented",
                    "total": 3,
                    "expiry": "in force",
                    "current": "v1",
                    "chats": ["chat-b"],
                    "scope": [],
                }
            ],
        )
        self.assertEqual(written["chats"], [["chat-a", 2, True]])
        self.assertEqual(written["runs"], [{"name": "20260101T000000Z-1", "manifest": False}])
        self.assertEqual(result.keys, tuple(written.items()))

    def test_the_check_writes_faults_and_fixes_only_when_set(self):
        report = report_shape.CheckReport(
            agents=(self.agent(),),
            chats=(),
            chats_fault="locked",
            records=(
                report_shape.RecordReport(
                    raw={"name": "—", "fault": "broken"}, name="—", fault="broken"
                ),
            ),
            records_home="/invented/records",
            symphron=None,
            fix="put `symphron` on PATH before the hooks can run",
            runs=(),
            record_fix="declare one",
        )
        result = report_shape.check_result(report)
        self.assertEqual(result.state, "waiting")
        self.assertEqual(
            result.fields,
            (
                Field("claude-code", "present; reply form —"),
                Field("records", "/invented/records"),
                Field("record —", "broken"),
                Field("Hermes chats", "cannot be read (locked)"),
                Field("fix", "declare one"),
                Field("fix", "put `symphron` on PATH before the hooks can run"),
            ),
        )
        written = report.to_dict()
        self.assertEqual(
            keys_of(written),
            [
                "agents",
                "chats",
                "chats_fault",
                "records",
                "records_home",
                "symphron",
                "fix",
                "runs",
                "record_fix",
            ],
        )
        self.assertEqual(written["records"], [{"name": "—", "fault": "broken"}])
        self.assertEqual(result.keys, tuple(written.items()))

    def test_the_check_is_ok_when_nothing_waits_and_the_reply_form_is_matching(self):
        report = report_shape.CheckReport(
            agents=(
                self.agent(
                    reply_form="present",
                    reply_form_check=report_shape.ReplyFormVerdict(
                        state="matching",
                        file="/invented/style.md",
                        source="sha256:a",
                        block="sha256:a",
                    ),
                ),
            ),
            chats=(),
            records=(),
            records_home="/invented/records",
            symphron="/invented/bin/symphron",
            fix="put `symphron` on PATH before the hooks can run",
            runs=(),
        )
        result = report_shape.check_result(report)
        self.assertEqual(result.state, "ok")
        self.assertEqual(
            keys_of(report.to_dict()["agents"][0]["reply_form_check"]),
            ["state", "file", "source", "block"],
        )


if __name__ == "__main__":
    unittest.main()
