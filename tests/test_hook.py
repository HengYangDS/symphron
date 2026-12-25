"""The Claude Code hook entry: which sessions it serves, the end-of-turn update, the projection
on each prompt and after a resume or compaction, and how failures stay visible; on invented
records only."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import test_extract_claude_code as claude_code
import test_questions as questions
from read_budget import read_share

from symphron.cli import main
from symphron.delivery import handle
from symphron.record import Ledgers, Projection, add, adopt, change, destinations, entries

SESSION = claude_code.SESSION
BODY = """### D-1 · decision · active

- Words: 「Keep the public API unchanged.」
- Reading: The public API stays as it is.
"""


class HookCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home, self.body, self.transcript = (
            root / "symphron",
            root / "record.md",
            root / "session.jsonl",
        )
        self.home.mkdir()
        self.body.write_text(BODY, encoding="utf-8")
        self.ledgers = Ledgers(self.home / "records" / "invented")
        adopt(self.ledgers, self.body, "2026-12-19T08:00:00Z")
        self.configure()
        self.write_transcript(
            [
                claude_code.user(
                    "Keep the public API unchanged.",
                    "u-1",
                    origin={"kind": "human"},
                    promptSource="typed",
                )
            ]
        )

    def tearDown(self):
        self.folder.cleanup()

    def configure(self, until="2099-12-31", sessions=(SESSION,)):
        listed = ", ".join(f'"{s}"' for s in sessions)
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'sessions = [{listed}]\nuntil = "{until}"\n',
            encoding="utf-8",
        )

    def write_transcript(self, records):
        self.transcript.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")

    def run_hook(self, event, **more):
        payload = {
            "hook_event_name": event,
            "session_id": SESSION,
            "transcript_path": str(self.transcript),
            "cwd": "/tmp",
        } | more
        return handle(payload, self.home, today="2031-01-02")

    def written(self):
        return sorted(
            str(path.relative_to(self.home)) for path in (self.home / "records").rglob("*")
        )

    def status(self, session=SESSION):
        return json.loads((self.ledgers / "status" / f"{session}.json").read_text())

    def add_task(self, ident, applies):
        add(
            self.ledgers,
            self.body,
            id=ident,
            level="task",
            fields=[
                "Words=「finish the thing」",
                "Carrier=notes/plan.md",
                "Plan=none (no plan file)",
            ],
            applies=applies,
            by={"person": True},
            now="2026-12-19T08:00:00Z",
        )


class Hook(HookCase):
    def test_a_session_not_listed(self):
        self.configure(sessions=("another-session",))
        self.assertIsNone(self.run_hook("UserPromptSubmit"))
        before = self.written()
        self.assertIsNone(self.run_hook("Stop"))
        self.assertEqual(self.written(), before)

    def test_a_record_past_its_end_date(self):
        self.configure(until="2031-01-01")
        self.assertIsNone(self.run_hook("UserPromptSubmit"))

    def test_a_turn_ends(self):
        self.write_transcript(
            [
                claude_code.user(
                    "Keep the public API unchanged.",
                    "u-1",
                    origin={"kind": "human"},
                    promptSource="typed",
                ),
                questions.assistant("a-1", questions.text("我这样理解：接口不变。[D-1 v1]")),
            ]
        )
        self.assertIsNone(self.run_hook("Stop"))
        self.assertEqual(
            [w["text"] for w in entries(self.ledgers / "words.jsonl")],
            ["Keep the public API unchanged."],
        )
        self.assertEqual(
            [(q["entry"], q["version"]) for q in entries(self.ledgers / "questions.jsonl")],
            [("D-1", 1)],
        )
        status = self.status()
        self.assertEqual(status["state"], "done")
        self.assertIn("updated_at", status)

    def test_a_prompt(self):
        self.run_hook("Stop")
        output = self.run_hook("UserPromptSubmit")
        self.assertEqual(output["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        context = output["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Record invented: 1 item.", context)
        self.assertIn("「Keep the public API unchanged.」", context)
        logged = [
            json.loads(line)
            for line in (self.ledgers / "deliveries.jsonl").read_text().splitlines()
        ]
        self.assertEqual(
            [(d["event"], d["chars"] == len(context)) for d in logged],
            [("UserPromptSubmit", True)],
        )
        self.assertEqual((self.ledgers / "deliveries.jsonl").stat().st_mode & 0o777, 0o600)

    def test_a_turn_that_fails_or_is_interrupted_is_stored(self):
        for number, event in enumerate(("StopFailure", "Interrupt")):
            text = f"Said before the turn ended by {event}."
            record = claude_code.user(text, f"u-{number}", origin={"kind": "human"})
            self.write_transcript([record])
            self.assertIsNone(self.run_hook(event))
            self.assertIn(text, [e["text"] for e in entries(self.ledgers / "words.jsonl")])

    def test_a_resumed_compacted_or_forked_session(self):
        for source in ("resume", "compact", "fork"):
            with self.subTest(source=source):
                context = self.run_hook("SessionStart", source=source)["hookSpecificOutput"][
                    "additionalContext"
                ]
                self.assertIn("this replaces every earlier projection", context.splitlines()[0])
        self.assertIsNone(self.run_hook("SessionStart", source="startup"))

    def test_a_projection_that_cut_items(self):
        (self.home / "config.toml").write_text(
            (self.home / "config.toml").read_text() + "budget = 200\n", encoding="utf-8"
        )
        output = self.run_hook("UserPromptSubmit")
        self.assertRegex(output["systemMessage"], r"record invented does not fit: \d+ left out")

    def test_a_record_of_questions_over_its_budget_is_named_too(self):
        projection = Projection("text", 0, 0, True)
        with mock.patch("symphron.delivery.context._fitted", return_value=projection):
            output = self.run_hook("UserPromptSubmit")
        self.assertIn("does not fit: 0 left out, over budget.", output["systemMessage"])

    def test_the_record_cannot_be_read(self):
        self.write_transcript(
            [
                {
                    "type": "attachment",
                    "uuid": "x",
                    "sessionId": SESSION,
                    "timestamp": "2031-01-02T03:04:05.000Z",
                    "message": {"role": "user", "content": "odd"},
                }
            ]
        )
        self.assertIsNone(self.run_hook("Stop"))
        self.assertEqual(self.status()["state"], "failed")
        context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Ledger update failed", context)

    def test_the_projection_fails(self):
        (self.ledgers / "items.jsonl").unlink()
        output = self.run_hook("UserPromptSubmit")
        context = output["hookSpecificOutput"]["additionalContext"]
        self.assertIn("projection failed", context)
        self.assertIn(str(self.body), context)
        self.assertFalse((self.ledgers / "deliveries.jsonl").exists())

    def test_the_payload_cannot_be_read(self):
        import sys
        from unittest import mock

        printed = io.StringIO()
        with (
            mock.patch.object(sys, "stdin", io.StringIO("not json")),
            redirect_stdout(printed),
        ):
            self.assertEqual(main(["hook", "claude-code"]), 0)
        self.assertEqual(printed.getvalue(), "")

    def test_a_payload_nested_too_deep(self):
        import sys
        from unittest import mock

        printed = io.StringIO()
        with (
            mock.patch.object(sys, "stdin", io.StringIO("[" * 100000)),
            redirect_stdout(printed),
        ):
            self.assertEqual(main(["hook", "claude-code"]), 0)
        self.assertEqual(printed.getvalue(), "")

    def test_output_where_standard_output_is_ascii(self):
        import os
        import sys
        from unittest import mock

        change(
            self.ledgers,
            self.body,
            id="D-1",
            fields=["Words=「接口不变。」"],
            by={"person": True},
            now="2026-12-19T08:00:00Z",
        )
        payload = json.dumps(
            {
                "hook_event_name": "UserPromptSubmit",
                "session_id": SESSION,
                "transcript_path": str(self.transcript),
                "cwd": "/tmp",
            }
        )
        raw = io.BytesIO()
        out = io.TextIOWrapper(raw, encoding="ascii")
        with (
            mock.patch.object(sys, "stdin", io.StringIO(payload)),
            mock.patch.object(sys, "stdout", out),
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
        ):
            self.assertEqual(main(["hook", "claude-code"]), 0)
            out.flush()
        self.assertIn(
            "接口不变",
            json.loads(raw.getvalue().decode("utf-8"))["hookSpecificOutput"]["additionalContext"],
        )

    def test_a_failure_inside_the_hook_is_shown_on_a_prompt(self):
        import sys
        from unittest import mock

        payload = json.dumps(
            {
                "hook_event_name": "UserPromptSubmit",
                "session_id": SESSION,
                "cwd": "/tmp",
            }
        )
        printed = io.StringIO()
        with (
            mock.patch(
                "symphron.delivery.hook.handle",
                side_effect=RuntimeError("broken install"),
            ),
            mock.patch.object(sys, "stdin", io.StringIO(payload)),
            redirect_stdout(printed),
        ):
            self.assertEqual(main(["hook", "claude-code"]), 0)
        context = json.loads(printed.getvalue())["hookSpecificOutput"]["additionalContext"]
        self.assertIn("symphron hook failed", context)
        self.assertIn("broken install", context)

    def test_the_command_prints_the_hook_output(self):
        import os
        import sys
        from unittest import mock

        payload = json.dumps(
            {
                "hook_event_name": "UserPromptSubmit",
                "session_id": SESSION,
                "transcript_path": str(self.transcript),
                "cwd": "/tmp",
            }
        )
        printed = io.StringIO()
        with (
            mock.patch.object(sys, "stdin", io.StringIO(payload)),
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(printed),
        ):
            self.assertEqual(main(["hook", "claude-code"]), 0)
        self.assertEqual(
            json.loads(printed.getvalue())["hookSpecificOutput"]["hookEventName"],
            "UserPromptSubmit",
        )


class Configuration(HookCase):
    def write_config(self, text):
        (self.home / "config.toml").write_text(text, encoding="utf-8")

    def record(self, name="invented", body=None, sessions=None, until='"2099-12-31"', more=""):
        sessions = f'["{SESSION}"]' if sessions is None else sessions
        until_line = f"until = {until}\n" if until is not None else ""
        return (
            f'[[record]]\nname = "{name}"\nbody = "{body or self.body}"\n'
            f"sessions = {sessions}\n{until_line}{more}\n"
        )

    def assert_refused(self, text, phrase):
        self.write_config(text)
        before = self.written()
        output = self.run_hook("UserPromptSubmit")
        # a fault, not a projection: the output is the one system message naming the file
        self.assertEqual(list(output), ["systemMessage"])
        self.assertIn("config.toml", output["systemMessage"])
        self.assertIn(phrase, output["systemMessage"])
        self.assertIsNone(self.run_hook("Stop"))
        self.assertEqual(self.written(), before)

    def test_sessions_written_as_one_text(self):
        self.assert_refused(self.record(sessions=f'"before-{SESSION}-after"'), "sessions")

    def test_a_session_that_is_not_a_plain_name(self):
        self.assert_refused(self.record(sessions='["../elsewhere"]'), "sessions")

    def test_an_end_date_that_is_not_a_date(self):
        self.assert_refused(self.record(until='"2031-1-1"'), "until")

    def test_a_record_without_an_end_date(self):
        self.assert_refused(self.record(until=None), "until")

    def test_an_end_date_written_as_a_date(self):
        self.write_config(self.record(until="2031-01-01"))
        self.assertIsNone(self.run_hook("UserPromptSubmit"))
        self.write_config(self.record(until="2031-01-02"))
        self.assertIn("hookSpecificOutput", self.run_hook("UserPromptSubmit"))

    def test_a_session_listed_by_two_records(self):
        self.assert_refused(self.record() + self.record(name="other"), SESSION)

    def test_two_records_with_one_name(self):
        self.assert_refused(self.record() + self.record(sessions='["another-session"]'), "invented")

    def test_a_relative_path(self):
        self.assert_refused(self.record(body="record.md"), "absolute")

    def test_a_configuration_that_cannot_be_parsed(self):
        self.assert_refused("[[record]\nname = ", "cannot be used")

    def test_a_startup_session_start_also_reports_a_configuration_fault(self):
        self.write_config("[[record]\nname = ")
        output = self.run_hook("SessionStart", source="startup")
        self.assertEqual(list(output), ["systemMessage"])
        self.assertIn("config.toml", output["systemMessage"])
        self.assertIn("cannot be used", output["systemMessage"])

    def test_a_configuration_that_cannot_be_read(self):
        import os

        self.write_config(self.record())
        os.chmod(self.home / "config.toml", 0)
        try:
            self.assert_refused_without_writing()
        finally:
            os.chmod(self.home / "config.toml", 0o600)

    def assert_refused_without_writing(self):
        before = self.written()
        output = self.run_hook("UserPromptSubmit")
        self.assertIn("cannot be used", output["systemMessage"])
        self.assertEqual(self.written(), before)

    def test_no_configuration(self):
        (self.home / "config.toml").unlink()
        self.assertIsNone(self.run_hook("UserPromptSubmit"))
        self.assertIsNone(self.run_hook("Stop"))


class Update(HookCase):
    def test_the_status_says_running_while_the_update_runs(self):
        from unittest import mock

        from symphron.extraction import read_claude_code

        seen = []

        def reading(path, cursor=None, **named):
            seen.append(self.status()["state"])
            return read_claude_code(path, cursor, **named)

        with mock.patch("symphron.delivery.sources.read_claude_code", side_effect=reading):
            self.run_hook("Stop")
        self.assertEqual(seen, ["running"])
        self.assertEqual(self.status()["state"], "done")

    def test_a_read_is_given_half_the_time_left(self):
        share = read_share("read_claude_code", lambda: self.run_hook("Stop"))
        self.assertAlmostEqual(share, 0.5, delta=0.05)

    def test_an_update_that_was_stopped(self):
        (self.ledgers / "status").mkdir(parents=True)
        (self.ledgers / "status" / f"{SESSION}.json").write_text(
            '{"state": "running", "started_at": "2031-01-02T03:00:00Z"}'
        )
        context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("has not finished", context)

    def test_a_status_nested_too_deep_reads_as_not_readable(self):
        (self.ledgers / "status").mkdir(parents=True)
        deep = "[" * 1000 + "0" + "]" * 1000
        (self.ledgers / "status" / f"{SESSION}.json").write_text(
            '{"state": "done", "updated_at": "2031-01-02T03:00:00Z", "deep": ' + deep + "}"
        )
        context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(
            context.splitlines()[1],
            f"The ledger status at {self.ledgers / 'status' / f'{SESSION}.json'} cannot be read.",
        )

    def test_a_session_record_that_cannot_be_read(self):
        from unittest import mock

        from symphron.extraction import UnknownFormat

        with mock.patch(
            "symphron.delivery.sources.read_claude_code",
            side_effect=UnknownFormat("odd block"),
        ):
            self.run_hook("Stop")
        self.assertEqual(list(entries(self.ledgers / "words.jsonl")), [])
        self.assertEqual(self.status()["state"], "failed")

    def test_a_record_with_a_line_that_is_not_json(self):
        self.transcript.write_text(
            json.dumps(
                claude_code.user(
                    "Keep the public API unchanged.",
                    "u-1",
                    origin={"kind": "human"},
                    promptSource="typed",
                )
            )
            + "\n{not json\n",
            encoding="utf-8",
        )
        self.run_hook("Stop")
        self.assertEqual(list(entries(self.ledgers / "words.jsonl")), [])
        status = self.status()
        self.assertEqual(status["state"], "failed")
        self.assertIn("not readable", status["error"])

    def test_two_sessions_share_a_record(self):
        other = "99999999-8888-7777-6666-555555555555"
        self.configure(sessions=(SESSION, other))
        broken = self.transcript.with_name("other.jsonl")
        broken.write_text("{not json\n", encoding="utf-8")
        self.run_hook("Stop", session_id=other, transcript_path=str(broken))
        self.run_hook("Stop")
        self.assertIn(
            "Record invented",
            self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"],
        )
        self.assertIn(
            "Ledger update failed",
            self.run_hook("UserPromptSubmit", session_id=other)["hookSpecificOutput"][
                "additionalContext"
            ],
        )

    def test_a_status_that_is_not_an_object(self):
        (self.ledgers / "status").mkdir(parents=True)
        (self.ledgers / "status" / f"{SESSION}.json").write_text("[]")
        context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("cannot be read", context)

    def test_the_ledger_folder_cannot_be_made(self):
        blocker = Path(self.folder.name) / "a-file"
        blocker.write_text("x")
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\nsessions = ["{SESSION}"]\n'
            f'until = "2099-12-31"\nledgers = "{blocker / "ledgers"}"\n',
            encoding="utf-8",
        )
        self.assertIsNone(self.run_hook("Stop"))
        context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("failed", context)
        self.assertIn(str(self.body), context)

    def test_a_start_source_that_is_not_text(self):
        self.assertIsNone(self.run_hook("SessionStart", source=[]))


class Destinations(HookCase):
    def test_the_turn_end_lets_the_rule_decide_a_typed_continuation(self):

        self.write_transcript(
            [claude_code.user("继续", "u-2", origin={"kind": "human"}, promptSource="typed")]
        )
        self.assertIsNone(self.run_hook("Stop"))
        self.assertEqual(
            [
                (entry["message_id"], entry["to"], entry["by"])
                for entry in entries(self.ledgers / "destinations.jsonl")
            ],
            [
                (
                    "u-2",
                    {"none": "acknowledgement"},
                    {"rule": "acknowledgement", "version": 2},
                )
            ],
        )
        self.assertEqual(destinations.awaiting(self.ledgers), ([], 0))
        self.run_hook("UserPromptSubmit")
        self.assertEqual(destinations.awaiting(self.ledgers), ([], 0))

    def test_a_new_message_the_rule_does_not_decide_is_listed_in_the_next_projection(
        self,
    ):
        self.write_transcript(
            [
                claude_code.user(
                    "把导出格式改成 CSV",
                    "u-2",
                    origin={"kind": "human"},
                    promptSource="typed",
                )
            ]
        )
        self.assertIsNone(self.run_hook("Stop"))
        context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("## No destination yet", context)
        self.assertIn("Each needs one: `symphron destination set --record invented ", context)
        self.assertIn("把导出格式改成 CSV", context)

    def test_a_judge_table_in_the_config_is_ignored(self):
        with (self.home / "config.toml").open("a", encoding="utf-8") as config:
            config.write('\n[judge]\ncommand = "/bin/true"\n')
        self.assertIsNone(self.run_hook("Stop"))
        self.assertEqual(self.status()["state"], "done")
        context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("「Keep the public API unchanged.」", context)

    def test_a_failed_destination_write_leaves_the_words_and_fails_the_update(self):
        (self.ledgers / "destinations.jsonl").mkdir()
        self.assertIsNone(self.run_hook("Stop"))
        self.assertEqual(
            [word["text"] for word in entries(self.ledgers / "words.jsonl")],
            ["Keep the public API unchanged."],
        )
        self.assertEqual(self.status()["state"], "failed")


if __name__ == "__main__":
    unittest.main()
