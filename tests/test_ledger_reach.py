"""The ledgers reach every session a record serves, at the cost of what is new: one pass per
session record from where the last update stopped, the record's other sessions read after the
turn's own, a session named by its conversation id, and one declared timeout; on invented records
only."""

import json
import os
import tempfile
import tomllib
import unittest
from importlib import resources
from pathlib import Path
from unittest import mock

from symphron.cli import main
from symphron.delivery import handle
from symphron.extraction import extract_claude_code, read_claude_code, read_claude_code_questions
from symphron.record import entries

FIRST = "aaaaaaaa-1111-2222-3333-444444444444"
SECOND = "bbbbbbbb-1111-2222-3333-444444444444"
CONVERSATION = "local_cccccccc-1111-2222-3333-444444444444"
BODY = """### D-1 · decision · active

- Words: 「Keep the public API unchanged.」「Ship on Friday.」
- Reading: The public API stays as it is.
"""


def said(text, uuid, session=FIRST, at="2031-01-02T03:04:05.000Z"):
    return {
        "type": "user",
        "uuid": uuid,
        "sessionId": session,
        "timestamp": at,
        "origin": {"kind": "human"},
        "promptSource": "typed",
        "message": {"role": "user", "content": text},
    }


def replied(uuid, *blocks, session=FIRST, at="2031-01-02T03:04:06.000Z"):
    return {
        "type": "assistant",
        "uuid": uuid,
        "sessionId": session,
        "timestamp": at,
        "message": {"role": "assistant", "model": "invented", "content": list(blocks)},
    }


def text(value):
    return {"type": "text", "text": value}


def asked(call, question):
    return {
        "type": "tool_use",
        "id": call,
        "name": "AskUserQuestion",
        "input": {"questions": [{"question": question, "options": [{"label": "Yes"}]}]},
    }


def result(uuid, call, *, answer=None, refused=False, session=FIRST):
    record = {
        "type": "user",
        "uuid": uuid,
        "sessionId": session,
        "timestamp": "2031-01-02T03:04:07.000Z",
        "message": {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": call,
                    "is_error": refused,
                    "content": "InputValidationError: bad input" if refused else "answered",
                }
            ],
        },
    }
    if answer is not None:
        record["toolUseResult"] = {"answers": answer}
    return record


def lines(records):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)


