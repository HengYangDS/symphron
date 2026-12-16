"""A Claude Code record whose last line is rewritten in place at the same length is read again."""

import json

import test_extract_claude_code as claude_code
import test_hook

from symphron.record import entries


class LastLine(test_hook.HookCase):
    def test_a_last_line_rewritten_in_place_at_the_same_length_is_read_again(self):
        self.run_hook("Stop")
        words = self.ledgers / "words.jsonl"
        self.assertEqual([w["text"] for w in entries(words)], ["Keep the public API unchanged."])
        line = self.transcript.read_text(encoding="utf-8").rstrip("\n")
        replacement = None
        for size in range(1, 200):
            candidate = claude_code.user(
                "new " + "x" * size, "u-2", origin={"kind": "human"}, promptSource="typed"
            )
            if len(json.dumps(candidate)) == len(line):
                replacement = candidate
                break
        if replacement is None:
            self.fail("no same-length replacement was built")
        self.transcript.write_text(json.dumps(replacement) + "\n", encoding="utf-8")
        self.assertEqual(self.transcript.stat().st_size, len(line) + 1)
        self.run_hook("Stop")
        self.assertEqual(self.status()["state"], "done")
        self.assertEqual(
            [w["text"] for w in entries(words)],
            ["Keep the public API unchanged.", replacement["message"]["content"]],
        )
