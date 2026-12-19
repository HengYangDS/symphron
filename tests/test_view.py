"""Reading a record body, keeping its readings as versions, checking quotes, and projecting it
for an agent; on invented bodies and ledgers only."""

import tempfile
import unittest
from pathlib import Path

from test_state import Ledgers, at, said, shown

from symphron.record import (
    BodyFault,
    Reading,
    StateFault,
    append,
    entries,
    parse_body,
    project,
    sync_readings,
    verify_quotes,
)

BODY = """# Invented record

## Goals

### G-1 · goal · active

- Words: 11-19 「keep my words in front of the agent」.
- Reading (inference, likely): every instruction stays in front of the agent through long work.
- Relations: governs T-1.
- State: active.

## Decisions

### D-1 · decision · active

- Words: 「先不换」 (Bitwarden stays).

### T-1 · task · done

- Words: 「finish the thing」.
- Relations: serves G-1.
"""


class Body(unittest.TestCase):
    def test_an_item_with_its_fields(self):
        items = parse_body(BODY)
        self.assertEqual(
            [(i.id, i.level, i.state) for i in items],
            [("G-1", "goal", "active"), ("D-1", "decision", "active"), ("T-1", "task", "done")],
        )
        self.assertEqual(items[0].quotes, ["keep my words in front of the agent"])
        self.assertEqual(
            items[0].reading, "every instruction stays in front of the agent through long work."
        )
        self.assertEqual(items[2].serves, ["G-1"])

    def test_a_heading_the_grammar_does_not_know(self):
        for bad in ("### G-1 goal active", "### G-1 · wish · active", "### G-1 · goal · maybe"):
            with self.subTest(bad=bad):
                with self.assertRaises(BodyFault) as raised:
                    parse_body(BODY.replace("### D-1 · decision · active", bad))
                self.assertIn("line", str(raised.exception))

    def test_a_section_heading_or_field_indented_up_to_three_spaces(self):
        items = parse_body(
            "### D-1 · decision · active\n\n"
            "  - Reading: First.\n\n"
            "  ## Other\n\n"
            "- Reading: Second.\n"
        )
        self.assertEqual([(i.id, i.reading) for i in items], [("D-1", "First.")])

    def test_an_indented_grammar_field_is_read(self):
        items = parse_body("### D-1 · decision · active\n\n   - Words: 「alpha」\n")
        self.assertEqual(items[0].quotes, ["alpha"])

    def test_an_indented_list_under_a_field_continues_the_field(self):
        items = parse_body(
            "### D-1 · decision · active\n\n"
            "- Reading: The plan has three steps:\n"
            "  - first\n"
            "  - second\n"
        )
        self.assertEqual(items[0].reading, "The plan has three steps: - first - second")
        items = parse_body("### D-1 · decision · active\n\n- Words:\n  - 「alpha」\n  - 「beta」\n")
        self.assertEqual(items[0].quotes, ["alpha", "beta"])

    def test_a_field_continued_from_an_empty_value_starts_with_its_text(self):
        items = parse_body("### D-1 · decision · active\n\n- Words:\n  「alpha」\n")
        self.assertEqual(items[0].fields["Words"], "「alpha」")

    def test_a_relation_verb_after_a_chinese_character_is_read(self):
        items = parse_body("### D-1 · decision · active\n\n- Relations: 本项Serves G-1\n")
        self.assertEqual(items[0].serves, ["G-1"])
        items = parse_body("### D-1 · decision · active\n\n- Relations: 受G-1limited by G-2\n")
        self.assertEqual(items[0].limited_by, ["G-2"])

    def test_relation_separators_and_a_verb_inside_a_word(self):
        items = parse_body(
            "### D-1 · decision · active\n\n"
            "- Relations: serves G-1, G-2 and G-3, and G-4、G-5 和 G-6 & G-7\n"
        )
        self.assertEqual(items[0].serves, ["G-1", "G-2", "G-3", "G-4", "G-5", "G-6", "G-7"])
        items = parse_body("### D-1 · decision · active\n\n- Relations: observes G-1\n")
        self.assertEqual(items[0].serves, [])
        items = parse_body(
            "### D-1 · decision · active\n\n"
            "- Relations: unlimited by G-1. Limited by G-2 and G-3.\n"
        )
        self.assertEqual(items[0].limited_by, ["G-2", "G-3"])

    def test_the_conventions_fill_their_identifier_patterns(self):
        import tomllib
        from importlib import resources

        from symphron.extraction import conventions

        rules = conventions()
        written = tomllib.loads(
            (resources.files("symphron") / "conventions.toml").read_text(encoding="utf-8")
        )
        # each template is filled with the identifier form and the escaped heading prefix
        self.assertEqual(written["body"]["item_id"], r"[A-Z]+-\d+")
        self.assertEqual(written["body"]["item_prefix"], "### ")

        joined = r"(?:,\s*(?:and\s+)?|\s+and\s+|\s*[、&]\s*|\s*和\s*)?"
        self.assertEqual(
            {name: rules[name] for name in ("marker", "approval_marker")},
            {
                "marker": r"\[(?P<entry>[A-Z]+-\d+) v(?P<version>\d+)\]",
                "approval_marker": r"\[A:(?P<entry>[A-Z]+-\d+) v(?P<version>\d+)\]",
            },
        )
        self.assertEqual(
            {name: rules["body"][name] for name in ("heading", "serves", "limited_by")},
            {
                "heading": r"^\#\#\#\ (?P<id>\S+) · (?P<level>\w+) · (?P<state>\w+)\s*$",
                "serves": r"(?<![A-Za-z])[Ss]erves ((?:[A-Z]+-\d+" + joined + r")+)",
                "limited_by": r"(?<![A-Za-z])(?:[Ll]imited|[Hh]eld back|[Ss]haped|[Gg]overned) by"
                r" ((?:[A-Z]+-\d+" + joined + r")+)",
            },
        )
        self.assertEqual(
            set(rules["redaction"]),
            {"scanner", "minimum_version", "run_timeout_seconds", "batch_texts", "mark"},
        )


