"""The previous agent turn handed to the judge, read from the end of a Claude Code transcript, on
invented records only: the read must find the same turn a read from the start would, while reading
only the part of the file after that turn."""

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from test_extract_claude_code import user
from test_questions import assistant, text, tool

from symphron.extraction import claude_code_previous_message, context

BLOCK = 4096


class Counting:
    """A binary file that counts the bytes read through it, however it is read."""

    def __init__(self, handle):
        self.handle, self.read_bytes = handle, 0

    def read(self, size=-1):
        data = self.handle.read(size)
        self.read_bytes += len(data)
        return data

    def __iter__(self):
        for line in self.handle:
            self.read_bytes += len(line)
            yield line

    def __getattr__(self, name):
        return getattr(self.handle, name)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.handle.close()


class PreviousTurnFromTheEnd(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.transcript = Path(self.folder.name) / "session.jsonl"
        self.opened = []

    def tearDown(self):
        self.folder.cleanup()

    def write(self, records, filler=0):
        """The records, after `filler` earlier turns that the read must not need."""
        earlier = []
        for n in range(filler):
            earlier.append(assistant(f"f-{n}", text(f"Earlier turn {n}. " + "x" * 400)))
            earlier.append(user(f"Earlier message {n}.", f"fu-{n}"))
        lines = [json.dumps(r, ensure_ascii=False) for r in earlier + records]
        self.transcript.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def previous(self, message_id, limit=4000, deadline=None):
        def counting_open(path, mode="r", *args, **kwargs):
            handle = Counting(open(path, mode, *args, **kwargs))  # noqa: SIM115 - the code under test closes it
            self.opened.append(handle)
            return handle

        with (
            mock.patch.object(context, "BLOCK", BLOCK),
            mock.patch.object(context, "open", counting_open, create=True),
        ):
            if deadline is None:
                return claude_code_previous_message(self.transcript, message_id, limit)
            return claude_code_previous_message(self.transcript, message_id, limit, deadline)

    def test_only_the_end_of_a_long_transcript_is_read(self):
        self.write(
            [
                assistant("a-last", text("Last turn.")),
                user("The newest message.", "u-last"),
            ],
            filler=1000,
        )
        self.assertEqual(self.previous("u-last"), "Last turn.")
        size = self.transcript.stat().st_size
        self.assertGreater(size, 100 * BLOCK)
        self.assertLessEqual(sum(h.read_bytes for h in self.opened), 2 * BLOCK)

    def test_a_turn_longer_than_a_block_is_read_whole(self):
        long = "y" * (3 * BLOCK)
        self.write(
            [
                assistant("a-long", text(long + " end.")),
                user("After the long turn.", "u-1"),
            ],
            filler=50,
        )
        self.assertEqual(self.previous("u-1", limit=10 * BLOCK), long + " end.")

    def test_messages_and_hidden_turns_between_are_passed_over(self):
        self.write(
            [
                assistant("a-1", text("The turn that counts.")),
                user("An earlier message.", "u-0"),
                assistant("a-side", text("A side chain."), isSidechain=True),
                assistant("a-empty", tool("Read", {"file_path": "invented.txt"})),
                user("The message.", "u-1"),
            ],
            filler=50,
        )
        self.assertEqual(self.previous("u-1"), "The turn that counts.")

    def test_a_question_asked_by_a_control_call_is_the_previous_turn(self):
        self.write(
            [
                assistant("a-1", text("Not this one.")),
                assistant(
                    "a-2",
                    tool("AskUserQuestion", {"questions": [{"question": "Which one?"}]}),
                ),
                user("The first.", "u-1"),
            ]
        )
        self.assertEqual(self.previous("u-1"), "Which one?")

    def test_a_message_not_in_the_transcript_has_no_previous_turn(self):
        self.write([assistant("a-1", text("A turn.")), user("A message.", "u-1")], filler=5)
        self.assertIsNone(self.previous("u-absent"))

    def test_a_message_before_any_agent_turn_has_no_previous_turn(self):
        self.write([user("The first message.", "u-1"), assistant("a-1", text("A reply."))])
        self.assertIsNone(self.previous("u-1"))

    def test_the_turn_is_cut_to_the_limit(self):
        self.write([assistant("a-1", text("abcdefghij")), user("A message.", "u-1")])
        self.assertEqual(self.previous("u-1", limit=4), "abcd")

    def test_a_last_line_without_a_newline_is_read(self):
        self.write([assistant("a-1", text("A turn."))])
        with self.transcript.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(user("No newline after me.", "u-1")))
        self.assertEqual(self.previous("u-1"), "A turn.")

    def write_lines(self, lines, newline=b"\n"):
        """Raw lines, records given as dicts and anything else as the bytes written."""
        raw = [
            json.dumps(line, ensure_ascii=False).encode() if isinstance(line, dict) else line
            for line in lines
        ]
        self.transcript.write_bytes(newline.join(raw) + newline)

    def test_blank_unreadable_and_non_object_lines_are_passed_over(self):
        self.write_lines(
            [
                assistant("a-1", text("The turn.")),
                b"",
                b"   ",
                b"not json",
                b"[1, 2]",
                user("The message.", "u-1"),
            ]
        )
        self.assertEqual(self.previous("u-1"), "The turn.")

    def test_api_errors_and_synthetic_turns_are_not_shown(self):
        synthetic = assistant("a-syn", text("Written by the client."))
        synthetic["message"]["model"] = "<synthetic>"
        self.write(
            [
                assistant("a-1", text("Shown.")),
                assistant("a-err", text("An error."), isApiErrorMessage=True),
                synthetic,
                user("The message.", "u-1"),
            ]
        )
        self.assertEqual(self.previous("u-1"), "Shown.")

    def test_a_question_asked_by_a_buttons_control_is_the_previous_turn(self):
        asked = {"ask": "Ship it?", "actions": [{"label": "Yes"}, {"label": "Not yet"}]}
        self.write(
            [
                assistant("a-1", text("Not this one.")),
                assistant("a-2", tool("mcp__ccd_turn__wrap_up", asked)),
                user("Yes", "u-1"),
            ]
        )
        self.assertEqual(self.previous("u-1"), "Ship it?")

    def test_crlf_line_endings_are_read(self):
        self.write_lines(
            [assistant("a-1", text("A turn.")), user("A message.", "u-1")], newline=b"\r\n"
        )
        self.assertEqual(self.previous("u-1"), "A turn.")

    def test_an_empty_transcript_has_no_previous_turn(self):
        self.transcript.write_bytes(b"")
        self.assertIsNone(self.previous("u-1"))

    def test_a_character_split_across_blocks_is_read_whole(self):
        turn = "€" * BLOCK  # three bytes each, so block boundaries fall inside characters
        self.write([assistant("a-1", text(turn)), user("A message.", "u-1")], filler=5)
        self.assertEqual(self.previous("u-1", limit=2 * BLOCK), turn)

    def test_the_nearest_of_two_equal_message_ids_is_taken(self):
        self.write(
            [
                assistant("a-1", text("First turn.")),
                user("A message.", "u-dup"),
                assistant("a-2", text("Second turn.")),
                user("A message.", "u-dup"),
            ]
        )
        self.assertEqual(self.previous("u-dup"), "Second turn.")

    def test_a_message_stored_from_an_attachment_record_finds_the_turn_before_it(self):
        queued = {
            "type": "attachment",
            "uuid": "u-queued",
            "sessionId": "s",
            "timestamp": "2031-01-02T03:04:06.000Z",
            "attachment": {
                "type": "queued_command",
                "prompt": "No, stop and use the old API.",
                "origin": {"kind": "human"},
            },
        }
        self.write([assistant("a-1", text("Using the new API.")), queued])
        self.assertEqual(self.previous("u-queued"), "Using the new API.")

    def test_a_deadline_already_passed_reads_nothing(self):
        self.write([assistant("a-1", text("A turn.")), user("A message.", "u-1")])
        self.assertIsNone(self.previous("u-1", deadline=time.monotonic() - 1))
        self.assertEqual(sum(handle.read_bytes for handle in self.opened), 0)

    def test_a_deadline_passing_during_the_scan_stops_it_without_context(self):
        self.write([assistant("a-1", text("A turn. " + "x" * 5000)), user("A message.", "u-1")])
        moments = iter([0.0, 100.0, *([100.0] * 100)])
        with mock.patch.object(context.time, "monotonic", side_effect=lambda: next(moments)):
            result = self.previous("u-1", deadline=50.0)
        self.assertIsNone(result)
        self.assertLessEqual(sum(handle.read_bytes for handle in self.opened), BLOCK)


if __name__ == "__main__":
    unittest.main()
