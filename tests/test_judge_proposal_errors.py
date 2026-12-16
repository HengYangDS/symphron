"""A proposal entry that cannot be stored, and a message that already has one; on invented records
only, with a stub sidecar beside the test's files."""

import fcntl
import hashlib
import json
import os
import time
from unittest import mock

import test_judge_proposals as judge_tests

from symphron.delivery import judge as judge_module
from symphron.extraction import Message
from symphron.record import entries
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
        record = {"name": "invented", "ledgers": self.ledgers}
        deadline = time.monotonic() + 10
        first = judge_module.propose(
            self.home,
            record,
            SESSION,
            [message],
            self.transcript,
            deadline,
            "2031-01-02T00:00:00Z",
        )
        second = judge_module.propose(
            self.home,
            record,
            SESSION,
            [message],
            self.transcript,
            deadline,
            "2031-01-02T00:00:01Z",
        )
        self.assertEqual((first, second), (None, None))
        self.assertEqual(len(self.proposals()), 1)
