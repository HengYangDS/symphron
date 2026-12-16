"""A path holding a NUL byte is a configuration fault or no directory, never a ValueError."""

from datetime import date

import test_hook

from symphron.record import ConfigFault, records


class NulPath(test_hook.HookCase):
    def write_config(self, body="/tmp/record.md", scope="/tmp"):
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{body}"\nscope = ["{scope}"]\n'
            'until = "2099-12-31"\n',
            encoding="utf-8",
        )

    def test_a_record_path_holding_a_nul_byte_is_a_fault(self):
        self.write_config(body="/tmp/a\\u0000b")
        with self.assertRaises(ConfigFault) as raised:
            records(self.home, date(2031, 1, 2))
        self.assertIn("body", str(raised.exception))

    def test_the_hook_names_the_fault_on_a_prompt(self):
        self.write_config(body="/tmp/a\\u0000b")
        output = self.run_hook("UserPromptSubmit")
        self.assertIn("cannot be used", output["systemMessage"])
        self.assertIn("body", output["systemMessage"])

    def test_a_working_directory_holding_a_nul_byte_serves_no_session(self):
        self.write_config()
        self.assertIsNone(self.run_hook("UserPromptSubmit", cwd="/tmp/a\x00b"))
