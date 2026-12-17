"""The judge sidecar at the end of a turn and `symphron proposals`, on invented records only: a
stub sidecar written beside the test's files stands in for the local judge."""

import hashlib
import io
import json
import os
import sys
import tempfile
import textwrap
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import test_extract_claude_code as claude_code
import test_questions as questions

from symphron.cli import main
from symphron.delivery import handle
from symphron.delivery import judge as judge_module
from symphron.extraction import Message
from symphron.record import entries

SESSION = claude_code.SESSION
BODY = """### D-1 · decision · active

- Words: 「Keep the public API unchanged.」
- Reading: The public API stays as it is.
"""

# A stub sidecar: it records the payload it was given beside itself and prints what its own
# `mode` file names, so a test controls the answer and can read the input back.
STUB = textwrap.dedent(
    """\
    #!{python}
    import json, sys, time
    from pathlib import Path
    here = Path(__file__).resolve().parent
    payload = json.loads(sys.stdin.read())
    (here / "last_input.json").write_text(json.dumps(payload, ensure_ascii=False))
    with (here / "calls").open("a") as calls:
        calls.write("call\\n")
    mode = (here / "mode").read_text().strip() if (here / "mode").exists() else "proposal"
    if mode == "sleep":
        time.sleep(30)
    if mode == "child":
        import subprocess
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        (here / "child.pid").write_text(str(child.pid))
        time.sleep(30)
    if mode == "not_ready":
        print(json.dumps({{"kind": "ambiguous", "target": None, "reading": None,
            "language": "unknown", "confidence": 0.0, "evidence_span": "",
            "abstain_reason": "model not loaded; loading it; no proposal"}}))
        sys.exit(0)
    if mode == "noise":
        print("not json")
        sys.exit(0)
    if mode == "fail":
        sys.exit(1)
    if mode == "no_reading":
        print(json.dumps({{"kind": "task", "target": None, "reading": None,
            "language": "en", "confidence": 0.9, "evidence_span": "",
            "abstain_reason": None}}))
        sys.exit(0)
    if mode == "confirm":
        print(json.dumps({{"kind": "confirm", "target": {{"entry": "D-1", "version": 1}},
            "reading": None, "language": "en", "confidence": 1.0,
            "evidence_span": "", "abstain_reason": None}}))
        sys.exit(0)
    print(json.dumps({{"kind": "constraint", "target": None,
        "reading": "The public API stays unchanged.", "language": "en", "confidence": 0.8,
        "evidence_span": "API unchanged", "abstain_reason": None}}))
    """
)


def user(text, uuid, *, origin=None, **extra):
    return claude_code.user(
        text, uuid, origin=origin or {"kind": "human"}, promptSource="typed", **extra
    )


class JudgeCase(unittest.TestCase):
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
        self.ledgers = self.home / "records" / "invented"
        self.bin = root / "judge"
        self.bin.mkdir()
        self.stub = self.bin / "judge.py"
        self.stub.write_text(STUB.format(python=sys.executable), encoding="utf-8")
        self.stub.chmod(0o755)
        self.configure(judge=True)
        self.write_transcript([user("Keep the public API unchanged.", "u-1")])

    def tearDown(self):
        self.folder.cleanup()

    def configure(self, until="2099-12-31", sessions=(SESSION,), judge=True, extra=""):
        listed = ", ".join(f'"{s}"' for s in sessions)
        text = (
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'sessions = [{listed}]\nuntil = "{until}"\n'
        )
        if judge:
            text += (
                f'\n[judge]\ncommand = "{self.stub}"\nargs = ["--timeout", "8"]\n'
                "timeout_seconds = 2\n"
            )
        (self.home / "config.toml").write_text(text + extra, encoding="utf-8")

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

    def proposals(self):
        path = self.ledgers / "proposals.jsonl"
        self.assertTrue(path.exists(), "no proposals ledger was written")
        return [e for e in entries(path)]

    def mode(self, value):
        (self.bin / "mode").write_text(value, encoding="utf-8")

    def last_input(self):
        return json.loads((self.bin / "last_input.json").read_text(encoding="utf-8"))


