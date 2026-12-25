"""The projection selects the items that apply to the session's directory or a path named in the
prompt; on invented bodies and ledgers only."""

import tempfile
import unittest
from pathlib import Path

from test_state import at

from symphron.record import Ledgers, adopt, project

BODY = """# Invented record

### G-1 · goal · active

- Words: 「keep my words in front of the agent」.
- Applies to: src

### T-1 · task · active

- Words: 「finish the thing」.
- Applies to: docs

### D-1 · decision · active

- Words: 「先不换」.
"""


def shown(result):
    return [line.split()[1] for line in result.text.splitlines() if line.startswith("- ")]


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        (self.root / ".git").mkdir()
        self.ledgers = Ledgers(self.root / "records" / "invented")
        self.ledgers.folder.mkdir(parents=True)
        self.body = self.root / "record.md"
        self.words = self.ledgers / "words.jsonl"
        self.questions = self.ledgers / "questions.jsonl"
        self.readings = self.ledgers / "readings.jsonl"
        self.import_body(BODY)

    def tearDown(self):
        self.folder.cleanup()

    def import_body(self, content, body=None):
        body = self.body if body is None else body
        ledger = self.ledgers.items
        for path in (ledger, ledger.with_name(ledger.name + ".head"), self.ledgers.original):
            path.unlink(missing_ok=True)
        body.write_text(content, encoding="utf-8")
        adopt(self.ledgers, body, at(1))

    def run_projection(self, *, cwd=None, prompt=None, budget=4000, name="invented"):
        return project(
            self.body,
            self.ledgers,
            budget=budget,
            name=name,
            cwd=cwd,
            prompt=prompt,
        )


