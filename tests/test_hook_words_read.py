"""One prompt projection reads the words ledger once through the hook."""

from pathlib import Path
from unittest import mock

import test_hook

from symphron.record import record as record_module


class WordsRead(test_hook.HookCase):
    def test_a_prompt_reads_the_words_ledger_once(self):
        self.run_hook("Stop")
        words = (self.ledgers / "words.jsonl").resolve()
        original = record_module.committed_entries
        read = []

        def counted(path, *args, **kwargs):
            if Path(path).resolve() == words:
                read.append(path)
            return original(path, *args, **kwargs)

        with mock.patch.object(record_module, "committed_entries", side_effect=counted):
            output = self.run_hook("UserPromptSubmit")
        self.assertEqual(len(read), 1)
        self.assertIn("Ledgers updated", output["hookSpecificOutput"]["additionalContext"])
