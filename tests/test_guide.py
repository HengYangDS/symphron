"""The guide and the worked case stay derived from the product: the same files in each language, the
README pointing to them, no version in a guide, every relative link resolving, and every projection
line a case shows equal to what the projection prints for that case."""

import re
import tempfile
import unittest
from pathlib import Path

from test_state import Ledgers, at, said, shown

from symphron.extraction import conventions
from symphron.record import adopt, body_defects, change, parse_body, project, read

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
LANGUAGES = ("en", "zh")
NAME = "orders"  # the name the case gives its record

# The case's invented record, words and answers, as each case tells them.
CASES = {
    "en": {
        "first": "Until 2.0, don't break the public API.",
        "task": "Add paging to the order list.",
        "reading": "Until 2.0 ships, no response field is removed, renamed or changes type; "
        "new fields may be added.",
        "correction": "Renaming is fine if the old name keeps working until 2.0.",
        "new_reading": "Until 2.0 ships, no response field is removed or changes type; a field "
        "may be renamed only if the old name keeps returning the same value.",
        "ask": "I read this as: [C-1 v1] {reading} Is that right?",
        "restate": "I read this as: {reading}",
        "yes": "Yes.",
        "heads": ("# Ning's record", "## Constraints", "## Tasks"),
    },
    "zh": {
        "first": "2.0 之前别把公开接口改坏了。",
        "task": "订单列表加上分页。",
        "reading": "2.0 发布之前，响应里的字段不删、不改名、不改类型；可以加新字段。",
        "correction": "改名可以，旧名字在 2.0 之前要一直能用。",
        "new_reading": "2.0 发布之前，响应里的字段不删、不改类型；"
        "要改名，旧名字必须继续返回同样的值。",
        "ask": "我这样理解：[C-1 v1] {reading} 对吗？",
        "restate": "我这样理解：{reading}",
        "yes": "认可",
        "heads": ("# 阿宁的记录", "## 约束", "## 任务"),
    },
}


def _body(case: dict, quotes: list[str], reading: str) -> str:
    title, constraints, tasks = case["heads"]
    words = " ".join(f"「{q}」" for q in quotes)
    return (
        f"{title}\n\n{constraints}\n\n### C-1 · constraint · active\n\n- Words: {words}\n"
        f"- Reading (inference, likely): {reading}\n- Relations: limits T-1.\n"
        "- Held by: none (a standing rule)\n\n"
        f"{tasks}\n\n### T-1 · task · active\n\n- Words: 「{case['task']}」\n"
        "- Relations: limited by C-1.\n"
    )


def projections(language: str) -> dict[str, list[str]]:
    """The projection at each step the case shows: first, after the correction, after confirming."""
    case = CASES[language]
    with tempfile.TemporaryDirectory() as folder:
        ledgers, body = Ledgers(folder), Path(folder) / "record.md"

        def run(minute: int) -> list[str]:
            return project(body, ledgers, name=NAME).text.splitlines()

        ledgers.add(words=[said(case["first"], 1, "w1"), said(case["task"], 2, "w2")])
        body.write_text(_body(case, [case["first"]], case["reading"]), encoding="utf-8")
        adopt(ledgers, body, at(3))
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
        change(
            ledgers,
            body,
            id="C-1",
            fields=["Words=" + " ".join(f"「{q}」" for q in quotes)],
            by={"person": True},
            now=at(7),
        )
        read(
            ledgers,
            body,
            id="C-1",
            text=case["new_reading"],
            by={"person": True},
            now=at(7),
        )
        restated = case["restate"].format(reading=case["new_reading"])
        ledgers.add(
            questions=[shown(restated, 8, "r2", kind="restatement")],
            words=[said(case["yes"], 9, "t1")],
        )
        steps["confirmed"] = run(10)
        return steps


def fenced(text: str, tag: str) -> list[str]:
    """The fenced blocks of one tag, in order, without their fences."""
    found, current, kind = [], None, ""
    for line in text.splitlines():
        if line.startswith("```"):
            if current is None:
                kind, current = line.strip()[3:], []
            else:
                if kind == tag:
                    found.append("\n".join(current) + ("\n" if current else ""))
                current = None
        elif current is not None:
            current.append(line)
    return found


def blocks(case_text: str) -> list[list[str]]:
    """The case's projection blocks, in order: every fenced `text` block."""
    found, current = [], None
    for line in case_text.splitlines():
        if line.startswith("```"):
            if current is None:
                current = []
                in_text = line.strip() == "```text"
                current.append("text" if in_text else "other")
            else:
                if current[0] == "text":
                    found.append(current[1:])
                current = None
        elif current is not None:
            current.append(line)
    return found