class Proposes(JudgeCase):
    def test_a_turn_ends_and_the_sidecar_is_called_once(self):
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text("I will keep the public API unchanged.")),
                user("Keep the public API unchanged.", "u-1"),
            ]
        )
        self.assertIsNone(self.run_hook("Stop"))
        stored = self.proposals()
        self.assertEqual(len(stored), 1)
        entry = stored[0]
        self.assertEqual(entry["kind"], "proposal")
        self.assertEqual(entry["record"], "invented")
        self.assertEqual(entry["agent"], "claude-code")
        self.assertEqual(entry["session"], SESSION)
        self.assertEqual(entry["message_id"], "u-1")
        self.assertEqual(entry["answer"]["kind"], "constraint")
        self.assertEqual(entry["answer"]["reading"], "The public API stays unchanged.")
        words = list(entries(self.ledgers / "words.jsonl"))
        self.assertEqual([w["text"] for w in words], ["Keep the public API unchanged."])
        self.assertFalse((self.ledgers / "readings.jsonl").exists())

    def test_a_card_without_a_reading_is_an_abstention(self):
        """A level and no reading cannot become a card, so the answer is kept as an abstention
        naming why."""
        self.mode("no_reading")
        self.write_transcript([user("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        answer = self.proposals()[0]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("without a reading", answer["abstain_reason"])

    def test_a_call_with_neither_a_limit_nor_a_deadline_uses_the_configured_time(self):
        text = "Keep the public API unchanged."
        message = Message(
            "own",
            text,
            hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "claude-code",
            SESSION,
            "u-1",
            "2031-01-02T03:04:05.000Z",
            "typed",
        )
        answer = judge_module.judge_message(
            self.home,
            {"name": "invented", "ledgers": self.ledgers},
            SESSION,
            message,
            self.transcript,
        )
        self.assertEqual(answer["kind"], "constraint")

    def test_the_input_follows_the_contract(self):
        long_text = "A" * 5000
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text(long_text)),
                user("Keep the public API unchanged.", "u-1"),
            ]
        )
        self.run_hook("Stop")
        sent = self.last_input()
        self.assertEqual(sent["message"]["text"], "Keep the public API unchanged.")
        self.assertEqual(sent["message"]["agent"], "claude-code")
        self.assertEqual(sent["message"]["session"], SESSION)
        self.assertEqual(sent["message"]["record_id"], "invented")
        self.assertEqual(sent["message"]["origin_class"], "own")
        self.assertEqual(sent["message"]["message_id"], "u-1")
        self.assertEqual(sent["message"]["time"], "2031-01-02T03:04:05.000Z")
        self.assertEqual(len(sent["context"]["previous_agent_message"]), 4000)
        self.assertEqual(sent["record"]["items"], [])
        self.assertNotIn("last_restated", sent["record"])
        self.assertEqual(sent["conventions"]["reading_limit"], 110)
        self.assertIn("(?P<entry>", sent["conventions"]["marker"])
        self.assertIn("同意", sent["conventions"]["agreement"]["confirm"])
        self.assertIn("不认可", sent["conventions"]["agreement"]["reject"])
        self.assertEqual(
            sent["conventions"]["restatement_phrases"], ["我这样理解", "I read this as"]
        )
        self.assertNotIn("answered_question", sent["context"])

    def test_previous_agent_message_holds_the_agent_text_before_the_message(self):
        self.write_transcript(
            [
                questions.assistant("a-1", questions.text("First turn.")),
                user("Keep the public API unchanged.", "u-1"),
                {
                    "type": "assistant",
                    "uuid": "a-2",
                    "sessionId": SESSION,
                    "timestamp": "2031-01-02T03:04:06.000Z",
                    "message": {
                        "role": "assistant",
                        "model": "m",
                        "content": [{"type": "text", "text": "Second turn."}],
                    },
                },
                user("Second message.", "u-2"),
            ]
        )
        self.run_hook("Stop")
        sent = self.last_input()
        self.assertEqual(sent["message"]["text"], "Second message.")
        self.assertEqual(sent["context"]["previous_agent_message"], "Second turn.")

    def test_a_control_reply_is_judged_with_its_question(self):
        wrap = questions.tool(
            "mcp__ccd_turn__wrap_up",
            {"recap": "Done.", "ask": "Publish the draft?", "actions": [{"label": "Yes, publish"}]},
            tool_id="toolu_9",
        )
        self.write_transcript(
            [
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-2", wrap),
                {
                    "type": "user",
                    "uuid": "r-1",
                    "sessionId": SESSION,
                    "timestamp": "2031-01-02T03:04:06.000Z",
                    "message": {
                        "role": "user",
                        "content": [
                            {"type": "tool_result", "tool_use_id": "toolu_9", "content": "shown"}
                        ],
                    },
                },
                user("Yes, publish", "u-3"),
            ]
        )
        self.run_hook("Stop")
        sent = self.last_input()
        self.assertEqual(sent["message"]["text"], "Yes, publish")
        self.assertEqual(sent["message"]["origin_class"], "control_reply")
        self.assertEqual(sent["message"]["question"], "Publish the draft?")
        self.assertEqual(sent["context"]["answered_question"], "Publish the draft?")
        self.assertEqual(sent["context"]["previous_agent_message"], "Publish the draft?")

    def test_last_restated_names_the_last_marked_restatement(self):
        self.write_transcript(
            [
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-1", questions.text("我这样理解：接口不变。[D-1 v1]")),
                user("Yes", "u-2"),
            ]
        )
        self.run_hook("Stop")
        sent = self.last_input()
        self.assertEqual(sent["record"]["last_restated"]["entry"], "D-1")
        self.assertEqual(sent["record"]["last_restated"]["version"], 1)
        self.assertEqual(sent["record"]["last_restated"]["messages_ago"], 0)

    def test_an_agreement_answer_not_on_the_record_becomes_an_abstention(self):
        self.mode("confirm")
        self.write_transcript(
            [
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-1", questions.text("我这样理解：接口不变。[D-1 v1]")),
                user("Sounds right", "u-2"),
            ]
        )
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("agree", answer["abstain_reason"])

    def test_an_agreement_answer_without_a_restatement_becomes_an_abstention(self):
        self.mode("confirm")
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("restatement", answer["abstain_reason"])

    def test_a_confirm_that_the_agree_list_holds_is_kept(self):
        self.mode("confirm")
        self.write_transcript(
            [
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-1", questions.text("我这样理解：接口不变。[D-1 v1]")),
                {
                    "type": "assistant",
                    "uuid": "a-2",
                    "sessionId": SESSION,
                    "timestamp": "2031-01-02T03:04:06.000Z",
                    "message": {
                        "role": "assistant",
                        "model": "m",
                        "content": [{"type": "text", "text": "Understood."}],
                    },
                },
                user("同意", "u-3"),
            ]
        )
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "confirm")
        self.assertEqual(answer["target"], {"entry": "D-1", "version": 1})

    def test_no_judge_writes_no_proposals(self):
        self.configure(judge=False)
        self.run_hook("Stop")
        self.assertFalse((self.ledgers / "proposals.jsonl").exists())
        self.assertTrue((self.ledgers / "words.jsonl").exists())

    def test_only_relayed_messages_are_not_judged(self):
        self.write_transcript([user("Forwarded text.", "u-1", origin={"kind": "peer"})])
        self.run_hook("Stop")
        self.assertFalse((self.ledgers / "proposals.jsonl").exists())
        self.assertFalse((self.bin / "last_input.json").exists())

    def test_a_second_stop_for_the_same_message_stores_one_entry(self):
        self.run_hook("Stop")
        self.run_hook("Stop")
        self.assertEqual(len(self.proposals()), 1)

    def test_a_form_reply_uses_the_last_group_not_the_last_item(self):
        # store_words splits a form answer into one Message per sub-question, all sharing the same
        # message_id and timestamp. The sidecar should receive the last sub-question's Message;
        # the proposal entry must name that sub-question, not an earlier one.
        ask = questions.tool(
            "AskUserQuestion",
            {
                "questions": [
                    {"question": "First question?"},
                    {"question": "Second question?"},
                ]
            },
            tool_id="toolu_form",
        )
        self.write_transcript(
            [
                user("Keep the public API unchanged.", "u-1"),
                questions.assistant("a-2", ask),
                {
                    "type": "user",
                    "uuid": "r-2",
                    "sessionId": SESSION,
                    "timestamp": "2031-01-02T03:04:06.000Z",
                    "message": {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": "toolu_form",
                                "content": "shown",
                            }
                        ],
                    },
                    "toolUseResult": {
                        "answers": {
                            "First question?": "Answer one",
                            "Second question?": "Answer two",
                        }
                    },
                },
            ]
        )
        self.run_hook("Stop")
        sent = self.last_input()
        # The last group by (message_id, timestamp, source) is taken; both sub-questions share
        # the same group, so the last item in that group carries "Second question?".
        self.assertEqual(sent["message"]["question"], "Second question?")
        self.assertEqual(sent["message"]["text"], "Answer two")

    def test_the_previous_message_of_a_missing_transcript_is_none(self):
        from symphron.extraction import claude_code_previous_message

        self.assertIsNone(
            claude_code_previous_message(self.transcript.with_name("gone"), "u-1", 4000)
        )

    def test_a_missing_command_is_an_abstention(self):
        self.stub.unlink()
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("command", answer["abstain_reason"])
        status = json.loads((self.ledgers / "status" / f"{SESSION}.json").read_text())
        self.assertEqual(status["state"], "done")

    def test_a_failing_sidecar_is_an_abstention(self):
        self.mode("fail")
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("exit", answer["abstain_reason"])

    def test_output_outside_the_contract_is_an_abstention(self):
        self.mode("noise")
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("JSON", answer["abstain_reason"])

    def test_a_slow_sidecar_is_stopped_and_recorded_as_an_abstention(self):
        self.mode("sleep")
        (self.home / "config.toml").write_text(
            (self.home / "config.toml")
            .read_text()
            .replace("timeout_seconds = 2", "timeout_seconds = 0.5"),
            encoding="utf-8",
        )
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("deadline", answer["abstain_reason"])

    def test_a_slow_sidecar_takes_every_process_it_started_with_it(self):
        import signal
        import time

        self.mode("child")
        (self.home / "config.toml").write_text(
            (self.home / "config.toml")
            .read_text()
            .replace("timeout_seconds = 2", "timeout_seconds = 1.0"),
            encoding="utf-8",
        )
        self.run_hook("Stop")
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("deadline", answer["abstain_reason"])
        pid = int((self.bin / "child.pid").read_text())
        deadline = time.monotonic() + 5
        while True:
            try:
                os.kill(pid, signal.SIGKILL if time.monotonic() >= deadline else 0)
            except ProcessLookupError:
                break
            if time.monotonic() >= deadline:
                self.fail(f"the sidecar's child process {pid} still runs after the deadline")
            time.sleep(0.05)

    def test_a_malformed_judge_table_keeps_the_update_and_records_the_fault(self):
        (self.home / "config.toml").write_text(
            (self.home / "config.toml").read_text().replace('command = "', "command = 5\n# "),
            encoding="utf-8",
        )
        self.run_hook("Stop")
        self.assertEqual(
            [w["text"] for w in entries(self.ledgers / "words.jsonl")],
            ["Keep the public API unchanged."],
        )
        answer = self.proposals()[-1]["answer"]
        self.assertEqual(answer["kind"], "ambiguous")
        self.assertIn("judge", answer["abstain_reason"].lower())


