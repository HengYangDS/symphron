"""Hook stdin edge cases the third audit found."""

import io
import sys
import unittest
from contextlib import redirect_stdout
from unittest import mock

from test_hook import HookCase

from symphron.cli import main


class HookStdin(HookCase):
    def test_a_closed_stdin_exits_zero(self):
        printed = io.StringIO()
        with mock.patch.object(sys, "stdin", None), redirect_stdout(printed):
            self.assertEqual(main(["hook", "claude-code"]), 0)
        self.assertEqual(printed.getvalue(), "")

    def test_a_stdin_that_cannot_be_read_exits_zero(self):
        class Unreadable:
            def read(self):
                raise OSError("bad file descriptor")

        printed = io.StringIO()
        with mock.patch.object(sys, "stdin", Unreadable()), redirect_stdout(printed):
            self.assertEqual(main(["hook", "claude-code"]), 0)
        self.assertEqual(printed.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
