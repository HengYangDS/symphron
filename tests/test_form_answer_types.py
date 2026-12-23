"""The types a Claude Code form answer may take, and those that stop the extraction; invented
records only."""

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

    def test_a_form_answer_that_is_not_text_stops_the_run(self):
        for answer in (None, ["Landscape", 7], [["Landscape"]], {"label": "Landscape"}, 7):
            with self.subTest(answer=answer):
                with self.assertRaises(UnknownFormat) as raised:
                    run_on(self.answered(answer))
                self.assertIn("n-1", str(raised.exception))

    def test_a_form_answer_of_text_is_still_returned(self):
        result = run_on(self.answered("  Landscape  "))
        self.assertEqual(
            [(m.source, m.text) for m in result.messages], [("control", "  Landscape  ")]
        )

    def test_a_multi_select_answer_is_returned_as_one_text_in_order(self):
        for answer, text in (
            (["Portrait ", "Landscape"], "Portrait ; Landscape"),
            (["One", " "], "One"),
        ):
            with self.subTest(answer=answer):
                (message,) = run_on(self.answered(answer)).messages
                self.assertEqual((message.source, message.text), ("control", text))

    def test_a_form_answer_with_nothing_in_it_is_left_out(self):
        for answer in ("   ", [], ["  "], ["  ", ""]):
            with self.subTest(answer=answer):
                result = run_on(self.answered(answer))
                self.assertEqual(result.messages, [])
                self.assertEqual(result.left_out, {"form returned with no answer": 1})


if __name__ == "__main__":
    unittest.main()
