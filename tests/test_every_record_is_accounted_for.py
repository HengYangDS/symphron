"""One rule for every extraction, checked on seeded mutations of invented records: a user-role
record is returned, counted as left out under a reason, or stops the run with UnknownFormat.
Nothing else happens to it."""

import copy
import json
import random
import tempfile
import unittest
from pathlib import Path

import test_extract_claude_code as claude_code
import test_extract_hermes as hermes
from codex_records import PARENT, copied, meta, said, stated, turn, wrapper

from symphron.extraction import UnknownFormat, extract_claude_code, extract_codex, extract_hermes

ROUNDS = 400
JUNK = [
    None,
    "",
    "x",
    0,
    1,
    1e300,
    -1e18,
    [],
    {},
    [None],
    {"type": "text", "text": "junk"},
    PARENT,
    "user.goal",
    "t-1",
    "m-2",
    "i-2",
    "u-1",
    "\u2028",
]


def paths(node, here=()):
    """Every place in a record that can be changed."""
    for key, value in (
        node.items()
        if isinstance(node, dict)
        else enumerate(node)
        if isinstance(node, list)
        else ()
    ):
        yield here + (key,)
        yield from paths(value, here + (key,))


def mutate(records, rng):
    """Change one thing: a value, a missing key, a repeated record, or the order of two records."""
    records = copy.deepcopy(records)
    choice, index = rng.random(), rng.randrange(len(records))
    if choice < 0.1:
        records.insert(rng.randrange(len(records) + 1), copy.deepcopy(records[index]))
    elif choice < 0.2:
        other = rng.randrange(len(records))
        records[index], records[other] = records[other], records[index]
    else:
        *parents, last = rng.choice(list(paths(records[index])))
        node = records[index]
        for key in parents:
            node = node[key]
        if rng.random() < 0.3 and isinstance(node, dict):
            del node[last]
        else:
            node[last] = copy.deepcopy(rng.choice(JUNK))
    return records


def jsonl(folder, records):
    path = Path(folder) / "records.jsonl"
    path.write_text("\n".join(json.dumps(record) for record in records) + "\n", encoding="utf-8")
    return path


