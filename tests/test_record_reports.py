"""A record's state and its extend command: every defect the product reports rather than crashes
on, and the rule it holds across both entry points that read the same configuration; on invented
records only."""

import json
import unittest

from test_record_in_force import BODY, SESSION, Case

from symphron.delivery import handle


class DefectsFoundByReview(Case):
    """Each test names a state the product must report rather than crash on, or a rule it must
    hold across both entry points that read the same configuration."""

    def test_a_body_that_is_not_utf8_is_reported(self):
        self.write_config(scope=[self.inside])
        self.body.write_bytes(b"\xff\xfe")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("cannot be read", out)

    def test_a_body_the_grammar_refuses_is_reported(self):
        self.write_config(scope=[self.inside])
        self.body.write_text(BODY + "### not a heading the grammar knows\n", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("cannot be read", out)

    def test_a_status_ledger_that_is_not_an_object_is_skipped(self):
        self.write_config(scope=[self.inside])
        folder = self.home / "records" / "invented" / "status"
        folder.mkdir(parents=True)
        (folder / "s.json").write_text("[]", encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("ledger update: none", out)

    def test_two_scopes_of_one_init_that_overlap_are_refused(self):
        code, out = self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(self.root),
            "--scope",
            str(self.inside),
            "--until",
            "2099-12-31",
        )
        self.assertNotEqual(code, 0)
        self.assertIn("overlap", out.lower())
        self.assertFalse((self.home / "config.toml").exists())

    def test_a_relative_scope_in_a_hand_written_config_is_refused_by_both(self):
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            'scope = ["relative/dir"]\nuntil = "2099-12-31"\n',
            encoding="utf-8",
        )
        code, out = self.run_cli("record", "status")
        self.assertNotEqual(code, 0)
        self.assertIn("absolute", out)
        output = handle(self.prompt(self.inside), self.home, today="2026-12-10")
        self.assertIn("absolute", json.dumps(output, ensure_ascii=False))

    def test_an_unquoted_date_in_a_hand_written_config_is_accepted_by_both(self):
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.inside}"]\nuntil = 2031-06-30\n',
            encoding="utf-8",
        )
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("2031-06-30", out)
        self.assertIsNotNone(handle(self.prompt(self.inside), self.home, today="2026-12-10"))

    def test_a_path_with_a_newline_is_escaped_and_the_config_stays_readable(self):
        weird = self.root / "new\nline"
        weird.mkdir()
        self.write_config(scope=[self.inside])
        code, out = self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(weird),
            "--until",
            "2099-12-31",
            "--name",
            "second",
        )
        self.assertEqual(code, 0, out)
        code, again = self.run_cli("record", "status")
        self.assertEqual(code, 0, again)
        self.assertIn("second", again)

    def test_a_ledgers_folder_that_is_a_file_leaves_the_config_alone(self):
        (self.home / "records").mkdir()
        (self.home / "records" / self.body.stem).write_text("not a folder", encoding="utf-8")
        code, out = self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(self.inside),
            "--until",
            "2099-12-31",
        )
        self.assertNotEqual(code, 0)
        self.assertIn("cannot be created", out)
        self.assertFalse((self.home / "config.toml").exists())

    def test_status_reports_the_last_delivery_size_and_the_carriers(self):
        self.write_config(scope=[self.inside])
        handle(self.prompt(self.inside), self.home, today="2026-12-10")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("characters", out)
        self.assertIn("carriers: claude-code", out)

    def test_a_prompt_only_delivery_names_its_agent_as_a_carrier(self):
        """A prompt delivery writes no status file; the delivery itself is what says which agent
        received the projection, so the status never answers "none" for a record in use."""
        from symphron.delivery import handle_hermes

        self.write_config(scope=[self.inside])
        handle_hermes(
            {"hook_event_name": "pre_llm_call", "session_id": SESSION, "cwd": str(self.inside)},
            self.home,
            today="2026-12-10",
        )
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("carriers: hermes", out)

    def test_a_record_nothing_served_names_no_carrier(self):
        self.write_config(scope=[self.inside])
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("carriers: none", out)

    def test_status_names_the_command_that_extends_an_expired_record(self):
        self.write_config(scope=[self.inside], until="2020-01-01")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        self.assertIn("expired", out)
        self.assertIn("--until", out)

    def test_the_command_status_names_extends_the_record_in_one_run(self):
        self.write_config(scope=[self.inside], until="2020-01-01")
        config = self.home / "config.toml"
        before = config.read_text(encoding="utf-8")
        code, out = self.run_cli("record", "status")
        self.assertEqual(code, 0, out)
        line = next(text for text in out.splitlines() if "later end date" in text)
        extend = line.split("run `symphron ", 1)[1].split("`", 1)[0]
        arguments = [part.replace("<YYYY-MM-DD>", "2099-12-31") for part in extend.split()]
        self.assertEqual(arguments[:2], ["record", "extend"])
        code, again = self.run_cli(*arguments)
        self.assertEqual(code, 0, again)
        self.assertIn("until: 2099-12-31 (in force)", again)
        self.assertEqual(
            config.read_text(encoding="utf-8"),
            before.replace('until = "2020-01-01"', 'until = "2099-12-31"'),
        )

    def test_extending_leaves_every_other_record_alone(self):
        self.write_config(scope=[self.inside], until="2020-01-01")
        second = self.root / "second"
        second.mkdir()
        with (self.home / "config.toml").open("a", encoding="utf-8") as config:
            config.write(
                f'\n[[record]]\nname = "other"\nbody = "{self.body}"\n'
                f'scope = ["{second}"]\nuntil = "2030-01-01"\n'
            )
        code, out = self.run_cli("record", "extend", "--name", "invented", "--until", "2099-12-31")
        self.assertEqual(code, 0, out)
        code, status = self.run_cli("record", "status")
        self.assertIn("until: 2099-12-31 (in force)", status)
        self.assertIn("until: 2030-01-01 (in force)", status)

    def test_extend_refuses_a_name_no_record_holds(self):
        self.write_config(scope=[self.inside], until="2020-01-01")
        code, out = self.run_cli("record", "extend", "--name", "missing", "--until", "2099-12-31")
        self.assertNotEqual(code, 0)
        self.assertIn("missing", out)

    def test_extend_finds_the_until_line_written_above_the_name(self):
        (self.home / "config.toml").write_text(
            f'[[record]]\nuntil = "2020-01-01"\nname = "invented"\nbody = "{self.body}"\n'
            f'scope = ["{self.inside}"]\n',
            encoding="utf-8",
        )
        code, out = self.run_cli("record", "extend", "--name", "invented", "--until", "2099-12-31")
        self.assertEqual(code, 0, out)
        written = (self.home / "config.toml").read_text(encoding="utf-8")
        self.assertIn('until = "2099-12-31"', written)
        self.assertNotIn('until = "2020-01-01"', written)

    def test_extend_refuses_a_date_that_has_already_passed(self):
        self.write_config(scope=[self.inside], until="2020-01-01")
        before = (self.home / "config.toml").read_text(encoding="utf-8")
        code, out = self.run_cli("record", "extend", "--name", "invented", "--until", "2020-02-01")
        self.assertNotEqual(code, 0)
        self.assertIn("passed", out)
        self.assertEqual((self.home / "config.toml").read_text(encoding="utf-8"), before)

    def test_an_extend_that_would_put_one_session_under_two_records_is_refused(self):
        self.write_config(scope=[self.inside], sessions=[SESSION], until="2020-01-01")
        with (self.home / "config.toml").open("a", encoding="utf-8") as config:
            config.write(
                f'\n[[record]]\nname = "other"\nbody = "{self.body}"\n'
                f'sessions = ["{SESSION}"]\nuntil = "2030-01-01"\n'
            )
        before = (self.home / "config.toml").read_text(encoding="utf-8")
        code, out = self.run_cli("record", "extend", "--name", "invented", "--until", "2099-12-31")
        self.assertNotEqual(code, 0)
        self.assertIn("both in force", out)
        self.assertEqual((self.home / "config.toml").read_text(encoding="utf-8"), before)


if __name__ == "__main__":
    unittest.main()
