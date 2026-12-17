"""A Claude Code form answer that is not text stops the extraction; invented records only."""

import unittest

from test_extract_claude_code import assistant_tool_use, run_on, user

from symphron.extraction import UnknownFormat


class FormAnswerTypes(unittest.TestCase):
    def answered(self, answer):
        question = "Which layout?"
        asking = assistant_tool_use(
            "AskUserQuestion", "t-1", {"questions": [{"question": question}]}
        )
        record = user(
            [{"type": "tool_result", "tool_use_id": "t-1", "content": "answered"}],
            "n-1",
            toolUseResult={"questions": [{"question": question}], "answers": {question: answer}},
        )
        return [asking, record]

    def test_a_form_answer_that_is_not_a_string_stops_the_run(self):
        for answer in (None, ["Landscape", "Portrait"], {"label": "Landscape"}, 7):
            with self.subTest(answer=answer):
                with self.assertRaises(UnknownFormat) as raised:
                    run_on(self.answered(answer))
                self.assertIn("n-1", str(raised.exception))

    def test_a_form_answer_of_text_is_still_returned(self):
        result = run_on(self.answered("  Landscape  "))
        self.assertEqual(
            [(m.source, m.text) for m in result.messages], [("control", "  Landscape  ")]
        )

    def test_a_form_answer_of_whitespace_is_left_out(self):
        result = run_on(self.answered("   "))
        self.assertEqual(result.messages, [])
        self.assertEqual(result.left_out, {"form returned with no answer": 1})


if __name__ == "__main__":
    unittest.main()