class EveryRecordIsAccountedFor(unittest.TestCase):
    def runs(self, base, extract, write, user_records, seed, change=mutate):
        """Each mutated input whose run did not stop, with its result and its number of
        user-role records."""
        rng, finished = random.Random(seed), []
        with tempfile.TemporaryDirectory() as folder:
            for number in range(ROUNDS):
                records = change(base, rng) if number else base
                try:
                    result = extract(write(folder, records))
                except UnknownFormat:
                    continue
                self.assertEqual(sum(result.left_out.values()), result.counts["other"], records)
                for m in result.messages:
                    self.assertTrue(
                        m.text.strip()
                        and all(
                            isinstance(v, str) and v for v in (m.session, m.message_id, m.timestamp)
                        ),
                        records,
                    )
                keys = [(m.session, m.message_id, m.timestamp, m.question) for m in result.messages]
                self.assertEqual(len(set(keys)), len(keys), records)  # no message is returned twice
                finished.append((records, result, user_records(records)))
        self.assertGreater(
            len(finished), ROUNDS // 10
        )  # the base input runs, and so do many mutations
        return finished

    def test_codex(self):
        base = [
            meta(forked_from_id=PARENT),
            meta("vscode", PARENT),
            turn("composer", "t-0"),
            copied(stated("Said in the parent.", "m-0", "t-0")),
            stated(
                "<environment_context>cwd</environment_context>",
                "m-1",
                "t-1",
                kinds=("environments.environment_context",),
            ),
            stated("<wrapper>Ship the importer.</wrapper>", "m-2", "g-1", kinds=("user.goal",)),
            turn("composer", "t-1"),
            *said("Start the migration.", "i-3", "t-1"),
            *said("Also update the docs.", "i-4", "t-1"),
            turn("queue", "t-2"),
            stated("Cut short.", "m-5", "t-2"),
            turn("composer", "t-3"),
            stated(
                wrapper(("Ship the importer?", "Yes."), ("Ship it now?", "No.")),
                "m-6",
                "t-3",
            ),
        ]

        def user_records(records):
            payloads = [
                r.get("payload")
                for r in records
                if isinstance(r, dict) and r.get("type") == "response_item"
            ]
            return sum(
                1
                for p in payloads
                if isinstance(p, dict) and p.get("type") == "message" and p.get("role") == "user"
            )

        for records, result, expected in self.runs(
            base, extract_codex, jsonl, user_records, seed=1
        ):
            citing = {(m.session, m.message_id, m.timestamp) for m in result.messages}
            self.assertEqual(
                len(citing) + sum(result.left_out.values()), expected, records
            )  # one record per identity cited: the answers of one form cite one
            self.assertEqual({m.source for m in result.messages} - {"pending", "control"}, set())
            header = next(
                r["payload"]["id"]
                for r in records
                if isinstance(r, dict) and r.get("type") == "session_meta"
            )
            self.assertEqual(
                {m.session for m in result.messages} - {header}, set(), records
            )  # all under the first header's thread

    def test_claude_code(self):
        question, other = "Which layout?", "Which paper?"
        asking = claude_code.assistant_tool_use(
            "AskUserQuestion", "t-1", {"questions": [{"question": question}, {"question": other}]}
        )
        answered = [{"type": "tool_result", "tool_use_id": "t-1", "content": "answered"}]
        base = [
            claude_code.user(
                "Keep the public API unchanged.",
                "u-1",
                origin={"kind": "human"},
                promptSource="typed",
            ),
            claude_code.user(
                "Please rebase.", "u-2", origin={"kind": "peer", "from": "session-harbor"}
            ),
            claude_code.user(
                "<task-notification>done</task-notification>",
                "u-3",
                origin={"kind": "task-notification"},
            ),
            claude_code.user(
                [{"type": "tool_result", "tool_use_id": "t-9", "content": "ok"}], "u-4"
            ),
            asking,
            claude_code.user(
                answered, "u-5", toolUseResult={"answers": {question: "Landscape", other: "A3"}}
            ),
            claude_code.user(
                [
                    {"type": "text", "text": "<system-reminder>\nnote\n</system-reminder>\n"},
                    {"type": "text", "text": "Typed after it."},
                ],
                "u-6",
                origin={"kind": "human"},
            ),
            {
                "type": "attachment",
                "uuid": "u-7",
                "sessionId": claude_code.SESSION,
                "timestamp": "2031-01-02T03:04:06.000Z",
                "attachment": {
                    "type": "queued_command",
                    "prompt": "Sent while you worked.",
                    "origin": {"kind": "human"},
                },
            },
            claude_code.user("Who sent this is not stated.", "u-8"),
        ]

        def user_records(records):
            queued = [
                r
                for r in records
                if isinstance(r, dict)
                and r.get("type") == "attachment"
                and isinstance(r.get("attachment"), dict)
                and r["attachment"].get("type") == "queued_command"
            ]
            return sum(1 for r in records if isinstance(r, dict) and r.get("type") == "user") + len(
                queued
            )

        for records, result, expected in self.runs(
            base, extract_claude_code, jsonl, user_records, seed=2
        ):
            # A form's answers are one reply each and cite one record; every other record gives
            # one message.
            replies = [m for m in result.messages if m.control == "AskUserQuestion"]
            forms = {(m.session, m.message_id, m.timestamp) for m in replies}
            self.assertEqual(
                len(result.messages) - len(replies) + len(forms) + sum(result.left_out.values()),
                expected,
                records,
            )

    def test_hermes(self):
        child = hermes.session(
            "desktop", "sess-child", model_config=json.dumps({"_delegate_from": hermes.SESSION})
        )
        sessions = [hermes.session(), hermes.session("cron", "sess-2"), child]
        rows = [
            {"content": "Keep the public API unchanged."},
            {"content": "Rename the module.", "message_uid": "uid-a", "active": 0},
            {"content": "Rename the module.", "message_uid": "uid-a"},
            {
                "content": "\x00json:"
                + json.dumps(
                    [
                        {"type": "text", "text": "Look at "},
                        {"type": "image_url", "image_url": {"url": "data:x"}},
                    ]
                )
            },
            {"content": "[summary]", "_compressed_summary": 1},
            {"content": "model changed", "display_kind": "model_switch"},
            {"content": "Run the nightly check.", "session_id": "sess-2"},
            {"content": "Summarise the diff.", "session_id": "sess-child"},
            {"role": "assistant", "content": "Done."},
        ]
        junk = [
            None,
            "",
            "x",
            0,
            1,
            1e300,
            -1e18,
            "\x00json:{",
            "\x00json:[]",
            "\x00json:{}",
            "sess-2",
            "sess-missing",
            "uid-a",
            "hologram",
        ]

        def write(folder, records):
            Path(folder, "state.db").unlink(missing_ok=True)
            return hermes.store(folder, sessions, records)

        def user_records(records):
            return sum(1 for r in records if r.get("role", "user") == "user")

        def change(base, rng):
            records = copy.deepcopy(base)
            row = rng.choice(records)
            row[
                rng.choice(
                    [
                        "role",
                        "content",
                        "display_kind",
                        "_compressed_summary",
                        "observed",
                        "active",
                        "compacted",
                        "message_uid",
                        "session_id",
                        "timestamp",
                    ]
                )
            ] = rng.choice(junk)
            return records

        for records, result, expected in self.runs(
            rows, extract_hermes, write, user_records, seed=3, change=change
        ):
            self.assertEqual(
                len(result.messages) + sum(result.left_out.values()), expected, records
            )
            stored = {
                (r.get("session_id", hermes.SESSION), r.get("message_uid", f"uid-{n}"))
                for n, r in enumerate(records, start=1)
            }
            self.assertEqual(
                {(m.session, m.message_id) for m in result.messages} - stored, set(), records
            )  # each cites a stored row

    def test_claude_code_question_log(self):
        """What the person was shown is logged once each, citable, or the run stops."""
        from symphron.extraction import read_claude_code_questions
        from symphron.record import question_key

        form = claude_code.assistant_tool_use(
            "AskUserQuestion",
            "t-1",
            {"questions": [{"question": "Keep it? [D-1 v1]"}, {"question": "Which paper?"}]},
        )
        buttons = claude_code.assistant_tool_use(
            "mcp__ccd_turn__wrap_up",
            "t-2",
            {"recap": "Done.", "ask": "Rename it? [D-2 v3]", "actions": [{"label": "Yes"}]},
        )
        reply = {
            **claude_code.assistant_tool_use("x", "t-3", {}),
            "message": {
                "role": "assistant",
                "content": [
                    {"type": "text", "text": "我这样理解：先查。[C-1 v2] 我这样理解：再给。"}
                ],
            },
        }
        hidden = {**reply, "uuid": "a-hidden", "isSidechain": True}
        base = [
            form,
            buttons,
            reply,
            hidden,
            claude_code.user("Keep it.", "u-1", origin={"kind": "human"}),
        ]
        rng, finished = random.Random(4), 0
        with tempfile.TemporaryDirectory() as folder:
            for number in range(ROUNDS):
                records = mutate(base, rng) if number else base
                try:
                    log = read_claude_code_questions(jsonl(folder, records))
                except UnknownFormat:
                    continue
                finished += 1
                self.assertEqual(
                    log.counts["question"] + log.counts["restatement"], len(log.questions), records
                )
                for shown in log.questions:
                    self.assertTrue(
                        shown.text
                        and all(
                            isinstance(v, str) and v
                            for v in (shown.session, shown.message_id, shown.timestamp)
                        ),
                        records,
                    )
                keys = [question_key(shown.entry_for_ledger()) for shown in log.questions]
                self.assertEqual(len(set(keys)), len(keys), records)  # nothing is logged twice
                # boundary: the question log holds what the person was shown; a sidechain
                # record is a subagent's turn, not the person's
                self.assertNotIn("a-hidden", {shown.message_id for shown in log.questions}, records)
        self.assertGreater(finished, ROUNDS // 10)


if __name__ == "__main__":
    unittest.main()
