"""A record reaches every session it serves: the record's other sessions read after the turn's
own, a session named by its conversation id, one declared timeout, and `record init` declaring
sessions; on invented records only."""

import os
import tempfile
import tomllib
import unittest
from importlib import resources
from pathlib import Path
from unittest import mock

from test_ledger_reach import BODY, CONVERSATION, FIRST, SECOND, Reach, lines, said

from symphron.cli import main
from symphron.record import entries


class OtherSessions(Reach):
    def test_a_session_that_another_record_names_is_stored_by_that_record_alone(self):
        """The wider record read the session before the other named it, and reads it no more."""
        wide = f'[[record]]\nname = "invented"\nbody = "{self.body}"\nscope = ["/tmp"]\n'
        config = self.home / "config.toml"
        config.write_text(wide + 'until = "2099-12-31"\n', encoding="utf-8")
        for session, ident in ((FIRST, "u-1"), (SECOND, "u-2")):
            self.write(session, [said("Keep the public API unchanged.", ident, session=session)])
            self.run_hook("Stop", session=session)
        for until, stored in (("2031-01-01", 3), ("2099-12-31", 3)):
            config.write_text(
                f'{wide}until = "2099-12-31"\n\n[[record]]\nname = "narrow"\n'
                f'body = "{self.body}"\nsessions = ["{SECOND}"]\nuntil = "{until}"\n',
                encoding="utf-8",
            )
            self.append(SECOND, [said("Ship on Friday.", f"u-{until}", session=SECOND)])
            self.run_hook("Stop")
            with self.subTest(until=until):
                self.assertEqual(len(self.words()), stored)
        narrow = self.home / "records" / "narrow"
        self.run_hook("Stop", session=SECOND)
        self.assertEqual(len(self.words()), 3)
        self.assertEqual(len([*entries(narrow / "words.jsonl")]), 3)

    def test_a_record_that_cannot_be_read_stops_only_itself(self):
        third = "cccccccc-1111-2222-3333-444444444444"
        self.configure(sessions=(FIRST, SECOND, third))
        self.write(FIRST, [said("Keep the public API unchanged.", "u-1")])
        self.record_of(SECOND).write_text("{not json\n", encoding="utf-8")
        self.write(third, [said("Ship on Friday.", "u-9", session=third)])
        self.run_hook("Stop")
        status = self.status()
        self.assertEqual(status["state"], "failed")
        self.assertIn(str(self.record_of(SECOND)), status["error"])
        self.assertEqual(status["missing"], [])
        self.assertEqual(
            sorted(self.words()), ["Keep the public API unchanged.", "Ship on Friday."]
        )

    def test_a_session_read_from_another_folder_is_not_missing(self):
        self.configure(sessions=(FIRST, SECOND))
        self.write(FIRST, [said("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        elsewhere = Path(self.folder.name) / "other-project"
        elsewhere.mkdir()
        (elsewhere / f"{SECOND}.jsonl").write_text(
            lines([said("Ship on Friday.", "u-9", session=SECOND)]), encoding="utf-8"
        )
        self.run_hook("Stop", session=SECOND, transcript_path=str(elsewhere / f"{SECOND}.jsonl"))
        self.assertEqual(self.status(SECOND)["missing"], [])

    def test_a_session_the_record_no_longer_names_is_not_continued(self):
        self.configure(sessions=(FIRST, SECOND))
        self.write(FIRST, [said("Keep the public API unchanged.", "u-1")])
        self.write(SECOND, [said("Ship on Friday.", "u-9", session=SECOND)])
        self.run_hook("Stop")
        self.configure(sessions=(FIRST,))
        self.append(SECOND, [said("Not this record's.", "u-10", session=SECOND)])
        self.run_hook("Stop")
        self.assertEqual(self.words(), ["Keep the public API unchanged.", "Ship on Friday."])

    def test_the_session_s_own_record_not_found_is_a_failure(self):
        self.run_hook("Stop")
        status = self.status()
        self.assertEqual(status["state"], "failed")
        self.assertIn(str(self.record_of(FIRST)), status["error"])

    def test_one_end_of_turn_reaches_the_record_s_other_named_session(self):
        self.configure(sessions=(FIRST, SECOND))
        self.write(FIRST, [said("Keep the public API unchanged.", "u-1")])
        self.write(SECOND, [said("Ship on Friday.", "u-9", session=SECOND)])
        self.run_hook("Stop")
        self.assertEqual(
            sorted(self.words()), ["Keep the public API unchanged.", "Ship on Friday."]
        )
        self.assertEqual(self.status()["behind"], 0)

    def test_a_named_session_whose_record_is_absent_is_named(self):
        self.configure(sessions=(FIRST, SECOND))
        self.write(FIRST, [said("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        self.assertEqual(self.status()["state"], "done")
        self.assertEqual(self.status()["missing"], [SECOND])


class Conversation(Reach):
    def setUp(self):
        super().setUp()
        # The client process running these tests may itself have been started by a client.
        started = mock.patch(
            "symphron.extraction.incremental._environment_names", return_value=frozenset()
        )
        started.start()
        self.addCleanup(started.stop)

    def test_a_session_is_served_by_the_conversation_id_its_client_states(self):
        self.configure(conversations=(CONVERSATION,))
        self.write(SECOND, [said("Keep the public API unchanged.", "u-1", session=SECOND)])
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_HOST_SESSION_ID": CONVERSATION}):
            self.assertIsNone(self.run_hook("Stop", session=SECOND))
            output = self.run_hook("UserPromptSubmit", session=SECOND)
        self.assertIn("additionalContext", output["hookSpecificOutput"])
        self.assertEqual(self.words(), ["Keep the public API unchanged."])

    def test_without_the_variable_a_listed_session_is_served_by_its_own_id(self):
        self.configure(sessions=(SECOND,), conversations=(CONVERSATION,))
        self.write(SECOND, [said("Keep the public API unchanged.", "u-1", session=SECOND)])
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CLAUDE_CODE_HOST_SESSION_ID", None)
            output = self.run_hook("UserPromptSubmit", session=SECOND)
        self.assertIn("additionalContext", output["hookSpecificOutput"])

    def test_without_the_variable_a_session_is_named_by_its_own_id(self):
        self.configure(conversations=(CONVERSATION,))
        self.write(SECOND, [said("Keep the public API unchanged.", "u-1", session=SECOND)])
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CLAUDE_CODE_HOST_SESSION_ID", None)
            self.assertIsNone(self.run_hook("UserPromptSubmit", session=SECOND))


class OneTimeout(unittest.TestCase):
    def hook_rules(self):
        return tomllib.loads(
            (resources.files("symphron") / "conventions.toml").read_text(encoding="utf-8")
        )["hook"]

    def test_the_update_limit_is_the_timeout_less_the_allowance(self):
        from symphron.delivery import sources

        rules = self.hook_rules()
        self.assertEqual(
            sources.update_limit(), rules["timeout_seconds"] - rules["allowance_seconds"]
        )

    def test_the_installer_writes_the_declared_timeout(self):
        from symphron.install import install

        self.assertEqual(install.TIMEOUT, self.hook_rules()["timeout_seconds"])


class Init(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home, self.body = root / "symphron", root / "record.md"
        self.body.write_text(BODY, encoding="utf-8")

    def tearDown(self):
        self.folder.cleanup()

    def init(self, *more):
        with mock.patch.dict(os.environ, {"SYMPHRON_HOME": str(self.home)}):
            return main(
                ["record", "init", "--body", str(self.body), "--until", "2099-12-31", *more]
            )

    def test_a_record_narrowed_to_sessions_without_a_scope(self):
        self.assertEqual(
            self.init("--session", FIRST, "--session", SECOND, "--conversation", CONVERSATION), 0
        )
        declared = tomllib.loads((self.home / "config.toml").read_text())["record"][0]
        self.assertEqual(declared["sessions"], [FIRST, SECOND])
        self.assertEqual(declared["conversations"], [CONVERSATION])
        self.assertEqual(set(declared), {"name", "body", "sessions", "conversations", "until"})

    def test_a_session_another_record_serves_is_refused(self):
        self.assertEqual(self.init("--session", FIRST), 0)
        before = (self.home / "config.toml").read_text()
        self.assertEqual(self.init("--session", FIRST, "--name", "other"), 1)
        self.assertEqual((self.home / "config.toml").read_text(), before)

    def test_neither_scope_nor_session_is_refused(self):
        self.assertEqual(self.init(), 1)
        self.assertFalse((self.home / "config.toml").exists())

    def test_a_declared_budget(self):
        self.assertEqual(self.init("--session", FIRST, "--budget", "9000"), 0)
        declared = tomllib.loads((self.home / "config.toml").read_text())["record"][0]
        self.assertEqual(declared["budget"], 9000)


if __name__ == "__main__":
    unittest.main()
