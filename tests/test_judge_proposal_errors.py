"""A proposal entry that cannot be stored, and a message that already has one; on invented records
only, with a stub sidecar beside the test's files."""

import fcntl
import hashlib
import json
import os
import time
from pathlib import Path
from unittest import mock

import test_judge_proposals as judge_tests

from symphron.delivery import hook as hook_module
from symphron.delivery import judge as judge_module
from symphron.delivery import session_state
from symphron.extraction import Message
from symphron.record import append, entries, store_words, word_key
from symphron.record import record as record_module

SESSION = judge_tests.SESSION


class ProposalErrors(judge_tests.JudgeCase):
    def test_a_proposal_that_cannot_be_stored_is_named_by_the_next_projection(self):
        ledger = self.ledgers / "proposals.jsonl"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        holder = os.open(ledger, os.O_WRONLY | os.O_CREAT, 0o600)
        rules = record_module.conventions()
        impatient = rules | {"ledger": rules["ledger"] | {"lock_wait_seconds": 0.05}}
        try:
            fcntl.flock(holder, fcntl.LOCK_EX)
            with mock.patch.object(record_module, "conventions", return_value=impatient):
                self.assertIsNone(self.run_hook("Stop"))
        finally:
            os.close(holder)
        status = json.loads((self.ledgers / "status" / f"{SESSION}.json").read_text())
        self.assertEqual(status["state"], "done")
        self.assertIn("LedgerBusy", status["proposal_error"])
        self.assertEqual(
            [w["text"] for w in entries(self.ledgers / "words.jsonl")],
            ["Keep the public API unchanged."],
        )
        context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("The judge's proposal for the last message was not stored", context)
        self.assertIn("LedgerBusy", context)

    def test_the_status_is_written_once_with_the_outcome_and_the_failure(self):
        ledger = self.ledgers / "proposals.jsonl"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        holder = os.open(ledger, os.O_WRONLY | os.O_CREAT, 0o600)
        rules = record_module.conventions()
        impatient = rules | {"ledger": rules["ledger"] | {"lock_wait_seconds": 0.05}}
        status = (self.ledgers / "status" / f"{SESSION}.json").resolve()
        written = []
        replace = os.replace

        def recorded(source, target, *args, **kwargs):
            if Path(target).resolve() == status:
                written.append(json.loads(Path(source).read_text(encoding="utf-8")))
            return replace(source, target, *args, **kwargs)

        try:
            fcntl.flock(holder, fcntl.LOCK_EX)
            with (
                mock.patch.object(record_module, "conventions", return_value=impatient),
                mock.patch.object(os, "replace", side_effect=recorded),
            ):
                self.run_hook("Stop")
        finally:
            os.close(holder)
        self.assertEqual([w["state"] for w in written], ["running", "done"])
        self.assertIn("LedgerBusy", written[-1]["proposal_error"])

    def test_a_judge_that_raises_leaves_the_update_done(self):
        failing = mock.patch.object(hook_module, "propose", side_effect=TypeError("bad answer"))
        with failing:
            self.assertIsNone(self.run_hook("Stop"))
        status = json.loads((self.ledgers / "status" / f"{SESSION}.json").read_text())
        self.assertEqual(status["state"], "done")
        self.assertIn("behind", status)
        self.assertIn("TypeError", status["proposal_error"])

    def test_a_message_that_already_has_a_proposal_is_not_a_failure(self):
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
        store_words(self.ledgers / "words.jsonl", [message])
        record = {"name": "invented", "ledgers": self.ledgers}
        deadline = time.monotonic() + 10
        first = judge_module.propose(
            self.home, record, SESSION, self.transcript, deadline, "2031-01-02T00:00:00Z"
        )
        second = judge_module.propose(
            self.home, record, SESSION, self.transcript, deadline, "2031-01-02T00:00:01Z"
        )
        self.assertEqual((first, second), (None, None))
        self.assertEqual(len(self.proposals()), 1)
        calls = (self.bin / "calls").read_text(encoding="utf-8").count("call")
        self.assertEqual(calls, 1)

    def test_a_failed_proposal_is_stated_when_the_update_failed_too(self):
        status = self.ledgers / "status" / f"{SESSION}.json"
        status.parent.mkdir(parents=True, exist_ok=True)
        status.write_text(
            json.dumps(
                {
                    "state": "failed",
                    "failed_at": "2031-01-02T00:00:00Z",
                    "error": "another record cannot be read",
                    "proposal_error": "LedgerBusy: the ledger is locked",
                }
            ),
            encoding="utf-8",
        )
        line = session_state.status_line({"ledgers": self.ledgers}, SESSION)
        self.assertIn("Ledger update failed", line)
        self.assertIn("The judge's proposal for the last message was not stored", line)
        self.assertIn("LedgerBusy", line)

    def test_a_stored_word_that_lacks_a_judge_field_is_a_failure_not_a_crash(self):
        text = "Keep the public API unchanged."
        word = {
            "kind": "words",
            "agent": "claude-code",
            "session": SESSION,
            "message_id": "u-1",
            "timestamp": "2031-01-02T03:04:05.000Z",
            "source": "own",
            "text": text,
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "redacted": 0,
        }
        append(self.ledgers / "words.jsonl", [word], key=word_key)
        record = {"name": "invented", "ledgers": self.ledgers}
        failure = judge_module.propose(
            self.home,
            record,
            SESSION,
            self.transcript,
            time.monotonic() + 10,
            "2031-01-02T00:00:00Z",
        )
        self.assertIsInstance(failure, str)
        self.assertIn("lacks evidence", failure)
        self.assertFalse((self.ledgers / "proposals.jsonl").exists())

    def test_a_turn_end_whose_status_cannot_be_written_does_not_fail(self):
        self.ledgers.mkdir(parents=True, exist_ok=True)
        (self.ledgers / "status").write_text("not a folder", encoding="utf-8")
        self.assertIsNone(self.run_hook("Stop"))
