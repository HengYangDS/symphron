"""The guide and the worked case stay derived from the product: the same files in each language, the
README pointing to them, no version in a guide, every relative link resolving, and every projection
line a case shows equal to what the projection prints for that case."""

import re
import tempfile
import unittest
from pathlib import Path

from test_state import Ledgers, at, said, shown

from symphron.view import project

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
LANGUAGES = ("en", "zh")
SHOWN_PATH = "~/notes/record.md"

# The case's invented record, words and answers, as each case tells them.
CASES = {
    "en": {
        "first": "Until 2.0, don't break the public API.",
        "task": "Add paging to the order list.",
        "reading": "Until 2.0 ships, no response field is removed, renamed or changes type; "
        "new fields may be added.",
        "correction": "Renaming is fine if the old name keeps working until 2.0.",
        "new_reading": "Until 2.0 ships, no response field is removed or changes type; a field may be "
        "renamed only if the old name keeps returning the same value.",
        "ask": "I read this as: [C-1 v1] {reading} Is that right?",
        "restate": "I read this as: [C-1 v2] {reading}",
        "yes": "Yes.",
        "heads": ("# Ning's record", "## Constraints", "## Tasks"),
    },
    "zh": {
        "first": "2.0 之前别把公开接口改坏了。",
        "task": "订单列表加上分页。",
        "reading": "2.0 发布之前，响应里的字段不删、不改名、不改类型；可以加新字段。",
        "correction": "改名可以，旧名字在 2.0 之前要一直能用。",
        "new_reading": "2.0 发布之前，响应里的字段不删、不改类型；要改名，旧名字必须继续返回同样的值。",
        "ask": "我这样理解：[C-1 v1] {reading} 对吗？",
        "restate": "我这样理解：[C-1 v2] {reading}",
        "yes": "认可",
        "heads": ("# 阿宁的记录", "## 约束", "## 任务"),
    },
}


def _body(case: dict, quotes: list[str], reading: str) -> str:
    title, constraints, tasks = case["heads"]
    words = " ".join(f"「{q}」" for q in quotes)
    return (
        f"{title}\n\n{constraints}\n\n### C-1 · constraint · active\n\n- Words: {words}\n"
        f"- Reading (inference, likely): {reading}\n- Relations: limits T-1.\n\n"
        f"{tasks}\n\n### T-1 · task · active\n\n- Words: 「{case['task']}」\n"
        "- Relations: limited by C-1.\n"
    )


def projections(language: str) -> dict[str, list[str]]:
    """The projection at each step the case shows: first, after the correction, after confirming."""
    case = CASES[language]
    with tempfile.TemporaryDirectory() as folder:
        ledgers, body = Ledgers(folder), Path(folder) / "record.md"

        def run(minute: int) -> list[str]:
            text = project(
                body, ledgers.words, ledgers.questions, ledgers.readings, now=at(minute)
            ).text
            return text.replace(str(body), SHOWN_PATH).splitlines()

        ledgers.add(words=[said(case["first"], 1, "w1"), said(case["task"], 2, "w2")])
        body.write_text(_body(case, [case["first"]], case["reading"]), encoding="utf-8")
        steps = {"first": run(3)}
        question = case["ask"].format(reading=case["reading"])
        answer = said(
            case["correction"],
            5,
            "a1",
            source="control",
            control="AskUserQuestion",
            question=question,
        )
        ledgers.add(
            questions=[shown(question, 4, "q1", entry="C-1", version=1, control="AskUserQuestion")],
            words=[answer],
        )
        steps["corrected"] = run(6)
        quotes = [case["first"], case["correction"]]
        body.write_text(_body(case, quotes, case["new_reading"]), encoding="utf-8")
        run(7)  # the next prompt stores the rewritten reading as version 2
        restated = case["restate"].format(reading=case["new_reading"])
        ledgers.add(
            questions=[shown(restated, 8, "r2", kind="restatement", entry="C-1", version=2)],
            words=[said(case["yes"], 9, "t1")],
        )
        steps["confirmed"] = run(10)
        return steps


def missing(case_text: str, steps: dict[str, list[str]]) -> list[str]:
    """Projection lines the case does not show as whole lines; the two header lines at the first step only."""
    lines_shown = set(case_text.splitlines())
    gaps = []
    for step, lines in steps.items():
        for line in lines if step == "first" else lines[2:]:
            if line and line not in lines_shown:
                gaps.append(f"{step}: {line}")
    return gaps


class GuideFiles(unittest.TestCase):
    def test_both_languages_hold_the_same_files(self):
        names = {lang: sorted(p.name for p in (DOCS / lang).iterdir()) for lang in LANGUAGES}
        self.assertEqual(names["en"], names["zh"])
        self.assertLessEqual({"guide.md", "case.md"}, set(names["en"]))

    def test_the_readme_links_the_guides_and_keeps_no_install_steps(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for language in LANGUAGES:
            self.assertIn(f"](docs/{language}/guide.md)", readme)
        self.assertNotIn("symphron install", readme)

    def test_a_guide_names_no_version(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                text = (DOCS / language / "guide.md").read_text(encoding="utf-8")
                self.assertIsNone(re.search(r"\bv?\d+\.\d+\.\d+\b", text))

    def test_every_relative_link_resolves(self):
        for page in sorted(DOCS.rglob("*.md")):
            for target in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
                if target.startswith(("http://", "https://", "#")):
                    continue
                with self.subTest(page=str(page.relative_to(ROOT)), target=target):
                    self.assertTrue((page.parent / target.split("#")[0]).resolve().is_file())


class CaseProjections(unittest.TestCase):
    def test_each_case_shows_what_the_projection_prints(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                text = (DOCS / language / "case.md").read_text(encoding="utf-8")
                self.assertEqual(missing(text, projections(language)), [])

    def test_a_changed_projection_line_is_named(self):
        steps = projections("en")
        text = (DOCS / "en" / "case.md").read_text(encoding="utf-8")
        line = next(line for line in steps["confirmed"] if line.startswith("- C-1 reading"))
        edited = text.replace(line, line + " (edited)")
        self.assertEqual(missing(edited, steps), [f"confirmed: {line}"])


if __name__ == "__main__":
    unittest.main()
