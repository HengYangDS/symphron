"""The completed record of a Codex message beside the one it was given, on invented records."""

import unittest

from codex_records import (
    DECLARED,
    PARENT,
    CodexCase,
    completed,
    copied,
    meta,
    said,
    stated,
    turn,
)


class TwoRecordsOfAMessage(CodexCase):
    # The two records of one message.

    def test_message_with_no_completed_item_is_still_returned(self):
        result = self.run_on([meta(), turn("composer"), stated("Ship it on Friday.", "m-11")])

        self.assertEqual(
            [(m.source, m.text, m.message_id, m.evidence) for m in result.messages],
            [
                (
                    "pending",
                    "Ship it on Friday.",
                    "m-11",
                    f"turn_trigger=composer{DECLARED}; thread source=vscode; "
                    "no completed item for this message",
                )
            ],
        )

    def test_turn_cut_short_after_its_first_message_keeps_both_messages(self):
        result = self.run_on(
            [
                meta(),
                turn("composer"),
                stated("One.", "m-15"),
                stated("Two.", "m-16"),
                completed("One.", "i-15"),
            ]
        )

        self.assertEqual(
            [(m.text, m.message_id) for m in result.messages], [("One.", "m-15"), ("Two.", "m-16")]
        )
        self.assertTrue(result.messages[1].evidence.endswith("no completed item for this message"))

    def test_completed_message_whose_text_differs_from_what_the_model_was_given_stops_the_run(self):
        self.stops(
            [
                meta(),
                turn("composer"),
                stated("Delete the old logs.", "m-18"),
                completed("Delete the logs.", "i-18"),
            ],
            "i-18",
        )

    def test_completed_message_the_client_never_marked_as_user_text_stops_the_run(self):
        injected = stated("Looks like a prompt.", "m-14", kinds=("goal.internal_context",))

        self.stops(
            [meta(), turn("composer"), injected, completed("Looks like a prompt.", "i-14")], "i-14"
        )

    def test_completed_message_of_another_thread_stops_the_run(self):
        self.stops(
            [
                meta(),
                turn("composer"),
                stated("Mine.", "m-58"),
                completed("Mine.", "i-58", thread=PARENT),
            ],
            "i-58",
        )

    def test_completed_message_in_another_envelope_stops_the_run(self):
        self.stops(
            [
                meta(),
                turn("composer"),
                stated("Mine.", "m-59"),
                completed("Mine.", "i-59") | {"type": "response_item"},
            ],
            "i-59",
        )

    def test_completed_message_that_names_no_thread_stops_the_run(self):
        record = completed("Mine.", "i-78")
        del record["payload"]["thread_id"]

        self.stops([meta(), turn("composer"), stated("Mine.", "m-78"), record], "i-78")

    def test_two_returned_messages_never_share_an_id(self):
        records = [
            meta(),
            turn("composer", "t-1"),
            stated("Cut short.", "m-79", "t-1"),
            turn("composer", "t-2"),
            stated("Completed.", "m-79", "t-2"),
            completed("Completed.", "i-79", "t-2"),
        ]

        self.stops(records, "m-79")

    def test_a_message_whose_record_id_is_anothers_completed_item_id_stops_the_run(self):
        records = [
            meta(),
            turn("composer", "t-1"),
            stated("A plain message.", "i-80", "t-1"),
            turn("composer", "t-2"),
            stated("Completed.", "m-80", "t-2"),
            completed("Completed.", "i-80", "t-2"),
        ]

        self.stops(records, "i-80")

    def test_completed_message_with_a_part_that_is_not_text_stops_the_run(self):
        record = completed("Mine.", "i-81")
        record["payload"]["item"]["content"].append(None)

        self.stops([meta(), turn("composer"), stated("Mine.", "m-81"), record], "i-81")

    def test_completed_message_marked_as_copied_stops_the_run(self):
        self.stops(
            [
                meta(forked_from_id=PARENT),
                turn("composer"),
                copied(stated("Theirs.", "m-60")),
                copied(completed("Theirs.", "i-60")),
            ],
            "i-60",
        )

    def test_completed_message_id_that_appears_twice_stops_the_run(self):
        self.stops(
            [meta(), turn("composer"), said("Once.", "i-61"), completed("Once.", "i-61")], "i-61"
        )


if __name__ == "__main__":
    unittest.main()
