"""Destinations: the ledger, the acknowledgement rule, the projection section and the command;
on invented words and records only."""

import unittest

from symphron.extraction import conventions


class Conventions(unittest.TestCase):
    def test_destinations_table_and_no_judge(self):
        rules = conventions()
        self.assertEqual(
            rules["destinations"],
            {
                "reasons": ["acknowledgement", "question", "answer"],
                "rule_version": 1,
                "acknowledgement_words": [
                    "好",
                    "好的",
                    "嗯",
                    "对",
                    "是",
                    "是的",
                    "同意",
                    "可以",
                    "继续",
                    "继续推进",
                    "继续做",
                    "继续做下一件",
                    "ok",
                    "okay",
                    "yes",
                ],
                "acknowledgement_max_length": 8,
                "projection_limit": 5,
                "excerpt_limit": 60,
            },
        )
        self.assertNotIn("judge", rules)