class Selection(Base):
    def test_an_item_without_applies_is_always_selected(self):
        for cwd in (self.root / "src", self.root / "docs", self.root / "other"):
            with self.subTest(cwd=cwd):
                result = self.run_projection(cwd=cwd)
                self.assertIn("D-1", shown(result))

    def test_a_pattern_covering_the_session_directory_selects_the_item(self):
        result = self.run_projection(cwd=self.root / "src" / "symphron")
        self.assertEqual(sorted(shown(result)), ["D-1", "G-1"])
        self.assertEqual(result.not_selected, 1)

    def test_a_pattern_not_covering_the_directory_is_not_selected_and_named(self):
        result = self.run_projection(cwd=self.root / "docs")
        self.assertEqual(sorted(shown(result)), ["D-1", "T-1"])
        self.assertEqual(result.not_selected, 1)
        self.assertEqual(
            result.text.splitlines()[0],
            "Record invented: 2 items. One in full, with the times of its words: "
            "`symphron item show --record invented --id ID`. 1 more applies elsewhere: "
            "`symphron item list --record invented`.",
        )

    def test_no_directory_and_no_prompt_selects_everything(self):
        result = self.run_projection()
        self.assertEqual(sorted(shown(result)), ["D-1", "G-1", "T-1"])
        self.assertEqual(result.not_selected, 0)
        self.assertNotIn("elsewhere", result.text)

    def test_a_relative_pattern_resolves_against_the_records_repository_root(self):
        nested = self.root / "notes" / "record.md"
        nested.parent.mkdir()
        self.import_body(BODY, body=nested)
        result = self.run_projection(cwd=self.root / "src" / "pkg")
        self.assertIn("G-1", shown(result))

    def test_a_prompt_path_selects_the_item_it_meets(self):
        body = BODY.replace("- Applies to: src\n", "- Applies to: src/app.py\n")
        self.import_body(body)
        for prompt in ("read `src/app.py`.", "check src/app.py, then report", "(src/app.py)"):
            with self.subTest(prompt=prompt):
                result = self.run_projection(cwd=self.root, prompt=prompt)
                self.assertEqual(sorted(shown(result)), ["D-1", "G-1"])
                self.assertEqual(result.not_selected, 1)

    def test_a_prompt_path_with_a_line_number_selects_the_item(self):
        body = BODY.replace("- Applies to: src\n", "- Applies to: src/app.py\n")
        self.import_body(body)
        for prompt in (
            "look at src/app.py:42 now",
            "see `src/app.py:42:7` too",
            "(src/app.py:42), then report",
        ):
            with self.subTest(prompt=prompt):
                result = self.run_projection(cwd=self.root, prompt=prompt)
                self.assertEqual(sorted(shown(result)), ["D-1", "G-1"])
                self.assertEqual(result.not_selected, 1)

    def test_a_prompt_path_in_bold_selects_the_item(self):
        body = BODY.replace("- Applies to: src\n", "- Applies to: src/app.py\n")
        self.import_body(body)
        result = self.run_projection(cwd=self.root, prompt="see **src/app.py** now")
        self.assertEqual(sorted(shown(result)), ["D-1", "G-1"])

    def test_a_directory_above_the_session_is_not_a_named_path(self):
        here = self.root / "docs" / "guide"
        for above in (self.root, self.root / "docs", "../.."):
            result = self.run_projection(cwd=here, prompt=f"three sessions under {above}/ failed")
            self.assertEqual(sorted(shown(result)), ["D-1", "T-1"], above)
        # its own directory and the one beside it are named as before
        own = self.run_projection(cwd=self.root, prompt=f"look through {self.root}/ once")
        self.assertEqual(sorted(shown(own)), ["D-1", "G-1", "T-1"])
        beside = self.run_projection(cwd=here, prompt=f"look into {self.root}/src")
        self.assertIn("G-1", shown(beside))

    def test_a_lone_slash_is_not_a_named_path(self):
        result = self.run_projection(cwd=self.root / "docs", prompt="use / for the root")
        self.assertEqual(sorted(shown(result)), ["D-1", "T-1"])

    def test_a_relative_prompt_path_needs_the_session_directory(self):
        body = BODY.replace("- Applies to: src\n", "- Applies to: src/app.py\n")
        self.import_body(body)
        result = self.run_projection(prompt="read src/app.py.")
        self.assertEqual(shown(result), ["D-1"])
        self.assertEqual(result.not_selected, 2)

    def test_an_absolute_pattern_selects_the_item(self):
        target = self.root / "elsewhere" / "file.md"
        target.parent.mkdir()
        body = BODY.replace("- Applies to: docs\n", f"- Applies to: {target}\n")
        self.import_body(body)
        result = self.run_projection(cwd=self.root / "other", prompt=f"edit {target}.")
        self.assertEqual(sorted(shown(result)), ["D-1", "T-1"])

    def test_a_pattern_covering_a_prompt_path_selects_the_item(self):
        result = self.run_projection(cwd=self.root, prompt="read `src/app.py`.")
        self.assertEqual(sorted(shown(result)), ["D-1", "G-1"])

    def test_a_prompt_naming_a_directory_selects_an_item_under_it(self):
        body = BODY.replace("- Applies to: src\n", "- Applies to: src/app.py\n")
        self.import_body(body)
        result = self.run_projection(cwd=self.root, prompt="look in ./src first")
        self.assertEqual(sorted(shown(result)), ["D-1", "G-1"])

    def test_a_relative_prompt_path_resolves_against_the_session_directory(self):
        body = BODY.replace("- Applies to: docs\n", "- Applies to: docs/a.md\n")
        self.import_body(body)
        result = self.run_projection(cwd=self.root / "src", prompt="see ../docs/a.md.")
        self.assertIn("T-1", shown(result))

    def test_a_bare_filename_is_not_a_path(self):
        body = BODY.replace("- Applies to: src\n", "- Applies to: app.py\n")
        self.import_body(body)
        result = self.run_projection(cwd=self.root / "other", prompt="open app.py")
        self.assertNotIn("G-1", shown(result))

    def test_the_not_selected_line_counts_the_items(self):
        body = BODY.replace("- Applies to: docs\n", "- Applies to: tools\n")
        self.import_body(body)
        result = self.run_projection(cwd=self.root / "other")
        self.assertEqual(result.not_selected, 2)
        self.assertIn(
            " 2 more apply elsewhere: `symphron item list --record invented`.",
            result.text,
        )

    def test_the_budget_applies_to_the_selected_items_only(self):
        rows = "\n".join(
            f"### Q-{n} · question · active\n\n- Words: 「{'x' * 120}」.\n- Applies to: src\n"
            for n in range(1, 7)
        )
        self.import_body(BODY + "\n" + rows)
        selected = self.run_projection(cwd=self.root / "docs", budget=4000)
        budget = len(selected.text)
        result = self.run_projection(cwd=self.root / "docs", budget=budget)
        self.assertEqual(result.text, selected.text)
        self.assertEqual((result.shortened, result.cut, result.exceeded), (0, 0, False))
        tighter = self.run_projection(cwd=self.root / "docs", budget=budget - 1)
        self.assertGreater(tighter.cut, 0)
        self.assertFalse(tighter.exceeded)
        everything = self.run_projection(budget=budget)
        self.assertTrue(everything.cut or everything.exceeded)
