"""Cases from independent reviews of reading a record body and projecting it: the projection
after it was carried onto the released base (2026-12-08), the projection review (2026-11-21) and
the bold field form (review 9); on invented bodies and ledgers only."""

import tempfile
import unittest
from pathlib import Path

from test_state import Ledgers, at, projected, said, shown

from symphron.record import (
    BodyFault,
    ItemFault,
    StateFault,
    adopt,
    append,
    ledger_path,
    original_path,
    parse_body,
    project,
)


def imported(ledgers, body, content):
    """Write content as the record's body and import it into the items ledger."""
    folder = ledgers.readings.parent
    ledger = ledger_path(folder)
    for path in (
        ledger,
        ledger.with_name(ledger.name + ".head"),
        ledgers.readings,
        ledgers.readings.with_name(ledgers.readings.name + ".head"),
        original_path(folder),
    ):
        if path.exists():
            path.unlink()
    if isinstance(content, bytes):
        body.write_bytes(content)
    else:
        body.write_text(content, encoding="utf-8")
    adopt(folder, body, at(1))


BODY = """# Invented record

## Decisions

### D-1 · decision · active

- Words: 「先不换」 (Bitwarden stays).
- Reading: Bitwarden stays for now.

### T-1 · task · active

- Words: 「finish the thing」.
- Reading: the thing is finished this week.
"""


LONG = "x" * 100  # a reading long enough to outweigh what the header says once one is given up
TELLING = f"""### D-1 · decision · active

- Words: 「keep the password manager as it is」.
- Reading: The manager stays {LONG}.

### T-1 · task · active

- Words: 「finish the thing before the weekend」.
- Reading: The thing is finished {LONG}.
"""


def corrected(ledgers, entry="D-1"):
    """A control answer that corrected version 1 of an entry."""
    question = f"Is this what you meant? [{entry} v1]"
    ledgers.add(
        questions=[shown(question, 2, "rec-q1", entry=entry, version=1, control="AskUserQuestion")],
        words=[
            said(
                "No, other",
                3,
                "rec-a1",
                source="control",
                control="AskUserQuestion",
                question=question,
            )
        ],
    )


