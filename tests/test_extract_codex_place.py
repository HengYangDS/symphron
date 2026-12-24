"""The Codex log read again from the place the previous read stopped at, on invented records."""

import hashlib
import json
import tempfile
import time
import unittest
from pathlib import Path

from codex_records import DECLARED, PARENT, THREAD, completed, copied, meta, said, stated, turn

from symphron.extraction import UnknownFormat, read_codex


class ReadFromAPlace(unittest.TestCase):
    """A log read again from the place the previous read stopped at."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "rollout.jsonl"

    def tearDown(self):
        self.folder.cleanup()

    def write(self, records):
        flat = [
            record
            for group in records
            for record in (group if isinstance(group, list) else [group])
        ]
        with open(self.path, "a", encoding="utf-8") as log:
            log.write("".join(json.dumps(record, ensure_ascii=False) + "\n" for record in flat))

    def tail(self):
        """The place's record of the log's end, read from the log itself."""
        last = self.path.read_bytes().splitlines(keepends=True)[-1]
        return {
            "offset": self.path.stat().st_size,
            "last_length": len(last),
            "last_sha256": hashlib.sha256(last).hexdigest(),
        }

    def test_a_log_that_grew_returns_only_its_new_messages(self):
        self.write([meta(), turn("composer", "t-1"), said("One.", "i-1", "t-1")])
        first = read_codex(self.path)
        self.assertEqual([m.text for m in first.messages], ["One."])

        self.write([turn("queue", "t-2"), said("Two.", "i-2", "t-2")])
        second = read_codex(self.path, first.place)
        self.assertEqual(
            [(m.text, m.evidence) for m in second.messages],
            [("Two.", f"turn_trigger=queue{DECLARED}; thread source=vscode")],
        )

    def test_the_place_holds_the_byte_after_the_last_whole_line(self):
        self.write([meta(), turn("composer"), said("One.", "i-1")])
        first = read_codex(self.path)
        self.assertEqual(first.place["offset"], self.path.stat().st_size)

    def test_the_thread_and_turns_survive_the_place(self):
        self.write([meta(), turn("composer")])
        self.assertEqual(read_codex(self.path).messages, [])

        first = read_codex(self.path)
        self.write([stated("One.", "m-1")])
        second = read_codex(self.path, first.place)
        self.assertEqual(
            [m.evidence for m in second.messages],
            [
                f"turn_trigger=composer{DECLARED}; thread source=vscode; "
                "no completed item for this message"
            ],
        )

    def test_a_line_still_being_written_is_left_for_a_later_read(self):
        self.write([meta(), turn("composer")])
        with open(self.path, "a", encoding="utf-8") as log:
            log.write(json.dumps(stated("One.", "m-1")))
        first = read_codex(self.path)
        self.assertEqual(first.messages, [])
        self.assertGreater(first.remaining, 0)

        with open(self.path, "a", encoding="utf-8") as log:
            log.write("\n")
        second = read_codex(self.path, first.place)
        self.assertEqual([m.text for m in second.messages], ["One."])

    def test_a_transcript_rewritten_since_is_read_from_its_start(self):
        self.write([meta(), turn("composer"), said("One.", "i-1")])
        first = read_codex(self.path)
        self.assertEqual([m.text for m in first.messages], ["One."])

        self.path.write_text(
            json.dumps(meta())
            + "\n"
            + json.dumps(turn("composer"))
            + "\n"
            + json.dumps(stated("Other.", "m-9"))
            + "\n",
            encoding="utf-8",
        )
        second = read_codex(self.path, first.place)
        self.assertEqual([m.text for m in second.messages], ["Other."])

    def test_a_message_id_seen_in_an_earlier_read_stops_the_run(self):
        self.write([meta(), turn("composer"), stated("One.", "m-1")])
        first = read_codex(self.path)
        self.assertEqual([m.text for m in first.messages], ["One."])

        self.write([stated("Two.", "m-1")])
        with self.assertRaises(UnknownFormat) as raised:
            read_codex(self.path, first.place)
        self.assertIn("m-1", str(raised.exception))

    def test_a_completed_item_that_arrives_after_its_message_is_matched_and_dropped(self):
        self.write([meta(), turn("composer"), stated("One.", "m-1")])
        first = read_codex(self.path)
        self.assertTrue(first.messages[0].evidence.endswith("no completed item for this message"))
        self.assertEqual(first.place["awaiting"], {"t-1": [hashlib.sha256(b"One.").hexdigest()]})

        self.write([completed("One.", "i-1")])
        second = read_codex(self.path, first.place)
        self.assertEqual(second.messages, [])
        # the whole place: identities, counts and fingerprints, never a message's text
        self.assertEqual(
            second.place,
            {
                "awaiting": {},
                "completed": {},
                "item_ids": ["i-1"],
                "last_said": "m-1",
                "message_ids": ["m-1"],
                "parent": None,
                "parent_header_seen": False,
                "seen": {"t-1": 1},
                "source": "vscode",
                "thread": THREAD,
                "triggers": {"t-1": "composer"},
                **self.tail(),
            },
        )

    def test_a_completed_item_that_arrives_before_its_message_waits_with_a_fingerprint(self):
        self.write([meta(), turn("composer"), completed("One.", "i-1")])
        first = read_codex(self.path)
        self.assertEqual(first.messages, [])
        self.assertEqual(
            first.place["completed"],
            {
                "t-1": [
                    {
                        "id": "i-1",
                        "timestamp": "2031-01-02T03:04:02.000Z",
                        "sha256": hashlib.sha256(b"One.").hexdigest(),
                    }
                ]
            },
        )

        self.write([stated("One.", "m-1")])
        second = read_codex(self.path, first.place)
        self.assertEqual([(m.text, m.message_id) for m in second.messages], [("One.", "m-1")])

    def test_a_stale_carried_item_does_not_block_a_later_message_of_its_turn(self):
        self.write([meta(), turn("composer"), completed("Stale.", "i-0")])
        first = read_codex(self.path)
        self.assertEqual(first.messages, [])

        self.write([said("Fresh.", "i-1")])
        second = read_codex(self.path, first.place)
        self.assertEqual([(m.text, m.message_id) for m in second.messages], [("Fresh.", "m-i-1")])
        self.assertEqual([item["id"] for item in second.place["completed"]["t-1"]], ["i-0"])

    def test_a_stale_carried_item_does_not_block_a_message_still_waiting_for_its_item(self):
        self.write([meta(), turn("composer"), completed("Stale.", "i-0")])
        first = read_codex(self.path)

        self.write([stated("Fresh.", "m-1")])
        second = read_codex(self.path, first.place)
        self.assertEqual([(m.text, m.message_id) for m in second.messages], [("Fresh.", "m-1")])
        self.assertTrue(second.messages[0].evidence.endswith("no completed item for this message"))
        self.assertEqual(second.place["awaiting"], {"t-1": [hashlib.sha256(b"Fresh.").hexdigest()]})
        self.assertEqual([item["id"] for item in second.place["completed"]["t-1"]], ["i-0"])

        self.write([completed("Fresh.", "i-1")])
        third = read_codex(self.path, second.place)
        self.assertEqual(third.messages, [])
        self.assertEqual(third.place["awaiting"], {})
        self.assertEqual([item["id"] for item in third.place["completed"]["t-1"]], ["i-0"])

    def test_a_completed_item_whose_text_differs_from_the_message_already_returned_stops(self):
        self.write([meta(), turn("composer"), stated("One.", "m-1")])
        first = read_codex(self.path)

        self.write([completed("Two.", "i-1")])
        with self.assertRaises(UnknownFormat) as raised:
            read_codex(self.path, first.place)
        self.assertIn("i-1", str(raised.exception))

    def test_an_item_for_a_later_message_does_not_pair_with_the_waiting_one(self):
        self.write([meta(), turn("composer"), stated("One.", "m-1")])
        first = read_codex(self.path)

        self.write([completed("One.", "i-1"), said("One.", "i-2")])
        second = read_codex(self.path, first.place)
        self.assertEqual([(m.text, m.message_id) for m in second.messages], [("One.", "m-i-2")])

    def test_a_copied_record_after_a_message_returned_in_an_earlier_read_stops_the_read(self):
        self.write(
            [
                meta(forked_from_id=PARENT),
                meta("vscode", PARENT),
                turn("composer", "t-0"),
                stated("New in the fork.", "m-1", "t-0"),
            ]
        )
        first = read_codex(self.path)
        self.assertEqual([m.text for m in first.messages], ["New in the fork."])

        self.write([copied(stated("Said in the parent.", "m-2", "t-0", thread_id=PARENT))])
        with self.assertRaises(UnknownFormat) as raised:
            read_codex(self.path, first.place)
        self.assertIn("m-1", str(raised.exception))

    def test_a_place_written_with_message_text_loses_it_on_the_next_write(self):
        self.write([meta(), turn("composer"), stated("One.", "m-1")])
        first = read_codex(self.path)
        self.write([completed("One.", "i-1")])
        second = read_codex(self.path, first.place)
        old = json.loads(json.dumps(second.place))
        old["completed"]["t-1"] = [
            {"id": "i-1", "timestamp": "2031-01-02T03:04:02.000Z", "text": "One."}
        ]
        self.write([turn("composer", "t-2"), stated("Two.", "m-2", "t-2")])
        third = read_codex(self.path, old)
        self.assertEqual(
            third.place,
            {
                "awaiting": {"t-2": [hashlib.sha256(b"Two.").hexdigest()]},
                "completed": {
                    "t-1": [
                        {
                            "id": "i-1",
                            "timestamp": "2031-01-02T03:04:02.000Z",
                            "sha256": hashlib.sha256(b"One.").hexdigest(),
                        }
                    ]
                },
                "item_ids": ["i-1"],
                "last_said": "m-2",
                "message_ids": ["m-1", "m-2"],
                "parent": None,
                "parent_header_seen": False,
                "seen": {"t-1": 1, "t-2": 1},
                "source": "vscode",
                "thread": THREAD,
                "triggers": {"t-1": "composer", "t-2": "composer"},
                **self.tail(),
            },
        )
        self.assertEqual([m.text for m in third.messages], ["Two."])

    def test_an_unchanged_log_returns_an_old_place_without_its_text(self):
        self.write([meta(), turn("composer"), said("One.", "i-1")])
        first = read_codex(self.path)
        old = json.loads(json.dumps(first.place))
        old["completed"] = {
            "t-1": [{"id": "i-1", "timestamp": "2031-01-02T03:04:02.000Z", "text": "secret"}]
        }
        again = read_codex(self.path, old)
        self.assertEqual(again.messages, [])
        # the old place as it was, its text replaced by the text's fingerprint
        self.assertEqual(
            again.place,
            first.place
            | {
                "completed": {
                    "t-1": [
                        {
                            "id": "i-1",
                            "timestamp": "2031-01-02T03:04:02.000Z",
                            "sha256": hashlib.sha256(b"secret").hexdigest(),
                        }
                    ]
                }
            },
        )

    def test_a_read_stopped_at_the_deadline_leaves_the_bytes_it_did_not_read(self):
        self.write([meta(), turn("composer"), said("One.", "i-1")])
        first = read_codex(self.path, deadline=time.monotonic() - 1)
        self.assertFalse(first.reached_end)
        self.assertEqual(first.messages, [])
        self.assertGreater(first.remaining, 0)

        second = read_codex(self.path, first.place)
        self.assertEqual([m.text for m in second.messages], ["One."])


if __name__ == "__main__":
    unittest.main()
