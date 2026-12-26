"""The Codex hook entry: which sessions it serves, where it projects, the end-of-turn update from
the session's own transcript, and how failures stay visible; on invented records only."""

import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import codex_records
from local_zone import OFFSET, local_zone
from read_budget import read_share

from symphron.cli import main
from symphron.delivery import handle_codex
from symphron.record import Ledgers, Unfinished, add, adopt, append, entries

SESSION = codex_records.THREAD
BODY = """### D-1 · decision · active

- Words: 「Keep the public API unchanged.」
- Reading: The public API stays as it is.
"""


class CodexHook(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home, self.body = root / "symphron", root / "record.md"
        self.home.mkdir()
        self.body.write_text(BODY, encoding="utf-8")
        self.ledgers = Ledgers(self.home / "records" / "invented")
        adopt(self.ledgers, self.body, "2026-12-19T08:00:00Z")
        self.transcript = root / "rollout.jsonl"
        self.transcript.write_text(
            "".join(
                json.dumps(record) + "\n"
                for record in (
                    codex_records.meta(),
                    codex_records.turn("user"),
                    *codex_records.said("Keep the public API unchanged.", "e1"),
                )
            ),
            encoding="utf-8",
        )
        self.configure()

    def tearDown(self):
        self.folder.cleanup()

    def configure(self, until="2099-12-31", sessions=(SESSION,)):
        listed = ", ".join(f'"{s}"' for s in sessions)
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'sessions = [{listed}]\nuntil = "{until}"\n',
            encoding="utf-8",
        )

    def payload(self, event="UserPromptSubmit", session=SESSION, **more):
        return {
            "hook_event_name": event,
            "session_id": session,
            "transcript_path": str(self.transcript),
            "cwd": str(Path(self.folder.name)),
            **more,
        }

    def context(self, output):
        return output["hookSpecificOutput"]["additionalContext"]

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

    def test_a_prompt_gives_the_projection_the_directory_and_its_text(self):
        self.add_task("T-1", ["src"])
        root = Path(self.folder.name)
        output = handle_codex(
            self.payload(cwd=str(root / "docs"), prompt="look at `../src/app.py`"), self.home
        )
        self.assertIn("- T-1 ", self.context(output))
        shutil.rmtree(self.home / "held")  # the next prompt is a session's first
        output = handle_codex(
            self.payload(cwd=str(root / "docs"), prompt="nothing here"), self.home
        )
        self.assertNotIn("- T-1 ", self.context(output))
        self.assertIn(" 1 more applies elsewhere: ", self.context(output))

    def test_a_session_start_gives_the_directory_without_a_prompt(self):
        self.add_task("T-1", ["src"])
        self.add_task("T-2", ["docs"])
        root = Path(self.folder.name)
        output = handle_codex(
            self.payload(
                "SessionStart", source="resume", cwd=str(root / "src"), prompt="../docs/a.md"
            ),
            self.home,
        )
        self.assertIn("- T-1 ", self.context(output))
        self.assertNotIn("- T-2 ", self.context(output))
        self.assertIn(" 1 more applies elsewhere: ", self.context(output))

    def test_a_payload_value_that_is_not_text_is_passed_as_none(self):
        self.add_task("T-1", ["src"])
        root = Path(self.folder.name)
        output = handle_codex(self.payload(cwd=5), self.home)
        self.assertIn("- T-1 ", self.context(output))
        self.assertNotIn("elsewhere", self.context(output))
        shutil.rmtree(self.home / "held")  # the next prompt is a session's first
        output = handle_codex(self.payload(cwd=str(root / "docs"), prompt=5), self.home)
        self.assertNotIn("- T-1 ", self.context(output))
        self.assertIn(" 1 more applies elsewhere: ", self.context(output))

    def test_a_prompt_says_when_its_message_arrived(self):
        with local_zone():
            output = handle_codex(self.payload(), self.home, now="2031-01-01T18:15:00Z")
        self.assertIn(
            f"This message arrived 2031-01-02 00:00:00{OFFSET}, local time.",
            self.context(output),
        )

    def test_a_resumed_session_says_when_the_projection_was_made(self):
        with local_zone():
            output = handle_codex(
                self.payload("SessionStart", source="resume"),
                self.home,
                now="2031-01-01T18:15:00Z",
            )
        lines = self.context(output).splitlines()
        self.assertEqual(
            lines[0],
            f"Made 2031-01-02 00:00:00{OFFSET}, local time. Session {SESSION}. The session was "
            "resumed: this replaces every earlier projection.",
        )

    def test_a_prompt_receives_the_projection_and_is_logged(self):
        output = handle_codex(self.payload(), self.home)
        self.assertIn("Keep the public API unchanged.", self.context(output))
        log = [
            json.loads(line)
            for line in (self.ledgers / "deliveries.jsonl").read_text().splitlines()
        ]
        self.assertEqual(len(log), 1)
        self.assertEqual(
            set(log[0]),
            {
                "at",
                "event",
                "agent",
                "source",
                "session",
                "kind",
                "chars",
                "shortened",
                "cut",
                "exceeded",
            },
        )
        self.assertEqual(
            {key: log[0][key] for key in ("event", "agent", "source", "session")},
            {
                "event": "UserPromptSubmit",
                "agent": "codex",
                "source": None,
                "session": SESSION,
            },
        )

    def test_a_resumed_compacted_or_forked_session_start_receives_the_projection(self):
        for source in ("resume", "compact", "fork"):
            with self.subTest(source=source):
                output = handle_codex(self.payload("SessionStart", source=source), self.home)
                self.assertIn("Keep the public API unchanged.", self.context(output))

    def test_another_session_start_source_receives_nothing(self):
        self.assertIsNone(handle_codex(self.payload("SessionStart", source="startup"), self.home))

    def test_a_startup_session_start_also_reports_a_configuration_fault(self):
        (self.home / "config.toml").write_text("[[record]\nname = ", encoding="utf-8")
        output = handle_codex(self.payload("SessionStart", source="startup"), self.home)
        self.assertEqual(list(output), ["systemMessage"])
        self.assertIn("config.toml", output["systemMessage"])
        self.assertIn("cannot be used", output["systemMessage"])

    def test_the_output_is_one_hook_event_object(self):
        output = handle_codex(self.payload(), self.home)
        self.assertEqual(set(output), {"hookSpecificOutput"})
        self.assertEqual(output["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")

    def test_an_unlisted_session_receives_nothing(self):
        self.assertIsNone(handle_codex(self.payload(session="thr_other"), self.home))

    def test_a_record_past_its_end_date_receives_nothing(self):
        self.configure(until="2000-01-01")
        self.assertIsNone(handle_codex(self.payload(), self.home))
        self.assertFalse((self.ledgers / "deliveries.jsonl").exists())

    def test_the_turn_end_stores_what_is_new_and_prints_nothing(self):
        self.assertIsNone(handle_codex(self.payload("Stop"), self.home))
        from symphron.record import entries

        self.assertEqual(
            [entry["text"] for entry in entries(self.ledgers / "words.jsonl")],
            ["Keep the public API unchanged."],
        )
        status = json.loads(
            (self.ledgers / "status" / f"{SESSION}.json").read_text(encoding="utf-8")
        )
        self.assertEqual(status["state"], "done")
        self.assertFalse((self.ledgers / "questions.jsonl").exists())

    def test_a_turn_that_is_interrupted_is_stored(self):
        from symphron.record import entries

        marker = codex_records.stated("<turn_aborted>", "m-9", kinds=("generic.turn_aborted",))
        with self.transcript.open("a", encoding="utf-8") as log:
            log.write(json.dumps(marker) + "\n")
        self.assertIsNone(handle_codex(self.payload("Interrupt"), self.home))
        self.assertEqual(
            [entry["text"] for entry in entries(self.ledgers / "words.jsonl")],
            ["Keep the public API unchanged."],
        )

    def test_the_turn_end_lets_the_rule_decide_a_typed_continuation(self):
        append(
            self.ledgers / "words.jsonl",
            [
                {
                    "kind": "words",
                    "message_id": "m-own",
                    "sha256": "7c9691192f1b73408bbe4c0cb6d00db94375ca9d8fce0a0d5985e7a5178f083f",
                    "text": "继续",
                    "source": "own",
                    "agent": "claude-code",
                    "session": "sess-own",
                    "timestamp": "2026-12-19T08:00:00.000Z",
                    "evidence": "invented",
                }
            ],
        )
        self.assertIsNone(handle_codex(self.payload("Stop"), self.home))
        self.assertEqual(
            [
                (entry["message_id"], entry["to"], entry["by"])
                for entry in entries(self.ledgers / "destinations.jsonl")
            ],
            [
                (
                    "m-own",
                    {"none": "acknowledgement"},
                    {"rule": "acknowledgement", "version": 2},
                )
            ],
        )

    def test_a_payload_without_an_event_prints_nothing(self):
        self.assertIsNone(handle_codex({"session_id": SESSION}, self.home))

    def test_a_payload_that_is_not_an_object_prints_nothing(self):
        self.assertIsNone(handle_codex([], self.home))

    def test_an_event_outside_the_delivery_prints_nothing(self):
        self.assertIsNone(handle_codex(self.payload("PreToolUse"), self.home))

    def test_a_stop_without_a_transcript_prints_nothing(self):
        payload = self.payload("Stop")
        payload.pop("transcript_path")
        self.assertIsNone(handle_codex(payload, self.home))
        self.assertFalse((self.ledgers / "words.jsonl").exists())

    def test_a_failed_projection_becomes_a_context_naming_the_failure(self):
        (self.ledgers / "items.jsonl").unlink()
        output = handle_codex(self.payload(), self.home)
        self.assertIn("projection failed", self.context(output))
        self.assertIn(str(self.body), self.context(output))
        self.assertFalse((self.ledgers / "deliveries.jsonl").exists())

    def test_the_entry_reads_codex_payloads_from_standard_input(self):
        stdin, stdout = io.StringIO(json.dumps(self.payload())), io.StringIO()
        old_env, old_stdin = os.environ.copy(), os.sys.stdin
        os.environ.update(SYMPHRON_HOME=str(self.home))
        os.sys.stdin = stdin
        try:
            with redirect_stdout(stdout):
                self.assertEqual(main(["hook", "codex"]), 0)
        finally:
            os.sys.stdin = old_stdin
            os.environ.clear()
            os.environ.update(old_env)
        printed = json.loads(stdout.getvalue())
        self.assertIn("Keep the public API unchanged.", self.context(printed))

    def test_a_later_turn_reads_only_the_lines_written_since(self):
        from symphron.record import entries

        self.assertIsNone(handle_codex(self.payload("Stop"), self.home))
        lines = self.transcript.read_text(encoding="utf-8").splitlines(keepends=True)
        lines[0] = "x" * (len(lines[0]) - 1) + "\n"  # the same length, no longer JSON
        self.transcript.write_text("".join(lines), encoding="utf-8")
        with self.transcript.open("a", encoding="utf-8") as log:
            for record in (
                codex_records.turn("user", "t-2"),
                *codex_records.said("And the CLI.", "e2", "t-2"),
            ):
                log.write(json.dumps(record) + "\n")
        self.assertIsNone(handle_codex(self.payload("Stop"), self.home))
        status = json.loads(
            (self.ledgers / "status" / f"{SESSION}.json").read_text(encoding="utf-8")
        )
        self.assertEqual(status["state"], "done")
        self.assertEqual(
            [entry["text"] for entry in entries(self.ledgers / "words.jsonl")],
            ["Keep the public API unchanged.", "And the CLI."],
        )

    def test_an_unreadable_transcript_line_fails_the_turn_and_stores_nothing(self):
        with self.transcript.open("a", encoding="utf-8") as log:
            log.write("this is not JSON\n")
        self.assertIsNone(handle_codex(self.payload("Stop"), self.home))
        status = json.loads(
            (self.ledgers / "status" / f"{SESSION}.json").read_text(encoding="utf-8")
        )
        self.assertEqual(status["state"], "failed")
        self.assertIn("lines of the Codex transcript are not readable JSON", status["error"])
        self.assertFalse((self.ledgers / "words.jsonl").exists())

    def test_a_stop_the_store_stopped_leaves_the_place_unmoved(self):
        self.assertIsNone(handle_codex(self.payload("Stop"), self.home))
        place = next((self.ledgers / "cursors" / "codex").glob("*.json"))
        before = place.read_bytes()
        with self.transcript.open("a", encoding="utf-8") as log:
            for record in (
                codex_records.turn("user", "t-2"),
                *codex_records.said("And the CLI.", "e2", "t-2"),
            ):
                log.write(json.dumps(record) + "\n")
        with patch("symphron.delivery.sources.store_words", side_effect=Unfinished(0, 1)):
            self.assertIsNone(handle_codex(self.payload("Stop"), self.home))
        self.assertEqual(place.read_bytes(), before)

    def test_a_read_is_given_half_the_time_left(self):
        share = read_share("read_codex", lambda: handle_codex(self.payload("Stop"), self.home))
        self.assertAlmostEqual(share, 0.5, delta=0.05)


if __name__ == "__main__":
    unittest.main()
