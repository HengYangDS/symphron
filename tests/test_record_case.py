"""Records told apart under letter case, and a scope spelled as the disk holds it; invented paths
only."""

import datetime as dt
import os
import unittest
from pathlib import Path

from test_record_in_force import Case

from symphron.delivery import handle
from symphron.record import ConfigFault, records
from symphron.record import config as config_module


class NamesAndLedgers(Case):
    def two_records(self, first, second, ledgers=None):
        lines = []
        for name, root in ((first, self.inside), (second, self.outside)):
            lines += [
                "[[record]]",
                f'name = "{name}"',
                f'body = "{self.body}"',
                f'scope = ["{root}"]',
            ]
            if ledgers is not None:
                lines.append(f'ledgers = "{ledgers[name]}"')
            lines += ['until = "2099-12-31"', ""]
        return "\n".join(lines) + "\n"

    def test_two_records_whose_names_differ_only_in_case_are_refused(self):
        text = self.two_records("NOTES", "notes")
        with self.assertRaises(ConfigFault) as raised:
            records(self.home, dt.date(2031, 1, 2), text)
        self.assertIn("notes", str(raised.exception))

    def test_two_records_whose_ledgers_differ_only_in_case_are_refused(self):
        text = self.two_records(
            "first",
            "second",
            {
                "first": self.home / "records" / "Shared",
                "second": self.home / "records" / "shared",
            },
        )
        with self.assertRaises(ConfigFault) as raised:
            records(self.home, dt.date(2031, 1, 2), text)
        self.assertIn("first", str(raised.exception))
        self.assertIn("second", str(raised.exception))

    def test_default_ledgers_taken_through_a_symlink_are_not_shared(self):
        (self.home / "records").mkdir(parents=True, exist_ok=True)
        shared = self.home / "records" / "shared"
        shared.mkdir()
        os.symlink(shared, self.home / "records" / "a")
        text = (
            "[[record]]\n"
            'name = "a"\n'
            f'body = "{self.body}"\n'
            f'scope = ["{self.inside}"]\n'
            'until = "2099-12-31"\n'
            "\n"
            "[[record]]\n"
            'name = "b"\n'
            f'body = "{self.body}"\n'
            f'scope = ["{self.outside}"]\n'
            f'ledgers = "{shared}"\n'
            'until = "2099-12-31"\n'
        )
        with self.assertRaises(ConfigFault) as raised:
            records(self.home, dt.date(2031, 1, 2), text)
        self.assertIn("a", str(raised.exception))
        self.assertIn("b", str(raised.exception))

    def test_init_refuses_a_name_another_record_holds_in_other_case(self):
        self.write_config(scope=[self.outside], name="notes")
        before = (self.home / "config.toml").read_text(encoding="utf-8")
        code, out = self.run_cli(
            "record",
            "init",
            "--body",
            str(self.body),
            "--scope",
            str(self.inside),
            "--until",
            "2099-12-31",
            "--name",
            "NOTES",
        )
        self.assertNotEqual(code, 0)
        self.assertIn("two records are named", out)
        self.assertEqual((self.home / "config.toml").read_text(encoding="utf-8"), before)


