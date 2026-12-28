"""Regression tests for the fifth audit's screen, command line and view findings."""

import io
import json
import logging
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from symphron.record import (
    BodyFault,
    ItemFault,
    LedgerBusy,
    Ledgers,
    adopt,
    append,
    destination_command,
    item_write,
    paths,
    registry,
    view,
    word_key,
)
from symphron.screen import Result, display_width, logs, wrap


class LayoutAndLogs(unittest.TestCase):
    def test_wrap_with_a_tab_terminates_and_keeps_its_text(self):
        lines = wrap("a漢漢漢 \tx", 2)
        self.assertEqual(lines[0], "a")
        self.assertEqual(lines[-1], "x")

    def test_zero_width_joiner_counts_the_joined_character_as_no_width(self):
        self.assertEqual(display_width("👩\u200d💻"), 2)
        self.assertEqual(display_width("\ufe0f"), 0)

    def test_a_human_log_record_stays_on_one_line(self):
        record = logging.LogRecord("symphron", logging.INFO, __file__, 1, "a\nb", (), None)
        record.note = "x\ny"
        line = logs._Formatter(True).format(record)
        self.assertNotIn("\n", line)
        self.assertIn("a\\nb", line)

    def test_a_refused_result_with_a_reserved_key_is_refused_by_the_document(self):
        from symphron.screen import Problem, document

        refused = Result(
            command="x",
            state="refused",
            problem=Problem(title="t", evidence="e", impact="i", fix="f"),
            exit_code=1,
            keys=(("ok", True),),
        )
        with self.assertRaises(ValueError):
            document(refused)


class StampsAndView(unittest.TestCase):
    def test_an_extreme_stamp_stays_as_stored(self):
        self.assertEqual(paths.local_stamp("9999-12-31T23:59:59Z"), "9999-12-31T23:59:59Z")

    def test_a_non_padded_stamp_is_not_converted(self):
        self.assertEqual(registry.local_time("2031-1-2T3:4:5Z"), "2031-1-2T3:4:5Z")

    def test_colon_fields_read_full_width_parentheses_and_colon(self):
        text = (
            "### G-1 · goal · active\n\n- Words: 「keep」.\n- Reading（inference）：keep it\n"
            "- Carrier: notes.md\n"
        )
        item = view.parse_body(text)[0]
        self.assertEqual(item.reading, "keep it")
        self.assertEqual(item.fields["Carrier"], "notes.md")

    def test_a_bold_looking_label_does_not_read_back(self):
        self.assertFalse(view.label_reads_back("**Note**"))

    def test_a_field_label_or_value_with_a_nul_is_refused(self):
        with self.assertRaises(ItemFault):
            item_write.parse_fields(["Plan=a\x00b.md"])
        with self.assertRaises(ItemFault):
            item_write.parse_fields(["Plan\x00x=value"])

    def test_a_continuation_line_of_an_ordinary_field_is_kept(self):
        text = "### T-1 · task · active\n\n- Words: 「w」.\n- Carrier: a long note\n  that wraps\n"
        self.assertEqual(view.parse_body(text)[0].fields["Carrier"], "a long note that wraps")

    def test_a_field_does_not_continue_into_a_markdown_block_start(self):
        for block in ("# Section", "> quote", "| a | b |", "---", "***"):
            with self.subTest(block=block):
                text = f"### T-1 · task · active\n\n- Words: 「w」.\n{block}\n"
                self.assertEqual(view.parse_body(text)[0].fields["Words"], "「w」.")

    def test_a_full_width_colon_in_a_label_does_not_read_back(self):
        self.assertFalse(view.label_reads_back("a：b"))
        with self.assertRaises(ItemFault):
            item_write.parse_fields(["a：b=v"])

    def test_a_body_with_a_nul_is_refused(self):
        text = "### T-1 · task · active\n\n- Words: 「w」.\n- Plan: foo\x00.md\n"
        with self.assertRaises(BodyFault):
            view.parse_body(text)

    def test_sentence_ends_at_an_exclamation_and_keeps_the_cut_marker(self):
        self.assertEqual(view._sentence("先这样！后面的说明。", 50), "先这样！ […]")
        self.assertLessEqual(len(view._sentence("a" * 109 + ". Later.", 110)), 110)

    def test_prompt_paths_split_on_punctuation_and_markdown(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            found = view._prompt_paths("see src/a.py,src/b.py and [x](src/c.py)", root)
            names = {path.name for path in found}
            self.assertIn("a.py", names)
            self.assertIn("b.py", names)
            self.assertIn("c.py", names)

    def test_read_record_treats_an_unavailable_home_as_no_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            body = root / "record.md"
            body.write_text("### G-1 · goal · active\n\n- Words: 「w」.\n", encoding="utf-8")
            ledgers = Ledgers(root / "ledgers")
            adopt(ledgers, body, "2026-12-19T08:00:00Z")
            read = view.read_record(body, ledgers, cwd="~nosuchuser", prompt="")
            self.assertEqual(read.shown[0].id, "G-1")


class DestinationOrder(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        self.home = root / "symphron"
        self.home.mkdir()
        self.records = []
        for name in ("one", "two"):
            body = root / f"{name}.md"
            body.write_text("### G-1 · goal · active\n\n- Words: 「w」.\n", encoding="utf-8")
            inside = root / name
            inside.mkdir()
            ledgers = Ledgers(self.home / "records" / name)
            adopt(ledgers, body, "2026-12-19T08:00:00Z")
            self.records.append((name, body, inside, ledgers))
        lines = []
        for name, body, inside, _ in self.records:
            lines.append(
                f'[[record]]\nname = "{name}"\nbody = "{body}"\nscope = ["{inside}"]\n'
                f'until = "2099-12-31"\n'
            )
        (self.home / "config.toml").write_text("\n".join(lines), encoding="utf-8")

    def add(self, index, mid, timestamp):
        _, _, _, ledgers = self.records[index]
        append(
            ledgers / "words.jsonl",
            [
                {
                    "kind": "words",
                    "message_id": mid,
                    "sha256": f"h-{mid}",
                    "text": f"text {mid}",
                    "agent": "codex",
                    "session": "s-1",
                    "timestamp": timestamp,
                    "source": "own",
                }
            ],
            key=word_key,
        )

    def test_list_orders_across_records_before_limit_and_catches_busy(self):
        self.add(0, "late", "2026-12-20T09:00:00.000Z")
        self.add(1, "early", "2026-12-01T08:00:00.000Z")
        out = io.StringIO()
        code = destination_command(["list", "--limit", "1", "--json"], self.home, out=out)
        self.assertEqual(code, 0)
        data = json.loads(out.getvalue())
        self.assertEqual([m["message_id"] for m in data["messages"]], ["early"])
        with mock.patch(
            "symphron.record.destination_cli.set_destination", side_effect=LedgerBusy("busy")
        ):
            out = io.StringIO()
            code = destination_command(
                [
                    "set",
                    "--record",
                    "one",
                    "--message",
                    "late",
                    "--none",
                    "acknowledgement",
                    "--agent",
                    "a",
                    "--session",
                    "s",
                    "--json",
                ],
                self.home,
                out=out,
            )
        self.assertEqual(code, 1)
        self.assertIn("busy", out.getvalue())


if __name__ == "__main__":
    unittest.main()
