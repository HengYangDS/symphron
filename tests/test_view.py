"""Reading a record body, keeping its readings as versions, checking quotes, and projecting it
for an agent; on invented bodies and ledgers only."""

import tempfile
import unittest
from pathlib import Path

from test_state import Ledgers, at, projected, said, shown

from symphron.record import (
    BodyFault,
    adopt,
    ledger_path,
    original_path,
    parse_body,
    project,
    verify_quotes,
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
            [
                ("G-1", "goal", "active"),
                ("D-1", "decision", "active"),
                ("T-1", "task", "done"),
            ],
        )
        self.assertEqual(items[0].quotes, ["keep my words in front of the agent"])
        self.assertEqual(
            items[0].reading,
            "every instruction stays in front of the agent through long work.",
        )
        self.assertEqual(items[2].serves, ["G-1"])

    def test_a_heading_the_grammar_does_not_know(self):
        for bad in (
            "### G-1 goal active",
            "### G-1 · wish · active",
            "### G-1 · goal · maybe",
        ):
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
            {
                "scanner",
                "minimum_version",
                "run_timeout_seconds",
                "batch_texts",
                "mark",
            },
        )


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
            result[("G-1", "keep my words in front of the agent")],
            ("rec-f", "What to keep?"),
        )

    def test_a_quote_found_only_in_words_of_pending_origin(self):
        result = self.verified(
            [
                said("keep my words in front of the agent", 0, "rec-1", source="pending"),
                said("先不换", 1, "rec-2", source="relayed"),
            ]
        )
        self.assertEqual(
            result,
            {
                ("G-1", "keep my words in front of the agent"): None,
                ("D-1", "先不换"): None,
                ("T-1", "finish the thing"): None,
            },
        )

    def test_a_quote_found_nowhere(self):
        result = self.verified([said("something else", 0, "rec-1")])
        self.assertEqual(
            result,
            {
                ("G-1", "keep my words in front of the agent"): None,
                ("D-1", "先不换"): None,
                ("T-1", "finish the thing"): None,
            },
        )


class Projection(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ledgers = Ledgers(self.folder.name)
        self.body = Path(self.folder.name) / "record.md"
        imported(self.ledgers, self.body, BODY)
        self.ledgers.add(words=[said("keep my words in front of the agent", 0, "rec-1")])

    def tearDown(self):
        self.folder.cleanup()

    def run_projection(self, budget=4000, body=None):
        if body is not None:
            imported(self.ledgers, self.body, body)
        return project(
            self.body,
            self.ledgers.words,
            self.ledgers.questions,
            self.ledgers.readings,
            budget=budget,
            now=at(1),
        )

    def test_the_header_names_its_source(self):
        import hashlib

        result = self.run_projection()
        first = result.text.splitlines()[0]
        self.assertIn(str(self.body), first)
        self.assertIn(hashlib.sha256(self.body.read_bytes()).hexdigest()[:8], first)

    def test_a_projection_with_the_body_deleted(self):
        before = self.run_projection().text
        self.body.unlink()
        self.assertEqual(self.run_projection().text, before)

    def test_a_projection_writes_no_reading_version(self):
        readings = self.ledgers.readings.read_bytes()
        self.run_projection()
        self.assertEqual(self.ledgers.readings.read_bytes(), readings)

    def test_a_reading_not_yet_confirmed(self):
        self.assertEqual(
            self.run_projection().text,
            projected(
                self.body,
                "2 items, 0 shortened, 0 cut",
                "## Basis",
                "- G-1 goal: 「keep my words in front of the agent」",
                "## To confirm",
                "- G-1 reading (not restated): every instruction stays in front of the agent"
                " through long work.",
                "- D-1 decision, words unverified: 「先不换」 (Bitwarden stays)",
            ),
        )

    def test_a_confirmed_reading(self):
        self.run_projection()
        question = "Is this what you meant? [G-1 v1]"
        self.ledgers.add(
            questions=[
                shown(
                    question,
                    2,
                    "rec-q1",
                    entry="G-1",
                    version=1,
                    control="AskUserQuestion",
                )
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
        self.assertEqual(
            self.run_projection().text,
            projected(
                self.body,
                "2 items, 0 shortened, 0 cut",
                "## Basis",
                "- G-1 goal: 「keep my words in front of the agent」",
                "- G-1 reading (confirmed): every instruction stays in front of the agent through"
                " long work.",
                "## To confirm",
                "- D-1 decision, words unverified: 「先不换」 (Bitwarden stays)",
            ),
        )

    def test_an_unverified_quote(self):
        self.assertEqual(
            self.run_projection().text,
            projected(
                self.body,
                "2 items, 0 shortened, 0 cut",
                "## Basis",
                "- G-1 goal: 「keep my words in front of the agent」",
                "## To confirm",
                "- G-1 reading (not restated): every instruction stays in front of the agent"
                " through long work.",
                "- D-1 decision, words unverified: 「先不换」 (Bitwarden stays)",
            ),
        )

    def test_a_corrected_reading(self):
        self.run_projection()
        question = "Is this what you meant? [G-1 v1]"
        self.ledgers.add(
            questions=[
                shown(
                    question,
                    2,
                    "rec-q1",
                    entry="G-1",
                    version=1,
                    control="AskUserQuestion",
                )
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
        self.assertEqual(
            self.run_projection().text,
            projected(
                self.body,
                "2 items, 0 shortened, 0 cut",
                "## Basis",
                "- G-1 goal: 「keep my words in front of the agent」",
                "## To confirm",
                "- D-1 decision, words unverified: 「先不换」 (Bitwarden stays)",
            ),
        )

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
        # the decision is cut before the goal, which stays shortened
        self.assertEqual(
            tight.text,
            projected(
                self.body,
                "1 items, 1 shortened, 1 cut",
                "## Basis",
                "- G-1 goal: 「keep my words in front of the agent」",
                "## To confirm",
            ),
        )

    def test_never_cut_levels_over_budget(self):
        result = self.run_projection(
            body=BODY.replace("### D-1 · decision", "### Q-1 · question").replace(
                "- Words: 「先不换」 (Bitwarden stays).",
                "- Words: 「先不换」 (Bitwarden stays).\n- Answered by: nobody yet",
            ),
            budget=50,
        )
        self.assertIn("- Q-1 ", result.text)
        self.assertNotIn("- G-1 ", result.text)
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
        # the decision shortened first is the one cut, and the header counts it once, as cut
        self.assertEqual((result.shortened, result.cut, result.exceeded), (0, 1, False))
        self.assertLessEqual(len(result.text), shortened - 1)
        self.assertEqual(
            result.text,
            projected(
                self.body,
                "1 items, 0 shortened, 1 cut",
                "## Basis",
                "- G-1 goal: 「keep my words in front of the agent」",
                "## To confirm",
            ),
        )


if __name__ == "__main__":
    unittest.main()
