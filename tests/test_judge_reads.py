"""A judged Claude Code turn end reads the words and question ledgers once each, and an empty
snapshot is trusted rather than read again."""

from pathlib import Path
from unittest import mock

import test_judge_proposals as judge_tests

from symphron import record as record_package
from symphron.delivery import Ledgers, last_restated
from symphron.record import record as record_module


class LedgerReads(judge_tests.JudgeCase):
    def restated_turn(self):
        self.write_transcript(
            [
                judge_tests.user("Keep the public API unchanged.", "u-1"),
                judge_tests.questions.assistant(
                    "a-1", judge_tests.questions.text("我这样理解：接口不变。[D-1 v1]")
                ),
                judge_tests.user("Yes", "u-2"),
            ]
        )

    def test_a_judged_turn_end_reads_each_ledger_once(self):
        self.restated_turn()
        original = record_module.committed_entries
        reads = {"words.jsonl": 0, "questions.jsonl": 0}

        def counted(path, *args, **kwargs):
            name = Path(path).name
            if name in reads:
                reads[name] += 1
            return original(path, *args, **kwargs)

        with (
            mock.patch.object(record_module, "committed_entries", side_effect=counted),
            mock.patch.object(record_package, "committed_entries", side_effect=counted),
        ):
            self.run_hook("Stop")
        sent = self.last_input()
        self.assertEqual(sent["record"]["last_restated"]["entry"], "D-1")
        self.assertEqual(reads, {"words.jsonl": 1, "questions.jsonl": 1})

    def test_an_empty_snapshot_is_trusted_and_the_ledger_is_not_read_again(self):
        self.restated_turn()
        self.run_hook("Stop")
        message = judge_tests.Message(
            "own",
            "Yes",
            "0" * 64,
            "claude-code",
            judge_tests.SESSION,
            "u-2",
            "2031-01-02T03:04:05.000Z",
            "typed",
        )
        self.assertIsNotNone(last_restated(self.ledgers, judge_tests.SESSION, message))
        self.assertIsNone(
            last_restated(self.ledgers, judge_tests.SESSION, message, Ledgers((), ()))
        )

    def test_a_form_answer_counts_once_in_messages_ago(self):
        from symphron.extraction import Message
        from symphron.record import append

        append(
            self.ledgers / "questions.jsonl",
            [
                {
                    "kind": "restatement",
                    "agent": "claude-code",
                    "session": judge_tests.SESSION,
                    "message_id": "rec-r1",
                    "timestamp": "2031-01-02T03:00:00.000Z",
                    "position": 0,
                    "text": "我这样理解：接口不变。[D-1 v1]",
                    "entry": "D-1",
                    "version": 1,
                }
            ],
        )
        append(
            self.ledgers / "words.jsonl",
            [
                {
                    "kind": "words",
                    "agent": "claude-code",
                    "session": judge_tests.SESSION,
                    "message_id": "rec-f",
                    "timestamp": "2031-01-02T03:01:00.000Z",
                    "source": "control",
                    "control": "AskUserQuestion",
                    "question": f"Question {index}?",
                    "index": index,
                    "text": f"Answer {index}",
                    "sha256": "0" * 64,
                    "redacted": 0,
                }
                for index in range(2)
            ],
        )
        message = Message(
            "own",
            "Yes",
            "0" * 64,
            "claude-code",
            judge_tests.SESSION,
            "u-2",
            "2031-01-02T03:02:00.000Z",
            "typed",
        )
        found = last_restated(self.ledgers, judge_tests.SESSION, message)
        self.assertEqual(found["messages_ago"], 1)
