"""A conversation id names only the sessions of the client the host started: a client started by a
client of the conversation inherits the id and is not served through it; on invented records
only."""

import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from test_ledger_reach import CONVERSATION, SECOND, Reach, said

from symphron.extraction import incremental

READER = "symphron.extraction.incremental._environment_names"
MARKER = "CLAUDE_CODE_CHILD_SESSION"


class ClientProcess(Reach):
    def prompt(self, names, *, pid="4242", record_sessions=()):
        self.configure(sessions=record_sessions, conversations=(CONVERSATION,))
        self.write(SECOND, [said("Keep the public API unchanged.", "u-1", session=SECOND)])
        stated = {"CLAUDE_CODE_HOST_SESSION_ID": CONVERSATION}
        if pid is not None:
            stated["CLAUDE_PID"] = pid
        with (
            mock.patch.dict(os.environ, stated),
            mock.patch(READER, return_value=names) as reader,
        ):
            if pid is None:
                os.environ.pop("CLAUDE_PID", None)
            return self.run_hook("UserPromptSubmit", session=SECOND), reader

    def deliveries(self):
        log = self.ledgers / "deliveries.jsonl"
        return log.read_text(encoding="utf-8").splitlines() if log.exists() else []

    def test_a_client_started_by_a_client_of_the_conversation_is_not_served(self):
        output, reader = self.prompt(frozenset({MARKER, "PATH"}))
        self.assertIsNone(output)
        self.assertEqual(self.deliveries(), [])
        reader.assert_called_once_with(4242)

    def test_a_child_client_s_end_of_turn_stores_nothing(self):
        self.prompt(frozenset({MARKER}))
        with (
            mock.patch.dict(
                os.environ, {"CLAUDE_CODE_HOST_SESSION_ID": CONVERSATION, "CLAUDE_PID": "4242"}
            ),
            mock.patch(READER, return_value=frozenset({MARKER})),
        ):
            self.assertIsNone(self.run_hook("Stop", session=SECOND))
        self.assertEqual(self.words(), [])

    def test_the_client_the_host_started_is_served(self):
        output, _ = self.prompt(frozenset({"PATH"}))
        self.assertIn("additionalContext", output["hookSpecificOutput"])
        self.assertEqual(len(self.deliveries()), 1)

    def test_a_client_whose_environment_cannot_be_read_is_served(self):
        output, _ = self.prompt(None)
        self.assertIn("additionalContext", output["hookSpecificOutput"])

    def test_a_client_that_states_no_process_id_is_served(self):
        output, reader = self.prompt(frozenset({MARKER}), pid=None)
        self.assertIn("additionalContext", output["hookSpecificOutput"])
        reader.assert_not_called()

    def test_a_session_the_record_names_by_its_own_id_is_served_without_a_read(self):
        output, reader = self.prompt(frozenset({MARKER}), record_sessions=(SECOND,))
        self.assertIn("additionalContext", output["hookSpecificOutput"])
        reader.assert_not_called()

    def test_a_process_id_in_other_digits_is_not_a_process_id(self):
        output, reader = self.prompt(frozenset({MARKER}), pid="\u00b2")
        self.assertIn("additionalContext", output["hookSpecificOutput"])
        reader.assert_not_called()

    def test_no_environment_is_read_when_no_record_lists_the_conversation(self):
        self.configure(sessions=(SECOND,))
        self.write(SECOND, [said("Keep the public API unchanged.", "u-1", session=SECOND)])
        with (
            mock.patch.dict(os.environ, {"CLAUDE_CODE_HOST_SESSION_ID": CONVERSATION}),
            mock.patch(READER) as reader,
        ):
            self.run_hook("UserPromptSubmit", session=SECOND)
        reader.assert_not_called()

    def test_no_environment_is_read_for_a_record_past_its_end(self):
        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f'conversations = ["{CONVERSATION}"]\nuntil = "2030-12-31"\n',
            encoding="utf-8",
        )
        with (
            mock.patch.dict(
                os.environ, {"CLAUDE_CODE_HOST_SESSION_ID": CONVERSATION, "CLAUDE_PID": "4242"}
            ),
            mock.patch(READER) as reader,
        ):
            self.assertIsNone(self.run_hook("UserPromptSubmit", session=SECOND))
        reader.assert_not_called()


def block(arguments, environment, path=b"/invented/client"):
    """A `KERN_PROCARGS2` block as the kernel lays it out."""
    count = len(arguments).to_bytes(4, sys.byteorder)
    words = b"".join(word + b"\0" for word in arguments + environment)
    return count + path + b"\0\0\0" + words + b"\0"


class TheBlock(unittest.TestCase):
    def test_names_come_from_the_environment_only(self):
        names = incremental._names_in(
            block([b"client", b"CLAUDE_CODE_CHILD_SESSION=1"], [b"PATH=/usr/bin", b"HOME=/h"])
        )
        self.assertEqual(names, frozenset({"PATH", "HOME"}))

    def test_a_value_holding_spaces_and_a_marker_is_one_variable(self):
        names = incremental._names_in(
            block([b"client"], [b"GREETING=hello CLAUDE_CODE_CHILD_SESSION=1"])
        )
        self.assertEqual(names, frozenset({"GREETING"}))

    def test_a_block_with_no_environment_reads_as_unknown(self):
        self.assertIsNone(incremental._names_in(block([b"sleep", b"20"], [])))

    def test_a_short_block_reads_as_unknown(self):
        self.assertIsNone(incremental._names_in(b"\0\0"))


@unittest.skipUnless(sys.platform == "darwin", "the reader is written for macOS only")
class EnvironmentNames(unittest.TestCase):
    def test_a_started_process_s_environment_is_read_by_its_id(self):
        child = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)", f"{MARKER}=1"],
            env={"PATH": os.environ.get("PATH", "/usr/bin"), "INVENTED_PROBE": "1"},
            stdin=subprocess.DEVNULL,
        )
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        names = None
        for _ in range(50):
            names = incremental._environment_names(child.pid)
            if names and "INVENTED_PROBE" in names:
                break
            time.sleep(0.02)
        if names is None:
            self.skipTest("this system does not show the interpreter's environment")
        # the interpreter's launcher adds names of its own when it starts the interpreter; an
        # argument shaped NAME=1 is not an environment name
        self.assertLessEqual({"PATH", "INVENTED_PROBE"}, names)
        self.assertNotIn(MARKER, names)

    def test_a_process_that_does_not_exist_reads_as_unknown(self):
        self.assertIsNone(incremental._environment_names(2**22 + 1))


if __name__ == "__main__":
    unittest.main()