class ProposalListing(JudgeCase):
    def listing(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = main(["proposals", *argv])
        return code, out.getvalue(), err.getvalue()

    def test_cards_abstentions_and_the_unrelated_count(self):
        self.run_hook("Stop")
        code, out, _ = self.listing()
        self.assertEqual(code, 0)
        self.assertIn("Keep the public API unchanged.", out)
        self.assertIn("constraint", out)
        self.assertIn("The public API stays unchanged.", out)
        self.assertIn("0.8", out)
        self.assertIn("unrelated: 0", out)

    def test_an_abstention_is_a_line_with_its_reason(self):
        self.stub.unlink()
        self.run_hook("Stop")
        code, out, _ = self.listing()
        self.assertEqual(code, 0)
        self.assertIn("abstain", out.lower())

    def test_an_unrelated_answer_is_counted(self):
        self.stub.write_text(
            f"#!{sys.executable}\nimport json, sys\njson.load(sys.stdin)\n"
            'print(json.dumps({"kind":"unrelated","target":None,"reading":None,'
            '"language":"en","confidence":0.9,"evidence_span":"","abstain_reason":None}))\n',
            encoding="utf-8",
        )
        self.run_hook("Stop")
        code, out, _ = self.listing()
        self.assertEqual(code, 0)
        self.assertIn("unrelated: 1", out)

    def test_record_and_limit(self):
        self.run_hook("Stop")
        code, out, _ = self.listing("--record", "invented", "--limit", "0")
        self.assertEqual(code, 0)
        self.assertEqual(out, "unrelated: 0\n")
        code, _out, err = self.listing("--record", "missing")
        self.assertNotEqual(code, 0)
        self.assertIn("missing", err)

    def test_no_proposals_yet(self):
        code, out, _ = self.listing()
        self.assertEqual(code, 0)
        self.assertIn("no proposal", out.lower())


if __name__ == "__main__":
    unittest.main()
