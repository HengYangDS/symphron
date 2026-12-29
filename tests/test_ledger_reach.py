"""A session record is read at the cost of what is new: one pass from where the last update
stopped yields the words and the question log, a pass stopped by its limit is continued by the
next, and refused controls and cut scans keep what a whole read gives; on invented records only."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from symphron.delivery import handle
from symphron.extraction import (
    extract_claude_code,
    read_claude_code,
    read_claude_code_questions,
)
from symphron.record import Ledgers, adopt, entries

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


def found_log(found):
    from symphron.extraction import QuestionLog

    return QuestionLog(questions=found.questions)


class Reach(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        self.home, self.body = root / "symphron", root / "record.md"
        self.sessions = root / "project"
        self.home.mkdir()
        self.sessions.mkdir()
        self.body.write_text(BODY, encoding="utf-8")
        self.ledgers = Ledgers(self.home / "records" / "invented")
        adopt(self.ledgers, self.body, "2026-12-19T08:00:00Z")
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
                    "a-1",
                    text("我这样理解：接口不变。[D-1 v1]"),
                    asked("call-1", "Ship now?"),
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
            [(q.text, q.position) for q in second.questions],
            [("Shall I?", 0), ("Ship now?", 1)],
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
            FIRST,
            [
                said("Keep the public API unchanged.", "u-1"),
                said("Ship on Friday.", "u-2"),
            ],
        )
        self.run_hook("Stop")
        self.write(FIRST, [said("Keep the public API unchanged.", "u-1")])
        self.run_hook("Stop")
        self.assertEqual(self.status()["state"], "done")
        self.assertEqual(self.words(), ["Keep the public API unchanged.", "Ship on Friday."])

    def test_a_history_written_again_after_the_place_read_to_is_stored_once(self):
        history = [said("Keep the public API unchanged.", "u-1"), said("Ship on Friday.", "u-2")]
        self.write(FIRST, history)
        self.run_hook("Stop")
        again = [record | {"slug": "a-field-of-the-client"} for record in history]
        self.write(FIRST, [*history, *again, said("After it.", "u-3")])
        self.run_hook("Stop")
        self.assertEqual(self.status()["state"], "done")
        self.assertEqual(
            self.words(), ["Keep the public API unchanged.", "Ship on Friday.", "After it."]
        )

    def test_what_an_agent_said_is_logged_once_when_one_read_holds_it_twice(self):
        history = [
            said("Go on.", "u-1"),
            replied("a-1", {"type": "text", "text": "Shall I start?"}),
            replied("a-2", buttons("call-1", "Ship now?", {"label": "Yes"})),
            result("u-2", "call-1"),
        ]
        self.write(FIRST, [*history, *history, said("Yes", "u-3", at="2031-01-02T03:04:09.000Z")])
        self.run_hook("Stop")
        self.assertEqual(self.status()["state"], "done")
        self.assertEqual(self.shown(), [("Shall I start?", 0), ("Ship now?", 0)])
        self.assertEqual(self.words(), ["Go on.", "Yes"])

    def cursor(self, session=FIRST):
        kept = [json.loads(p.read_text()) for p in (self.ledgers / "cursors").glob("*.json")]
        return next((c for c in kept if Path(c["path"]).stem == session), None)

    def test_a_read_stopped_by_its_limit_moves_the_cursor_to_where_it_stopped(self):
        import time

        from symphron import reading
        from symphron.record import record

        self.write(FIRST, [said(f"Message {n}.", f"u-{n}") for n in range(40)])
        data, loads = self.record_of(FIRST).read_bytes(), reading.loads

        def slow(text):
            time.sleep(0.01)
            return loads(text)

        def scan(texts, deadline=None):
            return [(text, 0) for text in texts]

        with (
            mock.patch("symphron.delivery.sources.update_limit", return_value=0.2),
            mock.patch.object(reading, "loads", side_effect=slow),
            mock.patch.object(record, "redact_texts", side_effect=scan),
        ):
            self.run_hook("Stop")
            first = self.cursor()
            self.assertGreater(self.status()["behind"], 0)
            self.assertTrue(0 < first["offset"] < len(data))
            self.assertEqual(len(self.words()), data[: first["offset"]].count(b"\n"))
            context = self.run_hook("UserPromptSubmit")["hookSpecificOutput"]["additionalContext"]
            self.assertIn("still to be read", context)
            for _ in range(20):
                if self.status()["behind"] == 0:
                    break
                self.run_hook("Stop")
        self.assertEqual(self.status()["behind"], 0)
        self.assertEqual(sorted(self.words()), sorted(f"Message {n}." for n in range(40)))

    def test_a_store_stopped_by_its_limit_leaves_the_cursor_at_the_start(self):
        from symphron.record import record

        self.write(FIRST, [said(f"Message {n}.", f"u-{n}") for n in range(3)])
        scan = record.redact_texts

        def one(texts, deadline=None):
            return scan(texts[:1], deadline)

        size = self.record_of(FIRST).stat().st_size
        with mock.patch.object(record, "redact_texts", side_effect=one):
            self.run_hook("Stop")
            self.assertEqual(self.cursor()["offset"], 0)
            self.assertEqual((self.status()["behind"], len(self.words())), (size, 1))
            self.run_hook("Stop")
            self.assertEqual(self.cursor()["offset"], 0)
            self.assertEqual((self.status()["behind"], len(self.words())), (size, 2))
            self.run_hook("Stop")
        self.assertEqual(len(self.words()), 3)
        self.assertEqual((self.cursor()["offset"], self.status()["behind"]), (size, 0))

    def test_questions_already_stored_are_not_scanned_again(self):
        from symphron.record import store_questions

        self.write(FIRST, [replied("a-1", text("Shall I go on?"))])
        found = read_claude_code(self.record_of(FIRST))
        path = self.ledgers / "questions.jsonl"
        self.assertEqual(store_questions(path, found_log(found)), (1, 0))
        with mock.patch(
            "symphron.record.record.redact_texts", side_effect=AssertionError("scanned")
        ):
            self.assertEqual(store_questions(path, found_log(found)), (0, 1))

    def test_a_question_whose_call_never_had_a_result_is_logged_at_the_next_prompt(
        self,
    ):
        records = [
            replied("a-1", text("Shall I?"), asked("call-1", "Ship now?")),
            said("Go on.", "u-2"),
        ]
        self.write(FIRST, records)
        whole = read_claude_code_questions(self.record_of(FIRST)).questions
        once = read_claude_code(self.record_of(FIRST)).questions
        self.assertEqual(once, whole)
        self.assertEqual([q.text for q in once], ["Shall I?", "Ship now?"])

    def test_an_offer_with_an_unlabeled_option_is_kept_in_the_cursor(self):
        self.write(
            FIRST,
            [
                replied(
                    "a-1",
                    buttons("call-1", "Ship now?", {"label": "Yes"}, {"value": "x"}),
                )
            ],
        )
        once = read_claude_code(self.record_of(FIRST))
        self.assertIsInstance(json.dumps(once.cursor.as_dict()), str)

    def test_any_split_gives_what_the_whole_read_gives(self):
        records = [
            said("Keep the public API unchanged.", "u-1"),
            replied(
                "a-1",
                text("我这样理解：接口不变。[D-1 v1]"),
                asked("call-1", "Ship now?"),
            ),
            result("u-2", "call-1", answer={"Ship now?": "Yes"}),
            replied(
                "a-2",
                text("Which one?"),
                buttons("call-2", "Merge?", {"label": "Merge"}, {"label": "Wait"}),
            ),
            result("u-3", "call-2"),
            said("Merge", "u-4"),
            replied("a-3", text("Shall I go on?"), asked("call-3", "Refused?")),
            result("u-5", "call-3", refused=True),
            said("Ship on Friday.", "u-6"),
        ]
        self.write(FIRST, records)
        whole_words = extract_claude_code(self.record_of(FIRST)).messages
        whole_shown = read_claude_code_questions(self.record_of(FIRST)).questions
        for cut in range(len(records) + 1):
            with self.subTest(cut=cut):
                self.write(FIRST, records[:cut])
                first = read_claude_code(self.record_of(FIRST))
                self.append(FIRST, records[cut:])
                second = read_claude_code(self.record_of(FIRST), first.cursor)
                self.assertEqual(first.messages + second.messages, whole_words)
                self.assertEqual(
                    sorted(first.questions + second.questions, key=repr),
                    sorted(whole_shown, key=repr),
                )


def buttons(call, question, *options):
    return {
        "type": "tool_use",
        "id": call,
        "name": "mcp__ccd_turn__wrap_up",
        "input": {
            "recap": "Invented recap.",
            "ask": question,
            "actions": list(options),
        },
    }


def refused_by_validation(uuid, call):
    record = result(uuid, call)
    record["message"]["content"][0] |= {
        "is_error": True,
        "content": "MCP error -32602: Input validation error: Invalid arguments for tool wrap_up",
    }
    return record


class RefusedButtons(Reach):
    def test_buttons_refused_before_they_were_shown_offer_nothing(self):
        self.write(
            FIRST,
            [
                replied(
                    "a-1",
                    text("Which one?"),
                    buttons("call-1", "Ship now?", {"label": "Yes"}, {"label": "No"}),
                ),
                refused_by_validation("u-1", "call-1"),
                said("Yes", "u-2", at="2031-01-02T03:04:09.000Z"),
            ],
        )
        once = read_claude_code(self.record_of(FIRST))
        self.assertEqual([(m.text, m.source) for m in once.messages], [("Yes", "own")])
        self.assertEqual([q.text for q in once.questions], ["Which one?"])

    def test_buttons_whose_options_are_not_objects_and_were_refused(self):
        self.write(
            FIRST,
            [
                replied("a-1", buttons("call-1", "Ship now?", "1 Yes", "2 No")),
                refused_by_validation("u-1", "call-1"),
                said("1 Yes", "u-2", at="2031-01-02T03:04:09.000Z"),
            ],
        )
        once = read_claude_code(self.record_of(FIRST))
        self.assertEqual([(m.text, m.source) for m in once.messages], [("1 Yes", "own")])
        self.assertEqual(once.questions, [])

    def test_buttons_whose_options_are_not_objects_and_were_shown_stop_the_read(self):
        from symphron.extraction import UnknownFormat

        self.write(
            FIRST,
            [
                replied("a-1", buttons("call-1", "Ship now?", "1 Yes", "2 No")),
                result("u-1", "call-1"),
                said("1 Yes", "u-2", at="2031-01-02T03:04:09.000Z"),
            ],
        )
        with self.assertRaises(UnknownFormat):
            read_claude_code(self.record_of(FIRST))


class ScanDeadline(unittest.TestCase):
    def test_a_scan_the_deadline_stops_returns_what_was_scanned(self):
        import subprocess
        import time

        from symphron.record import redact

        real = subprocess.run
        calls = []

        def run(argv, **named):
            calls.append(argv[1])
            if argv[1] == "stdin" and len(calls) > 2:
                raise subprocess.TimeoutExpired(argv, named.get("timeout"))
            return real(argv, **named)

        rules = redact._redaction() | {"batch_texts": 1}
        with (
            mock.patch.object(redact, "_redaction", return_value=rules),
            mock.patch.object(redact.subprocess, "run", side_effect=run),
        ):
            scanned = redact.redact_texts(["one", "two", "three"], time.monotonic() + 30)
        self.assertEqual([text for text, _ in scanned], ["one"])

    def test_a_scan_that_overruns_its_own_limit_still_fails(self):
        import subprocess

        from symphron.record import RedactionUnavailable, redact

        real = subprocess.run

        def run(argv, **named):
            if argv[1] == "stdin":
                raise subprocess.TimeoutExpired(argv, named.get("timeout"))
            return real(argv, **named)

        with mock.patch.object(redact.subprocess, "run", side_effect=run):
            with self.assertRaises(RedactionUnavailable):
                redact.redact_texts(["one"])


if __name__ == "__main__":
    unittest.main()
