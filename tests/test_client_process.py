"""A conversation id names only the sessions of the client the host started: a client started by a
client of the conversation inherits the id and is not served through it; on invented records
only."""

import os
import sys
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

    def test_a_session_the_record_names_by_its_own_id_is_served(self):
        output, _ = self.prompt(frozenset({MARKER}), record_sessions=(SECOND,))
        self.assertIn("additionalContext", output["hookSpecificOutput"])

    def test_no_environment_is_read_when_no_record_lists_the_conversation(self):
        self.configure(sessions=(SECOND,))
        self.write(SECOND, [said("Keep the public API unchanged.", "u-1", session=SECOND)])
        with (
            mock.patch.dict(os.environ, {"CLAUDE_CODE_HOST_SESSION_ID": CONVERSATION}),
            mock.patch(READER) as reader,
        ):
            self.run_hook("UserPromptSubmit", session=SECOND)
        reader.assert_not_called()


@unittest.skipUnless(sys.platform == "darwin", "the reader is written for macOS only")
class EnvironmentNames(unittest.TestCase):
    def test_this_process_s_environment_is_read_by_its_id(self):
        self.assertIn("PATH", incremental._environment_names(os.getpid()))

    def test_a_process_that_does_not_exist_reads_as_unknown(self):
        self.assertIsNone(incremental._environment_names(2**22 + 1))


if __name__ == "__main__":
    unittest.main()