def problems(case_text: str, steps: dict[str, list[str]]) -> list[str]:
    """What the case gets wrong: a block missing, a block out of order, or a line that differs.

    Each step must be its own block: the first carries the projection's three header lines and then
    every line; the others carry exactly the lines after the header. A line the case adds or drops
    is named, and a step with no block of its own is named, so a stale line fails as surely as a
    missing step."""
    found = blocks(case_text)
    order = list(steps)

    def body(step: str) -> list[str]:
        return steps[step] if step == "first" else steps[step][3:]

    gaps, cursor = [], 0
    for step in order:
        expected = body(step)
        if cursor >= len(found):
            gaps.append(f"{step}: no projection block")
            continue
        block = found[cursor]
        if block == expected:
            cursor += 1
            continue
        if block in (body(later) for later in order[order.index(step) + 1 :]):
            gaps.append(f"{step}: no projection block")
            continue
        cursor += 1
        for number, (want, got) in enumerate(zip(expected, block, strict=False)):
            if want != got:
                gaps.append(f"{step} line {number + 1}: expected {want!r}, the case shows {got!r}")
                break
        if len(block) != len(expected):
            gaps.append(f"{step}: {len(block)} lines, expected {len(expected)}")
    if cursor < len(found):
        gaps.append(f"{len(found)} projection blocks, expected {len(order)}")
    return gaps