class Versions(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.readings = Path(self.folder.name) / "readings.jsonl"

    def tearDown(self):
        self.folder.cleanup()

    def test_a_reading_seen_for_the_first_time(self):
        self.assertEqual(sync_readings(parse_body(BODY), self.readings, now=at(1)), 1)
        stored = list(entries(self.readings))
        self.assertEqual(
            [(e["entry"], e["version"], e["written_at"]) for e in stored], [("G-1", 1, at(1))]
        )

    def test_a_reading_edited_in_the_body(self):
        sync_readings(parse_body(BODY), self.readings, now=at(1))
        edited = BODY.replace("through long work.", "through long work and compaction.")
        self.assertEqual(sync_readings(parse_body(edited), self.readings, now=at(2)), 1)
        self.assertEqual(
            [(e["version"], e["text"].endswith("compaction.")) for e in entries(self.readings)],
            [(1, False), (2, True)],
        )

    def test_a_reading_unchanged(self):
        sync_readings(parse_body(BODY), self.readings, now=at(1))
        self.assertEqual(sync_readings(parse_body(BODY), self.readings, now=at(2)), 0)

    def test_a_trailing_space_edit_keeps_one_reading_version(self):
        sync_readings(parse_body(BODY), self.readings, now=at(1))
        spaced = BODY.replace("through long work.\n", "through long work.  \n")
        self.assertEqual(sync_readings(parse_body(spaced), self.readings, now=at(2)), 0)
        self.assertEqual(parse_body(spaced)[0].reading.endswith("work."), True)


class Quotes(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def verified(self, words):
        self.ledgers.add(words=words)
        return verify_quotes(parse_body(BODY), self.ledgers.words)

    def test_a_quote_found_in_the_persons_own_words(self):
        result = self.verified(
            [
                said("Please keep my words in front of the agent, always.", 0, "rec-1"),
                said("先不换", 1, "rec-2"),
            ]
        )
        self.assertEqual(result[("G-1", "keep my words in front of the agent")], ("rec-1", None))
        self.assertEqual(result[("D-1", "先不换")], ("rec-2", None))

    def test_a_quote_broken_across_lines_in_the_message(self):
        result = self.verified([said("keep my words\nin front of the agent", 0, "rec-1")])
        self.assertEqual(result[("G-1", "keep my words in front of the agent")], ("rec-1", None))

    def test_answers_of_one_form_are_cited_with_their_question(self):
        result = self.verified(
            [
                said(
                    "先不换",
                    1,
                    "rec-f",
                    source="control",
                    control="AskUserQuestion",
                    question="Switch Bitwarden?",
                ),
                said(
                    "keep my words in front of the agent",
                    1,
                    "rec-f",
                    source="control",
                    control="AskUserQuestion",
                    question="What to keep?",
                ),
            ]
        )
        self.assertEqual(result[("D-1", "先不换")], ("rec-f", "Switch Bitwarden?"))
        self.assertEqual(
            result[("G-1", "keep my words in front of the agent")], ("rec-f", "What to keep?")
        )

    def test_a_quote_found_only_in_words_of_pending_origin(self):
        result = self.verified(
            [
                said("keep my words in front of the agent", 0, "rec-1", source="pending"),
                said("先不换", 1, "rec-2", source="relayed"),
            ]
        )
        self.assertIsNone(result[("G-1", "keep my words in front of the agent")])
        self.assertIsNone(result[("D-1", "先不换")])

    def test_a_quote_found_nowhere(self):
        result = self.verified([said("something else", 0, "rec-1")])
        self.assertIsNone(result[("D-1", "先不换")])


class Projection(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.body = Path(self.folder.name) / "record.md"
        self.body.write_text(BODY, encoding="utf-8")
        self.ledgers.add(words=[said("keep my words in front of the agent", 0, "rec-1")])

    def tearDown(self):
        self.folder.cleanup()

    def run_projection(self, budget=4000, body=None):
        if body is not None:
            self.body.write_text(body, encoding="utf-8")
        return project(
            self.body,
            self.ledgers.words,
            self.ledgers.questions,
            self.ledgers.readings,
            budget=budget,
            now=at(1),
        )

    def columns(self, text):
        basis, to_confirm = text.split("## To confirm")
        return basis, to_confirm

    def test_the_header_names_its_source(self):
        import hashlib

        result = self.run_projection()
        first = result.text.splitlines()[0]
        self.assertIn(str(self.body), first)
        self.assertIn(hashlib.sha256(BODY.encode()).hexdigest()[:8], first)

    def test_a_reading_not_yet_confirmed(self):
        basis, to_confirm = self.columns(self.run_projection().text)
        self.assertNotIn("every instruction stays", basis)
        self.assertIn("G-1 reading (not restated): every instruction stays", to_confirm)

    def test_a_confirmed_reading(self):
        self.run_projection()
        question = "Is this what you meant? [G-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="G-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "Yes",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        basis, to_confirm = self.columns(self.run_projection().text)
        self.assertIn("every instruction stays", basis)
        self.assertNotIn("every instruction stays", to_confirm)

    def test_an_unverified_quote(self):
        basis, to_confirm = self.columns(self.run_projection().text)
        self.assertIn("「keep my words in front of the agent」", basis)
        self.assertNotIn("先不换", basis)
        self.assertIn("D-1 decision, words unverified: 「先不换」", to_confirm)

    def test_a_corrected_reading(self):
        self.run_projection()
        question = "Is this what you meant? [G-1 v1]"
        self.ledgers.add(
            questions=[
                shown(question, 2, "rec-q1", entry="G-1", version=1, control="AskUserQuestion")
            ],
            words=[
                said(
                    "No, only the decisions",
                    3,
                    "rec-a1",
                    source="control",
                    control="AskUserQuestion",
                    question=question,
                )
            ],
        )
        text = self.run_projection().text
        self.assertNotIn("every instruction stays", text)
        self.assertIn("「keep my words in front of the agent」", text)

    def test_an_item_that_is_done_is_not_projected(self):
        text = self.run_projection().text
        # exactly the body's active items, each on its own lines
        self.assertEqual(
            {line.split()[1] for line in text.splitlines() if line.startswith("- ")},
            {"G-1", "D-1"},
        )
        self.assertIn("; 2 items, ", text.splitlines()[0])

    def test_within_budget(self):
        result = self.run_projection()
        self.assertEqual((result.shortened, result.cut, result.exceeded), (0, 0, False))

    def test_over_budget(self):
        full = self.run_projection()
        result = self.run_projection(budget=len(full.text) - 20)
        self.assertEqual(result.shortened, 1)
        self.assertEqual(result.cut, 0)
        self.assertLessEqual(len(result.text), len(full.text) - 20)
        tight = self.run_projection(budget=len(result.text) - 40)
        self.assertEqual(tight.cut, 1)
        self.assertNotIn("G-1", tight.text.split("\n", 1)[1])
        self.assertIn("D-1", tight.text)
        # the item shortened first is the one cut, and the header counts it once, as cut
        self.assertIn("0 shortened, 1 cut", tight.text.splitlines()[0])

    def test_never_cut_levels_over_budget(self):
        result = self.run_projection(budget=50)
        self.assertIn("D-1", result.text)
        self.assertTrue(result.exceeded)
        self.assertIn("over budget", result.text.splitlines()[0])

    def test_a_budget_one_short_of_the_shortened_projection_cuts_an_item(self):
        body = """# Invented record

## Decisions

### D-1 · decision · active

- Words: 「先不换」 (Bitwarden stays).
- Reading (inference, likely): Bitwarden stays the password manager for now.

## Goals

### G-1 · goal · active

- Words: 「keep my words in front of the agent」.
"""
        full = self.run_projection(body=body).text
        reading = next(line for line in full.splitlines() if line.startswith("- D-1 reading"))
        shortened = len(full) - len(reading) - 1
        result = self.run_projection(body=body, budget=shortened - 1)
        self.assertEqual((result.shortened, result.cut, result.exceeded), (1, 1, False))
        self.assertLessEqual(len(result.text), shortened - 1)
        self.assertIn("D-1", result.text)
        self.assertNotIn("G-1", result.text.split("\n", 1)[1])


class SecondReview(unittest.TestCase):
    """Cases from the independent review of the projection, 2026-11-21 06:09."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.body = Path(self.folder.name) / "record.md"

    def tearDown(self):
        self.folder.cleanup()

    def run_projection(self, body, budget=4000):
        self.body.write_text(body, encoding="utf-8") if isinstance(
            body, str
        ) else self.body.write_bytes(body)
        return project(
            self.body,
            self.ledgers.words,
            self.ledgers.questions,
            self.ledgers.readings,
            budget=budget,
            now=at(1),
        )

    def test_a_quote_inside_a_gloss_stays_out_of_basis(self):
        self.ledgers.add(
            words=[said("alpha", 0, "rec-1"), said("beta", 0, "rec-2", source="relayed")]
        )
        text = self.run_projection(
            "### D-1 · decision · active\n\n- Words: 「alpha」 (「beta」).\n"
        ).text
        basis = text.split("## To confirm")[0]
        self.assertNotIn("beta", basis)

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
            parse_body("### D-1 · decision · active\n\n- Reading:Old.\n")[0].reading, "Old."
        )

    def test_an_empty_reading(self):
        with self.assertRaises(BodyFault):
            parse_body("### D-1 · decision · active\n\n- Reading:  \n")

    def test_a_body_that_is_not_text(self):
        with self.assertRaises(BodyFault):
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
        self.assertIn("- D-1 reading (not restated): First part. […]", text.splitlines())

    def test_a_chinese_reading_is_cut_at_its_first_full_stop(self):
        text = self.run_projection(
            "### D-1 · decision · active\n\n- Reading: 第一句。第二句。\n"
        ).text
        self.assertIn("- D-1 reading (not restated): 第一句。 […]", text.splitlines())

    def test_a_chinese_reading_with_one_sentence_is_not_marked_cut(self):
        text = self.run_projection(
            "### D-1 · decision · active\n\n- Reading: 可以加新字段。\n"
        ).text
        self.assertIn("- D-1 reading (not restated): 可以加新字段。", text.splitlines())

    def test_a_full_stop_before_a_closing_quote_or_bracket_is_not_a_sentence_end(self):
        for reading in ("他说：「走。」", "（见前条。）"):
            with self.subTest(reading=reading):
                text = self.run_projection(
                    f"### D-1 · decision · active\n\n- Reading: {reading}\n"
                ).text
                self.assertIn(f"- D-1 reading (not restated): {reading}", text.splitlines())

    def test_a_readings_entry_without_its_fields(self):
        append(self.ledgers.readings, [{}])
        with self.assertRaises(StateFault):
            self.run_projection("### D-1 · decision · active\n\n- Reading: Old.\n")

    def test_a_body_of_three_thousand_items_is_projected_well_within_the_hook_limit(self):
        import time

        body = "\n".join(
            f"### D-{i} · decision · active\n\n- Words: 「word {i}」.\n- Reading: reading {i}.\n"
            for i in range(3000)
        )
        started = time.monotonic()
        result = self.run_projection(body=body, budget=4000)
        elapsed = time.monotonic() - started
        self.assertTrue(result.exceeded)
        self.assertLess(elapsed, 1.0, f"projecting 3000 items took {elapsed:.2f} s")

    def test_a_cuttable_body_of_nine_thousand_items_is_projected_within_the_bound(self):
        import time

        body = "\n".join(
            f"### C-{i} · constraint · active\n\n- Words: 「word {i}」.\n- Reading: reading {i}.\n"
            for i in range(9000)
        )
        started = time.monotonic()
        result = self.run_projection(body=body, budget=4000)
        elapsed = time.monotonic() - started
        self.assertGreater(result.cut, 0)
        self.assertLess(elapsed, 1.0, f"projecting 9000 items with cuts took {elapsed:.2f} s")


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

    def test_a_wrapped_reading_keeps_its_stored_version(self):
        body = "### D-1 · decision · active\n\n- Reading: 把旧名字留着，记得\n  做完再报告。\n"
        with tempfile.TemporaryDirectory() as folder:
            ledgers = Ledgers(folder)
            ledgers.add(readings=[Reading("D-1", 1, "把旧名字留着，记得 做完再报告。", at(1))])
            added = sync_readings(parse_body(body), ledgers.readings, now=at(2))
        self.assertEqual(added, 0)

    def test_a_reading_no_marker_can_name_is_said_to_be_unconfirmable(self):
        with tempfile.TemporaryDirectory() as folder:
            ledgers, body = Ledgers(folder), Path(folder) / "record.md"
            body.write_text("### D-79b · decision · active\n\n- Reading: Keep it.\n")
            text = project(body, ledgers.words, ledgers.questions, ledgers.readings, now=at(1)).text
        self.assertIn(
            "- D-79b reading (cannot be confirmed: no marker names D-79b): Keep it.", text
        )


if __name__ == "__main__":
    unittest.main()