class ConfigChecks(Case):
    def table(self, **fields):
        lines = ["[[record]]"]
        for key, value in fields.items():
            lines.append(f"{key} = {value}")
        return "\n".join(lines) + "\n"

    def test_a_body_or_scope_or_ledgers_that_is_relative_is_refused(self):
        base = {
            "name": '"invented"',
            "body": f'"{self.body}"',
            "scope": f'["{self.inside}"]',
            "until": '"2099-12-31"',
        }
        cases = {
            "body": base | {"body": '"record.md"'},
            "ledgers": base | {"ledgers": '"records"'},
        }
        for field, fields in cases.items():
            with self.subTest(field=field):
                with self.assertRaises(ConfigFault) as raised:
                    records(self.home, dt.date(2031, 1, 2), self.table(**fields))
                self.assertIn(f"`{field}` that is not an absolute path", str(raised.exception))
        with self.assertRaises(ConfigFault) as raised:
            records(
                self.home,
                dt.date(2031, 1, 2),
                self.table(
                    name='"invented"',
                    body=f'"{self.body}"',
                    scope='["relative"]',
                    until='"2099-12-31"',
                ),
            )
        self.assertIn("`scope` that is not an absolute path", str(raised.exception))

    def test_a_missing_body_or_until_is_refused(self):
        with self.assertRaises(ConfigFault) as raised:
            records(
                self.home,
                dt.date(2031, 1, 2),
                self.table(name='"invented"', scope=f'["{self.inside}"]', until='"2099-12-31"'),
            )
        self.assertIn("needs `body`", str(raised.exception))
        for until in ('""', '"2099-13-40"', "2099"):
            with self.subTest(until=until):
                with self.assertRaises(ConfigFault) as raised:
                    records(
                        self.home,
                        dt.date(2031, 1, 2),
                        self.table(
                            name='"invented"',
                            body=f'"{self.body}"',
                            scope=f'["{self.inside}"]',
                            until=until,
                        ),
                    )
                self.assertIn("needs `until`", str(raised.exception))
        with self.assertRaises(ConfigFault) as raised:
            records(
                self.home,
                dt.date(2031, 1, 2),
                self.table(name='"invented"', body=f'"{self.body}"', scope=f'["{self.inside}"]'),
            )
        self.assertIn("needs `until`", str(raised.exception))

    def test_a_record_with_no_scope_and_no_ids_is_refused(self):
        with self.assertRaises(ConfigFault) as raised:
            records(
                self.home,
                dt.date(2031, 1, 2),
                self.table(name='"invented"', body=f'"{self.body}"', until='"2099-12-31"'),
            )
        self.assertIn("needs `scope`", str(raised.exception))
        for scope in ("[]", '"x"'):
            with self.subTest(scope=scope):
                with self.assertRaises(ConfigFault) as raised:
                    records(
                        self.home,
                        dt.date(2031, 1, 2),
                        self.table(
                            name='"invented"',
                            body=f'"{self.body}"',
                            scope=scope,
                            until='"2099-12-31"',
                        ),
                    )
                self.assertIn("not a list of directories", str(raised.exception))

    def test_a_budget_that_is_not_a_positive_number_is_refused(self):
        for budget in ("0", "-5", "true", '"80"'):
            with self.subTest(budget=budget):
                with self.assertRaises(ConfigFault) as raised:
                    records(
                        self.home,
                        dt.date(2031, 1, 2),
                        self.table(
                            name='"invented"',
                            body=f'"{self.body}"',
                            scope=f'["{self.inside}"]',
                            budget=budget,
                            until='"2099-12-31"',
                        ),
                    )
                self.assertIn("positive number", str(raised.exception))

    def test_ids_that_are_not_lists_of_names_are_refused(self):
        for field in ("sessions", "conversations"):
            for value in ('"one"', '["bad id"]', "[5]"):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ConfigFault) as raised:
                        records(
                            self.home,
                            dt.date(2031, 1, 2),
                            self.table(
                                name='"invented"',
                                body=f'"{self.body}"',
                                until='"2099-12-31"',
                                **{field: value},
                            ),
                        )
                    self.assertIn(f"not a list of {field[:-1]}", str(raised.exception))

    def test_a_record_key_that_is_not_a_list_of_tables_is_refused(self):
        for text in ('record = "x"\n', "record = [1]\n"):
            with self.subTest(text=text):
                with self.assertRaises(ConfigFault) as raised:
                    records(self.home, dt.date(2031, 1, 2), text)
                self.assertIn("must be a list of [[record]] tables", str(raised.exception))


class DiskSpelling(Case):
    def test_a_scope_typed_in_another_case_takes_the_disks_spelling(self):
        projects = self.root / "Projects"
        projects.mkdir()
        if not (self.root / "projects").exists():
            self.skipTest("this disk tells letter case apart")
        on_disk = Path(os.path.realpath(projects))
        self.assertEqual(config_module.real(str(self.root / "projects")), on_disk)
        self.write_config(scope=[str(self.root / "projects")])
        (record,) = records(self.home, dt.date(2031, 1, 2))
        self.assertEqual(record["scope"], [on_disk])
        self.assertIsNotNone(handle(self.prompt(projects), self.home, today="2031-01-02"))


if __name__ == "__main__":
    unittest.main()
