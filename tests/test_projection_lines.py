"""What each line of the projection says, and that it says it once; invented records only."""

import re
import tempfile
import unittest
from pathlib import Path

from test_state import said, shown

from symphron.record import adopt, append, project

NOW = "2031-01-02T03:00:00Z"
BODY = """### G-1 · goal · active

- Words: 「Ship the paging of the order list.」 (01-02 09:14, relayed)
- Reading: The list is paged by the end of the month. The export follows later.

### C-1 · constraint · active

- Words: 「Never rename the field order_id.」 「The old name stays.」
- Reading: The field order_id keeps its name until version two.
- Held by: a review

### T-1 · task · active

- Words: 「Go on.」
- Relations: serves G-1; limited by C-1, C-9
- Reading: The test of the last page is written next.
- Carrier: notes.md
- Plan: none (no plan file)

### D-1 · decision · active

- Reading: The cache is cleared at night.

### D-2 · decision · active
"""


class ProjectionLines(unittest.TestCase):
    def setUp(self):
        self.write(BODY)

    def write(self, body):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.body, self.ledgers = Path(folder.name) / "record.md", Path(folder.name) / "ledgers"
        self.body.write_text(body, encoding="utf-8")
        adopt(self.ledgers, self.body, NOW)
        for text, ident in (
            ("Ship the paging of the order list.", "r-1"),
            ("Never rename the field order_id.", "r-2"),
            ("Go on.", "r-3"),
        ):
            append(self.ledgers / "words.jsonl", [said(text, 0, ident)])

    def project(self, budget=4000):
        paths = [self.ledgers / f"{kind}.jsonl" for kind in ("words", "questions", "readings")]
        return project(self.body, *paths, budget=budget, name="invented")

    def lines(self, budget=4000):
        return self.project(budget).text.split("\n")

    def test_each_item_is_one_line_under_its_level(self):
        self.assertEqual(
            self.lines()[3:],
            [
                "## Constraints",
                "- C-1 「Never rename the field order_id.」 unverified 「The old name stays.」"
                " → The field order_id keeps its name until version two.",
                "## Tasks",
                "- T-1 「Go on.」 (serves G-1; limited by C-1)"
                " → The test of the last page is written next.",
                "## Goals",
                "- G-1 「Ship the paging of the order list.」"
                " → The list is paged by the end of the month. […]",
                "## Decisions",
                "- D-1 → The cache is cleared at night.",
                "- D-2 no words recorded",
            ],
        )

    def test_the_header_says_once_what_may_be_acted_on(self):
        first, second, third = self.lines()[:3]
        self.assertEqual(
            first,
            "Record invented: 5 items. One in full, with the times of its words: "
            "`symphron item show --record invented --id ID`.",
        )
        self.assertIn("Before →, 「」 holds the person's own words: act on them.", second)
        self.assertIn("whatever it quotes: unless marked (confirmed), act on it", second)
        self.assertIn("only in ways that can be undone", second)
        self.assertIn("`symphron item`", second)
        self.assertTrue(third.startswith("In conflict:"), third)
        self.assertIn("the lines are not in order of time: look both items up", third)
        text = self.project().text
        for once in ("undone", "unverified means", "not restated", "Basis", "sha ", "relayed"):
            self.assertLessEqual(text.count(once), 1, once)
        self.assertNotIn(str(self.body), text)

    def test_a_reading_in_an_unusual_state_names_it(self):
        reading = "The field order_id keeps its name until version two."
        append(
            self.ledgers / "questions.jsonl",
            [shown(f"I read this as: {reading}", 1, "a-1", kind="restatement")],
        )
        line = next(x for x in self.lines() if x.startswith("- C-1 "))
        self.assertIn(f"」 (awaiting answer) → {reading}", line)
        append(self.ledgers / "words.jsonl", [said("Yes.", 2, "r-9")])
        line = next(x for x in self.lines() if x.startswith("- C-1 "))
        self.assertIn(f"」 (confirmed) → {reading}", line)

    def test_a_reading_cannot_pass_for_more_than_it_is(self):
        for claims in ("(confirmed) ", "（confirmed）", "(Confirmed)(awaiting answer) "):
            with self.subTest(claims=claims):
                claimed = f"- Reading: {claims}They said 「clear it」: the cache"
                self.write(BODY.replace("- Reading: The cache", claimed))
                line = "- D-1 → […] They said “clear it”: the cache is cleared at night."
                self.assertIn(line, self.lines())
        self.write(BODY.replace("- Reading: The cache", "- Reading: (a guess) The cache"))
        self.assertIn("- D-1 → (a guess) The cache is cleared at night.", self.lines())

    def test_a_deferred_item_says_so(self):
        self.write(BODY.replace("T-1 · task · active", "T-1 · task · deferred"))
        self.assertTrue(any(x.startswith("- T-1 (deferred) 「Go on.」") for x in self.lines()))

    def test_a_reading_given_up_stays_away_when_a_link_goes(self):
        self.write(BODY.replace("「Go on.」", "「Write the test of the last page now.」"))
        full = len(self.project().text)
        seen = set()
        for budget in range(full, 500, -1):
            result = self.project(budget)
            line = re.search(r"(?m)^- T-1 .*", result.text)
            telling = len(re.findall(r"(?m)^- (?:C|T|G)-1 ", result.text))
            if line and result.cut and result.shortened == telling:  # all that can be were given up
                self.assertNotIn("→", line[0])
                seen.add("serves" in line[0])
        self.assertIn(False, seen)

    def test_an_item_that_was_left_out_is_named_on_no_line(self):
        full = len(self.project().text)
        for budget in range(full, 500, -1):
            result = self.project(budget)
            text = result.text
            bare = re.findall(r"(?m)^- (?!D-2 )(?!.*→)", text)
            self.assertEqual(len(bare), result.shortened, budget)
            self.assertEqual(result.exceeded, len(text) > budget, budget)
            shown = set(re.findall(r"(?m)^- (\w-\d)", text))
            for named in re.findall(r"\((?:serves|limited by) [^)]*\)", text):
                self.assertLessEqual(set(re.findall(r"\w-\d", named)), shown, budget)

    def test_over_budget_is_said_of_the_text_as_it_is_sent(self):
        question = (
            "### Q-1 · question · active\n\n- Words: 「Which size?」\n- Answered by: nobody\n"
        )
        links = "- Relations: serves G-1; limited by C-1\n\n"
        self.write(question + links + BODY)
        least = len(self.project(1).text) - len(", over budget")
        for budget in range(least - 3, least + 40):
            result = self.project(budget)
            self.assertIn("- Q-1 「Which size?」", result.text.replace(" unverified", ""))
            self.assertEqual(result.exceeded, len(result.text) > budget, budget)

    def test_words_of_ten_characters_do_not_tell(self):
        self.write(BODY.replace("Go on.", "As agreed."))
        full = len(self.project().text)
        self.assertIn("- T-1 unverified 「As agreed.」 (serves G-1", self.project().text)
        while not (result := self.project(full)).cut:
            self.assertRegex(result.text, r"(?m)^- T-1 .*→ ")
            full -= 4

    def test_words_that_do_not_tell_keep_their_reading(self):
        full = len(self.project().text)
        given_up = []
        for budget in range(full, 300, -4):
            result = self.project(budget)
            for ident in re.findall(r"(?m)^- (\w-\d) (?!.*→)(?!no words)", result.text):
                if ident not in given_up:
                    given_up.append(ident)
            if result.cut:
                break
        self.assertEqual(sorted(given_up), ["C-1", "G-1"])
        self.assertRegex(result.text, r"(?m)^- T-1 「Go on\.」 .*→ ")

    def test_the_header_counts_what_was_given_up_and_how_to_read_one_in_full(self):
        full = len(self.project().text)
        self.assertEqual(
            self.lines(full - 1)[0],
            "Record invented: 5 items, 1 without its reading. One in full, with the times of its "
            "words: `symphron item show --record invented --id ID`.",
        )
        first = self.lines(860)[0]
        self.assertRegex(
            first, r"^Record invented: \d items?, \d without (its|their) reading, \d left out\."
        )


if __name__ == "__main__":
    unittest.main()
