"""The two skills the install ships: the plan, the apply, the check and the uninstall over
invented homes."""

import unittest

from install_case import InstallCase

from symphron.install import (
    apply,
    apply_result,
    check,
    check_result,
    plan,
    skill_text,
    uninstall,
)

SKILLS = ("symphron-record", "symphron-closeout")
FOLDERS = {"claude-code": ".claude/skills", "codex": ".codex/skills", "hermes": ".hermes/skills"}


class Skills(InstallCase):
    def skill_path(self, agent, name):
        return self.home / FOLDERS[agent] / name / "SKILL.md"

    def skills_of(self, report, agent):
        return next(a for a in report.agents if a.name == agent).skills

    def test_a_plan_reports_the_skills_of_each_present_agent(self):
        report = plan(self.home)
        would_write = {name: "would write" for name in SKILLS}
        self.assertEqual(self.skills_of(report, "claude-code"), would_write)
        self.assertEqual(self.skills_of(report, "codex"), would_write)
        self.assertEqual(self.skills_of(report, "hermes"), {name: "absent" for name in SKILLS})
        self.assertFalse((self.home / ".claude/skills").exists())

    def test_an_apply_writes_the_packaged_text_for_each_present_agent(self):
        apply(self.home, self.state)
        for agent in ("claude-code", "codex"):
            for name in SKILLS:
                with self.subTest(agent=agent, skill=name):
                    path = self.skill_path(agent, name)
                    self.assertEqual(path.read_text(encoding="utf-8"), skill_text(name))
        self.assertFalse((self.home / ".hermes/skills").exists())

    def test_each_skill_names_itself_and_calls_only_the_command(self):
        for name in SKILLS:
            with self.subTest(skill=name):
                text = skill_text(name)
                lines = text.splitlines()
                self.assertEqual(lines[0], "---")
                self.assertEqual(lines[1], f"name: {name}")
                self.assertTrue(lines[2].startswith("description: "))
                self.assertEqual(lines.index("---", 1), 3)
                self.assertIn("symphron ", text)
                self.assertNotIn("python", text.lower())
                self.assertNotIn("`/", text)

    def test_a_different_skill_is_reported_replaced_and_restored(self):
        path = self.skill_path("claude-code", "symphron-record")
        path.parent.mkdir(parents=True)
        path.write_text("Older guidance.\n", encoding="utf-8")
        report = plan(self.home)
        self.assertEqual(self.skills_of(report, "claude-code")["symphron-record"], "would replace")
        apply(self.home, self.state)
        self.assertEqual(path.read_text(encoding="utf-8"), skill_text("symphron-record"))
        uninstall(self.state, self.home)
        self.assertEqual(path.read_text(encoding="utf-8"), "Older guidance.\n")

    def test_an_uninstall_removes_the_skill_files_and_folders_it_created(self):
        apply(self.home, self.state)
        uninstall(self.state, self.home)
        for agent in ("claude-code", "codex"):
            for name in SKILLS:
                with self.subTest(agent=agent, skill=name):
                    self.assertFalse(self.skill_path(agent, name).exists())
                    self.assertFalse(self.skill_path(agent, name).parent.exists())
            self.assertFalse((self.home / FOLDERS[agent]).exists())
        self.assertEqual(self.runs(), [])

    def test_an_uninstall_keeps_a_skill_folder_that_was_there_before(self):
        kept = self.skill_path("claude-code", "symphron-record").parent
        kept.mkdir(parents=True)
        apply(self.home, self.state)
        uninstall(self.state, self.home)
        self.assertTrue(kept.exists())
        self.assertFalse(self.skill_path("claude-code", "symphron-closeout").parent.exists())

    def test_an_unreadable_skill_is_refused_without_rolling_back_the_rest(self):
        path = self.skill_path("claude-code", "symphron-record")
        path.mkdir(parents=True)
        self.assertEqual(
            self.skills_of(plan(self.home), "claude-code")["symphron-record"], "refused"
        )
        result = apply_result(apply(self.home, self.state))
        self.assertEqual(result.state, "waiting")
        line = next(item for item in result.fields if item.value.startswith(str(path)))
        self.assertIn("— refused:", line.value)
        for agent in ("claude-code", "codex"):
            with self.subTest(agent=agent):
                other = self.skill_path(agent, "symphron-closeout")
                self.assertEqual(other.read_text(encoding="utf-8"), skill_text("symphron-closeout"))

    def test_a_refused_skill_write_is_forgotten_from_the_manifest(self):
        path = self.skill_path("claude-code", "symphron-record")
        path.parent.mkdir(parents=True)
        path.write_text("Older guidance.\n", encoding="utf-8")
        path.parent.chmod(0o500)
        self.addCleanup(lambda: path.parent.exists() and path.parent.chmod(0o700))
        report = apply(self.home, self.state)
        refused = [
            item for item in report.agents if item.name == "skill" and item.file == str(path)
        ]
        self.assertTrue(refused and refused[0].status.startswith("refused:"), refused)
        path.parent.chmod(0o700)
        path.unlink()
        uninstall(self.state, self.home)
        self.assertFalse(path.exists())

    def test_a_skill_the_person_edited_is_reported_and_kept(self):
        apply(self.home, self.state)
        path = self.skill_path("claude-code", "symphron-record")
        path.write_text(path.read_text(encoding="utf-8") + "\nMy note.\n", encoding="utf-8")
        report = uninstall(self.state, self.home)
        line = next(item for item in report.files if item.file == str(path))
        self.assertEqual(line.status, "mismatch")
        self.assertTrue(path.exists())

    def test_the_check_compares_each_installed_skill(self):
        apply(self.home, self.state)
        report = check(self.home, self.state)
        for agent in ("claude-code", "codex"):
            for name in SKILLS:
                with self.subTest(agent=agent, skill=name):
                    verdict = self.skills_of(report, agent)[name]
                    self.assertEqual(verdict.state, "matching")
                    self.assertEqual(verdict.file, str(self.skill_path(agent, name)))
        self.skill_path("claude-code", "symphron-record").write_text("Other.\n", encoding="utf-8")
        self.skill_path("codex", "symphron-closeout").unlink()
        report = check(self.home, self.state)
        self.assertEqual(
            self.skills_of(report, "claude-code")["symphron-record"].state, "different"
        )
        self.assertEqual(self.skills_of(report, "codex")["symphron-closeout"].state, "absent")
        self.assertEqual(check_result(report).state, "waiting")

    def test_a_skill_folder_blocked_by_a_file_is_refused_without_rolling_back_the_rest(self):
        (self.home / ".codex/skills").write_text("not a folder\n", encoding="utf-8")
        report = apply(self.home, self.state)
        refused = [
            item
            for item in report.agents
            if item.name == "skill" and item.file.startswith(str(self.home / ".codex/skills"))
        ]
        self.assertTrue(refused)
        self.assertTrue(all(item.status.startswith("refused:") for item in refused), refused)
        for name in SKILLS:
            with self.subTest(skill=name):
                path = self.skill_path("claude-code", name)
                self.assertEqual(path.read_text(encoding="utf-8"), skill_text(name))


if __name__ == "__main__":
    unittest.main()