class Reach(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home, self.body = root / "symphron", root / "record.md"
        self.sessions = root / "project"
        self.home.mkdir()
        self.sessions.mkdir()
        self.body.write_text(BODY, encoding="utf-8")
        self.ledgers = self.home / "records" / "invented"
        self.configure(sessions=(FIRST,))

    def tearDown(self):
        self.folder.cleanup()

    def configure(self, sessions=(), conversations=()):
        def listed(ids):
            return ", ".join(f'"{i}"' for i in ids)

        (self.home / "config.toml").write_text(
            f'[[record]]\nname = "invented"\nbody = "{self.body}"\n'
            f"sessions = [{listed(sessions)}]\nconversations = [{listed(conversations)}]\n"
            'until = "2099-12-31"\n',
            encoding="utf-8",
        )

    def record_of(self, session):
        return self.sessions / f"{session}.jsonl"

    def write(self, session, records):
        self.record_of(session).write_text(lines(records), encoding="utf-8")

    def append(self, session, records):
        with open(self.record_of(session), "a", encoding="utf-8") as out:
            out.write(lines(records))

    def run_hook(self, event, session=FIRST, **more):
        payload = {
            "hook_event_name": event,
            "session_id": session,
            "transcript_path": str(self.record_of(session)),
            "cwd": "/tmp",
        } | more
        return handle(payload, self.home, today="2031-01-02")

    def words(self):
        return [w["text"] for w in entries(self.ledgers / "words.jsonl")]

    def shown(self):
        path = self.ledgers / "questions.jsonl"
        return [(q["text"], q["position"]) for q in entries(path)] if path.exists() else []

    def status(self, session=FIRST):
        return json.loads((self.ledgers / "status" / f"{session}.json").read_text())


class OnePass(Reach):
    def test_one_pass_gives_what_the_two_whole_reads_give(self):
        self.write(
            FIRST,
            [
                said("Keep the public API unchanged.", "u-1"),
                replied(
                    "a-1", text("我这样理解：接口不变。[D-1 v1]"), asked("call-1", "Ship now?")
                ),
                result("u-2", "call-1", answer={"Ship now?": "Yes"}),
                replied("a-2", text("Shall I go on?"), asked("call-2", "Refused question?")),
                result("u-3", "call-2", refused=True),
                replied("a-3", text("Done.")),
            ],
        )
        whole_words = extract_claude_code(self.record_of(FIRST)).messages
        whole_shown = read_claude_code_questions(self.record_of(FIRST)).questions
        once = read_claude_code(self.record_of(FIRST))
        self.assertEqual(once.messages, whole_words)
        self.assertEqual(once.questions, whole_shown)
        self.assertTrue(once.reached_end)
        self.assertEqual(once.cursor.offset, self.record_of(FIRST).stat().st_size)

    def test_a_question_whose_call_has_no_result_waits_for_it(self):
        self.write(FIRST, [replied("a-1", text("Shall I?"), asked("call-1", "Ship now?"))])
        first = read_claude_code(self.record_of(FIRST))
        self.assertEqual(first.questions, [])
        self.append(FIRST, [result("u-1", "call-1", answer={"Ship now?": "Yes"})])
        second = read_claude_code(self.record_of(FIRST), first.cursor)
        self.assertEqual(
            [(q.text, q.position) for q in second.questions], [("Shall I?", 0), ("Ship now?", 1)]
        )

    def test_a_refused_call_never_becomes_a_question(self):
        self.write(FIRST, [replied("a-1", asked("call-1", "Ship now?"))])
        first = read_claude_code(self.record_of(FIRST))
        self.append(FIRST, [result("u-1", "call-1", refused=True)])
        second = read_claude_code(self.record_of(FIRST), first.cursor)
        self.assertEqual(first.questions + second.questions, [])

    def test_a_line_still_being_written_waits(self):
        self.write(FIRST, [said("Keep the public API unchanged.", "u-1")])
        with open(self.record_of(FIRST), "a", encoding="utf-8") as out:
            out.write('{"type": "user", "uuid": "u-2"')
        once = read_claude_code(self.record_of(FIRST))
        self.assertEqual(once.unreadable_lines, 0)
        self.assertEqual([m.text for m in once.messages], ["Keep the public API unchanged."])
        self.assertLess(once.cursor.offset, self.record_of(FIRST).stat().st_size)


class Incremental(Reach):
    def test_a_second_update_reads_only_what_was_appended(self):
        self.write(FIRST, [said("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        # an earlier line spoiled in place: a reader that starts over would stop on it
        record = self.record_of(FIRST)
        first_line = record.read_bytes().split(b"\n", 1)[0]
        self.append(FIRST, [said("Ship on Friday.", "u-2")])
        spoiled = b"x" * len(first_line) + record.read_bytes()[len(first_line) :]
        # the line read last must still match, so keep it as the first line's own text
        self.assertEqual(self.status()["state"], "done")
        cursor_file = next((self.ledgers / "cursors").glob("*.json"))
        cursor = json.loads(cursor_file.read_text())
        self.assertEqual(cursor["offset"], len(first_line) + 1)
        record.write_bytes(spoiled)
        cursor["last_sha256"] = (
            __import__("hashlib").sha256(b"x" * len(first_line) + b"\n").hexdigest()
        )
        cursor_file.write_text(json.dumps(cursor))
        self.run_hook("Stop")
        self.assertEqual(self.status()["state"], "done")
        self.assertEqual(self.words(), ["Keep the public API unchanged.", "Ship on Friday."])

    def test_a_rewritten_record_is_read_again_without_storing_twice(self):
        self.write(
            FIRST, [said("Keep the public API unchanged.", "u-1"), said("Ship on Friday.", "u-2")]
        )
        self.run_hook("Stop")
        self.write(FIRST, [said("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        self.assertEqual(self.status()["state"], "done")
        self.assertEqual(self.words(), ["Keep the public API unchanged.", "Ship on Friday."])

    def test_an_update_stopped_by_its_limit_leaves_the_rest_for_the_next(self):
        self.write(FIRST, [said(f"Message {n}.", f"u-{n}") for n in range(40)])
        with mock.patch("symphron.delivery.hook._update_limit", return_value=0.0):
            self.run_hook("Stop")
        self.assertGreater(self.status()["behind"], 0)
        self.assertEqual(self.words(), [])
        context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("still to be read", context)
        for _ in range(60):
            if self.status().get("behind") == 0:
                break
            with mock.patch("symphron.delivery.hook._update_limit", return_value=0.0):
                self.run_hook("Stop")
        self.run_hook("Stop")
        self.assertEqual(self.status()["behind"], 0)
        self.assertEqual(sorted(self.words()), sorted(f"Message {n}." for n in range(40)))


class OtherSessions(Reach):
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
    def test_a_session_is_served_by_the_conversation_id_its_client_states(self):
        self.configure(conversations=(CONVERSATION,))
        self.write(SECOND, [said("Keep the public API unchanged.", "u-1", session=SECOND)])
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_HOST_SESSION_ID": CONVERSATION}):
            self.assertIsNone(self.run_hook("Stop", session=SECOND))
            output = self.run_hook("UserPromptSubmit", session=SECOND)
        self.assertIn("additionalContext", output["hookSpecificOutput"])
        self.assertEqual(self.words(), ["Keep the public API unchanged."])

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
        from symphron.delivery import hook

        rules = self.hook_rules()
        self.assertEqual(
            hook._update_limit(), rules["timeout_seconds"] - rules["allowance_seconds"]
        )

    def test_the_installer_writes_the_declared_timeout(self):
        from symphron.install import install

        self.assertEqual(install.TIMEOUT, self.hook_rules()["timeout_seconds"])

    def test_the_plugin_carries_the_declared_timeout(self):
        plugin = Path(__file__).resolve().parent.parent / "adapters" / "claude-code" / "hooks"
        declared = json.loads((plugin / "hooks.json").read_text())["hooks"]
        timeouts = {e: g[0]["hooks"][0]["timeout"] for e, g in declared.items()}
        self.assertEqual(set(timeouts.values()), {self.hook_rules()["timeout_seconds"]})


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
        self.assertNotIn("scope", declared)

    def test_a_session_another_record_serves_is_refused(self):
        self.assertEqual(self.init("--session", FIRST), 0)
        before = (self.home / "config.toml").read_text()
        self.assertNotEqual(self.init("--session", FIRST, "--name", "other"), 0)
        self.assertEqual((self.home / "config.toml").read_text(), before)

    def test_neither_scope_nor_session_is_refused(self):
        self.assertNotEqual(self.init(), 0)
        self.assertFalse((self.home / "config.toml").exists())

    def test_a_declared_budget(self):
        self.assertEqual(self.init("--session", FIRST, "--budget", "9000"), 0)
        declared = tomllib.loads((self.home / "config.toml").read_text())["record"][0]
        self.assertEqual(declared["budget"], 9000)


if __name__ == "__main__":
    unittest.main()