class GuideFiles(unittest.TestCase):
    def test_both_languages_hold_the_same_files(self):
        names = {lang: sorted(p.name for p in (DOCS / lang).iterdir()) for lang in LANGUAGES}
        self.assertEqual(names["en"], names["zh"])
        self.assertLessEqual({"guide.md", "case.md"}, set(names["en"]))

    def test_the_readme_points_to_the_guides_for_installing_and_use(self):
        """The install steps live in the guides only; the README's section is the links."""
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        headings = [line for line in readme.splitlines() if line.startswith("#")]
        self.assertEqual(
            headings,
            ["# Symphron", "## Install and use", "## Run the tests", "## License"],
        )
        section = readme.split("## Install and use\n", 1)[1].split("\n## ", 1)[0]
        self.assertEqual(
            section,
            "\nThe guide covers what Symphron solves, installing it from a release tag, writing a"
            " record, daily\nuse, destinations, measuring the effect and"
            " uninstalling: [English](docs/en/guide.md), [中文](docs/zh/guide.md).\n"
            "A worked case follows one instruction through a correction, a compaction and a switch"
            " of agent:\n[English](docs/en/case.md), [中文](docs/zh/case.md).\n",
        )

    def test_a_guide_names_no_version(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                text = (DOCS / language / "guide.md").read_text(encoding="utf-8")
                self.assertEqual(
                    re.findall(r"(?<![\d.])\d+\.\d+(?:\.\d+)?(?![\d.])", text),
                    ["2.0", "2.0"],
                )
                self.assertIn("CHANGELOG.md", text)

    def test_each_guide_names_the_line_suffix_removed_from_a_prompt_path(self):
        phrases = {
            "en": "a trailing `:line` or `:line:column` removed",
            "zh": "结尾的 `:行号` 或 `:行号:列号` 会被去掉",
        }
        for language, phrase in phrases.items():
            with self.subTest(language=language):
                text = (DOCS / language / "guide.md").read_text(encoding="utf-8")
                self.assertIn(phrase, text)

    def test_the_readmes_and_guides_name_the_destinations_section(self):
        pages = {
            ROOT / "README.md": "destinations",
            DOCS / "en" / "README.md": "destinations",
            DOCS / "zh" / "README.md": "目的地",
        }
        for page, phrase in pages.items():
            with self.subTest(page=str(page.relative_to(ROOT))):
                self.assertIn(phrase, page.read_text(encoding="utf-8"))
        headings = {"en": "## Destinations", "zh": "## 目的地"}
        for language, heading in headings.items():
            with self.subTest(language=language):
                text = (DOCS / language / "guide.md").read_text(encoding="utf-8")
                self.assertIn(heading + "\n", text)
        en = (DOCS / "en" / "guide.md").read_text(encoding="utf-8")
        section = en.split("## Destinations\n", 1)[1].split("\n## ", 1)[0]
        for phrase in (
            "symphron destination set",
            "symphron destination list",
            "acknowledgement rule",
            "symphron record status",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, section)

    def test_each_guide_points_to_the_generated_convention(self):
        headings = {"en": "## Daily use", "zh": "## 平时怎么用"}
        for language, heading in headings.items():
            with self.subTest(language=language):
                text = (DOCS / language / "guide.md").read_text(encoding="utf-8")
                section = text.split(heading + "\n", 1)[1].split("\n## ", 1)[0]
                self.assertIn("symphron convention", section)

    def test_each_case_uses_the_restatement_phrases_and_question_form_from_the_conventions(self):
        rules = conventions()
        form = rules["question_form"].replace("<ID>", "C-1").replace("<N>", "1")
        for language in LANGUAGES:
            with self.subTest(language=language):
                for key in ("ask", "restate"):
                    line = CASES[language][key]
                    self.assertTrue(
                        any(line.startswith(phrase) for phrase in rules["restatement_phrases"]),
                        line,
                    )
                self.assertIn(form, CASES[language]["ask"])

    def test_each_guide_states_the_supported_platforms(self):
        statements = {
            "en": "Symphron supports macOS (Apple silicon) and Linux (x64 and arm64); "
            "other platforms, including Windows, are not supported.",
            "zh": "Symphron 支持 macOS（Apple 芯片）和 Linux（x64、arm64）；"
            "其他平台（包括 Windows）不支持。",
        }
        for language, statement in statements.items():
            with self.subTest(language=language):
                text = (DOCS / language / "guide.md").read_text(encoding="utf-8")
                self.assertIn(statement, text)

    def test_every_relative_link_resolves(self):
        for page in sorted(DOCS.rglob("*.md")):
            for target in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
                if target.startswith(("http://", "https://", "#")):
                    continue
                with self.subTest(page=str(page.relative_to(ROOT)), target=target):
                    self.assertTrue((page.parent / target.split("#")[0]).resolve().is_file())


class SampleBodies(unittest.TestCase):
    def test_each_case_shows_the_generated_body_adopt_writes(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                text = (DOCS / language / "case.md").read_text(encoding="utf-8")
                sample = fenced(text, "markdown")[0]
                with tempfile.TemporaryDirectory() as folder:
                    ledgers, body = Ledgers(folder), Path(folder) / "record.md"
                    body.write_text(sample, encoding="utf-8")
                    adopt(ledgers, body, at(3))
                    self.assertEqual(body.read_text(encoding="utf-8"), sample)
                    self.assertEqual(body_defects(parse_body(sample), body), [])

    def test_each_guide_sample_has_no_body_defects(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                text = (DOCS / language / "guide.md").read_text(encoding="utf-8")
                sample = fenced(text, "markdown")[0]
                with tempfile.TemporaryDirectory() as folder:
                    body = Path(folder) / "record.md"
                    body.write_text(sample, encoding="utf-8")
                    self.assertEqual(body_defects(parse_body(sample), body), [])


class CaseProjections(unittest.TestCase):
    def test_each_case_shows_what_the_projection_prints(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                text = (DOCS / language / "case.md").read_text(encoding="utf-8")
                self.assertEqual(problems(text, projections(language)), [])

    def test_a_changed_projection_line_is_named(self):
        steps = projections("en")
        text = (DOCS / "en" / "case.md").read_text(encoding="utf-8")
        shown = steps["confirmed"][3:]
        line = next(line for line in shown if line.startswith("- C-1 "))
        changed = line + " (edited)"
        edited = text.replace(line, changed)
        number = shown.index(line) + 1
        expected = f"confirmed line {number}: expected {line!r}, the case shows {changed!r}"
        self.assertEqual(problems(edited, steps), [expected])

    def test_a_block_left_out_of_its_step_is_named(self):
        steps = projections("en")
        text = (DOCS / "en" / "case.md").read_text(encoding="utf-8")
        block = "```text\n" + "\n".join(steps["corrected"][3:]) + "\n```\n"
        self.assertEqual(text.count(block), 1)
        found = problems(text.replace(block, ""), steps)
        self.assertEqual(found, ["corrected: no projection block"])

    def test_the_corrected_step_block_is_its_whole_projection(self):
        text = (DOCS / "en" / "case.md").read_text(encoding="utf-8")
        self.assertEqual(
            blocks(text)[1],
            [
                "## Constraints",
                "- C-1 「Until 2.0, don't break the public API.」",
                "## Tasks",
                "- T-1 「Add paging to the order list.」 (limited by C-1)",
            ],
        )


if __name__ == "__main__":
    unittest.main()