class Carry(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.body = Path(self.folder.name) / "record.md"
        imported(self.ledgers, self.body, BODY)
        self.ledgers.add(words=[said("先不换", 0, "rec-0"), said("finish the thing", 0, "rec-1")])

    def tearDown(self):
        self.folder.cleanup()

    def run_projection(self, budget=4000):
        return project(
            self.body,
            self.ledgers.words,
            self.ledgers.questions,
            self.ledgers.readings,
            budget=budget,
        )

    def test_an_item_with_no_words_and_a_corrected_reading_keeps_a_line(self):
        # the words carry no quote and the reading is corrected, so nothing else would show it
        imported(
            self.ledgers,
            self.body,
            "### D-1 · decision · active\n\n- Words: no quote here.\n- Reading: Bitwarden stays.\n",
        )
        self.run_projection()
        corrected(self.ledgers)
        text = self.run_projection().text
        self.assertIn("- D-1 no words recorded", text.splitlines())

    def test_a_byte_order_mark_does_not_drop_the_first_item(self):
        self.body.write_bytes(b"\xef\xbb\xbf" + BODY.encode("utf-8"))
        self.assertEqual(
            [i.id for i in parse_body(self.body.read_bytes().decode("utf-8"))],
            ["D-1", "T-1"],
        )

    def test_a_heading_indented_up_to_three_spaces_is_an_item(self):
        items = parse_body(BODY.replace("### T-1", "   ### T-1"))
        self.assertEqual([i.id for i in items], ["D-1", "T-1"])

    def test_a_heading_inside_a_fenced_block_is_not_an_item(self):
        fenced = BODY + "\n```\n### X-9 · task · active\n\n- Words: 「not an item」.\n```\n"
        self.assertEqual([i.id for i in parse_body(fenced)], ["D-1", "T-1"])

    def test_a_field_continued_on_indented_lines_keeps_its_whole_text(self):
        items = parse_body(
            BODY.replace(
                "「先不换」 (Bitwarden stays).",
                "「先不换」 and\n  「先不换」 (Bitwarden stays).",
            )
        )
        self.assertEqual(items[0].quotes, ["先不换", "先不换"])

    def test_a_shortened_item_counts_only_when_a_reading_line_was_dropped(self):
        # D-1's reading is corrected, so it has none to give up; T-1's does
        imported(self.ledgers, self.body, TELLING)
        self.run_projection()
        corrected(self.ledgers, "D-1")
        full = self.run_projection()
        result = self.run_projection(budget=len(full.text) - 1)
        self.assertEqual(result.shortened, 1)
        self.assertIn(", 1 without its reading.", result.text.splitlines()[0])

    def test_an_item_shortened_and_then_cut_is_counted_as_cut_only(self):
        imported(self.ledgers, self.body, TELLING)
        both = self.run_projection(budget=len(self.run_projection().text) - 130)
        self.assertEqual((both.shortened, both.cut), (2, 0))
        result = self.run_projection(budget=len(both.text) - 1)
        self.assertNotIn("- D-1 ", result.text)
        self.assertEqual((result.shortened, result.cut), (1, 1))  # T-1 without reading, D-1 out

    def test_a_malformed_words_entry_stops_with_a_state_fault(self):
        # a whole line the chain accepts, whose entry lacks the record it was said in
        append(self.ledgers.words, [{"kind": "words", "source": "own", "text": "x"}])
        with self.assertRaises(StateFault):
            self.run_projection()

    def test_cut_order_follows_the_keep_order(self):
        body = (
            f"### G-1 · goal · active\n\n- Words: 「a goal {LONG}」.\n"
            "### C-1 · constraint · active\n\n- Words: 「a constraint」.\n"
            "### T-1 · task · active\n\n- Words: 「a task」.\n"
        )
        imported(self.ledgers, self.body, body)
        self.ledgers.add(
            words=[
                said(f"a goal {LONG}", 0, "r-1"),
                said("a constraint", 0, "r-2"),
                said("a task", 0, "r-3"),
            ]
        )
        full = self.run_projection()
        result = self.run_projection(budget=len(full.text) - 1)
        self.assertEqual(result.cut, 1)
        self.assertEqual(
            result.text,
            projected(
                self.body,
                "2 items, 1 left out",
                "## Constraints",
                "- C-1 「a constraint」",
                "## Tasks",
                "- T-1 「a task」",
            ),
        )

    def test_a_never_cut_item_with_a_reading_is_shortened_not_cut(self):
        body = BODY.replace("### D-1 · decision", "### Q-1 · question").replace(
            "- Reading: Bitwarden", "- Answered by: nobody yet\n- Reading: Bitwarden"
        )
        body = body.replace("「先不换」", "「keep the password manager as it is」")
        imported(self.ledgers, self.body, body)
        result = self.run_projection(budget=200)
        self.assertIn("- Q-1 ", result.text)
        self.assertGreaterEqual(result.shortened, 1)

    def test_a_relation_names_an_identifier_of_several_letters(self):
        items = parse_body(
            BODY.replace(
                "- Reading: the thing",
                "- Relations: serves AB-12.\n- Reading: the thing",
            )
        )
        self.assertEqual(items[1].serves, ["AB-12"])


class TheBoldFieldForm(unittest.TestCase):
    """The bold field form of the pilot list is read like the colon form (review 9)."""

    def test_a_reading_in_the_bold_form(self):
        item = parse_body(
            "### D-1 · decision · active\n\n"
            "- **Reading（inference, likely）** — Keep the old name.\n"
        )[0]
        self.assertEqual(item.reading, "Keep the old name.")

    def test_words_in_the_bold_form(self):
        item = parse_body(
            "### D-1 · decision · active\n\n- **Words** — 「先不换」 and 「先留着」.\n"
        )[0]
        self.assertEqual(item.quotes, ["先不换", "先留着"])

    def test_a_bold_field_given_twice_stops_the_read(self):
        with self.assertRaises(BodyFault):
            parse_body("### D-1 · decision · active\n\n- Reading: One.\n- **Reading** — Two.\n")

    def test_a_bold_field_the_grammar_does_not_know_stops_the_read(self):
        with self.assertRaises(BodyFault):
            parse_body("### D-1 · decision · active\n\n- **Words:** 「先不换」\n")

    def test_a_reading_no_marker_can_name_shows_its_computed_state(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers, body = Ledgers(folder), Path(folder) / "record.md"
            imported(ledgers, body, "### D-79b · decision · active\n\n- Reading: Keep it.\n")
            text = project(body, ledgers.words, ledgers.questions, ledgers.readings).text
        self.assertIn("- D-79b → Keep it.", text)

    def test_a_text_bound_restatement_shows_as_awaiting_answer(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers, body = Ledgers(folder), Path(folder) / "record.md"
            imported(ledgers, body, "### D-1 · decision · active\n\n- Reading: Keep it.\n")
            ledgers.add(questions=[shown("我这样理解：Keep it.", 2, "rec-a1", kind="restatement")])
            text = project(body, ledgers.words, ledgers.questions, ledgers.readings).text
        self.assertIn("- D-1 (awaiting answer) → Keep it.", text)


class SecondReview(unittest.TestCase):
    """Cases from the independent review of the projection, 2026-11-21 06:09."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.body = Path(self.folder.name) / "record.md"

    def tearDown(self):
        self.folder.cleanup()

    def run_projection(self, body, budget=4000):
        imported(self.ledgers, self.body, body)
        return project(
            self.body,
            self.ledgers.words,
            self.ledgers.questions,
            self.ledgers.readings,
            budget=budget,
        )

    def test_a_quote_inside_a_gloss_stays_out_of_basis(self):
        self.ledgers.add(
            words=[
                said("alpha", 0, "rec-1"),
                said("beta", 0, "rec-2", source="relayed"),
            ]
        )
        text = self.run_projection(
            "### D-1 · decision · active\n\n- Words: 「alpha」 (「beta」).\n"
        ).text
        self.assertEqual(
            text,
            projected(
                self.body,
                "1 item",
                "## Decisions",
                "- D-1 「alpha」 unverified 「beta」",
            ),
        )

    def test_a_field_given_twice(self):
        with self.assertRaises(BodyFault):
            parse_body("### D-1 · decision · active\n\n- Reading: Old.\n- Reading: New.\n")

    def test_an_identifier_given_twice(self):
        with self.assertRaises(BodyFault):
            parse_body(
                "### D-1 · decision · active\n\n- Words: 「a」\n\n"
                "### D-1 · decision · active\n\n- Words: 「b」\n"
            )

    def test_an_item_heading_with_a_tab(self):
        with self.assertRaises(BodyFault):
            parse_body(
                "### D-1 · decision · active\n\n- Words: 「a」\n\n###\tD-2 · decision · active\n"
            )

    def test_a_label_without_a_space_after_its_colon(self):
        self.assertEqual(
            parse_body("### D-1 · decision · active\n\n- Reading:Old.\n")[0].reading,
            "Old.",
        )

    def test_an_empty_reading(self):
        with self.assertRaises(BodyFault):
            parse_body("### D-1 · decision · active\n\n- Reading:  \n")

    def test_a_body_that_is_not_text(self):
        with self.assertRaises(ItemFault):
            self.run_projection(b"\xff")

    def test_a_never_cut_item_with_only_a_reading(self):
        result = self.run_projection(
            "### Q-1 · question · active\n\n- Reading: Ready to publish?\n", budget=50
        )
        self.assertIn("Q-1", result.text)
        self.assertTrue(result.exceeded)

    def test_a_reading_cut_to_its_first_sentence_says_so(self):
        text = self.run_projection(
            "### D-1 · decision · active\n\n- Reading: First part. Second part.\n"
        ).text
        self.assertIn("- D-1 → First part. […]", text.splitlines())

    def test_a_chinese_reading_is_cut_at_its_first_full_stop(self):
        text = self.run_projection(
            "### D-1 · decision · active\n\n- Reading: 第一句。第二句。\n"
        ).text
        self.assertIn("- D-1 → 第一句。 […]", text.splitlines())

    def test_a_chinese_reading_with_one_sentence_is_not_marked_cut(self):
        text = self.run_projection(
            "### D-1 · decision · active\n\n- Reading: 可以加新字段。\n"
        ).text
        self.assertIn("- D-1 → 可以加新字段。", text.splitlines())

    def test_a_full_stop_before_a_closing_quote_or_bracket_is_not_a_sentence_end(self):
        for reading in ("他说：“走。”", "（见前条。）"):
            with self.subTest(reading=reading):
                text = self.run_projection(
                    f"### D-1 · decision · active\n\n- Reading: {reading}\n"
                ).text
                self.assertIn(f"- D-1 → {reading}", text.splitlines())

    def test_a_readings_entry_without_its_fields(self):
        imported(self.ledgers, self.body, "### D-1 · decision · active\n\n- Reading: Old.\n")
        append(self.ledgers.readings, [{}])
        with self.assertRaises(StateFault):
            project(
                self.body,
                self.ledgers.words,
                self.ledgers.questions,
                self.ledgers.readings,
            )

    def test_a_body_of_three_thousand_items_is_projected_well_within_the_hook_limit(
        self,
    ):
        import time

        body = "\n".join(
            f"### D-{i} · decision · active\n\n- Words: 「word {i}」.\n- Reading: reading {i}.\n"
            for i in range(3000)
        )
        imported(self.ledgers, self.body, body)
        started = time.monotonic()
        result = project(
            self.body,
            self.ledgers.words,
            self.ledgers.questions,
            self.ledgers.readings,
            budget=4000,
        )
        elapsed = time.monotonic() - started
        self.assertGreater(result.cut, 2000)
        self.assertLessEqual(len(result.text), 4000)
        self.assertLess(elapsed, 1.0, f"projecting 3000 items took {elapsed:.2f} s")

    def test_a_cuttable_body_of_nine_thousand_items_is_projected_within_the_bound(self):
        import time

        body = "\n".join(
            f"### C-{i} · constraint · active\n\n- Words: 「word {i}」.\n- Reading: reading {i}.\n"
            for i in range(9000)
        )
        imported(self.ledgers, self.body, body)
        started = time.monotonic()
        result = project(
            self.body,
            self.ledgers.words,
            self.ledgers.questions,
            self.ledgers.readings,
            budget=4000,
        )
        elapsed = time.monotonic() - started
        self.assertGreater(result.cut, 0)
        self.assertLess(elapsed, 1.0, f"projecting 9000 items with cuts took {elapsed:.2f} s")
