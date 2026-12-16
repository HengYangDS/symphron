"""A judged Claude Code turn end reads the words and question ledgers once each, and a store that
fails leaves the judge to read that ledger itself."""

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
