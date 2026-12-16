"""The one bounded JSON read: one declared depth limit, text refused past it before the parser
runs, and brackets inside strings that do not count."""

import io
import json
import unittest
from unittest import mock

from symphron import reading
from symphron.reading import MAX_DEPTH, NestedTooDeep, load, loads


def nested(levels):
    """Text holding `levels` nested arrays around one number."""
    return "[" * levels + "0" + "]" * levels


class Depth(unittest.TestCase):
    def test_the_limit_is_one_declared_number(self):
        self.assertIsInstance(MAX_DEPTH, int)
        self.assertGreater(MAX_DEPTH, 0)

    def test_text_at_the_limit_is_read(self):
        text = nested(MAX_DEPTH)

        self.assertEqual(loads(text), json.loads(text))

    def test_array_one_level_past_the_limit_is_refused(self):
        with self.assertRaises(NestedTooDeep):
            loads(nested(MAX_DEPTH + 1))

    def test_object_one_level_past_the_limit_is_refused(self):
        text = '{"a":' * (MAX_DEPTH + 1) + "0" + "}" * (MAX_DEPTH + 1)

        with self.assertRaises(NestedTooDeep):
            loads(text)

    def test_siblings_do_not_add_up(self):
        text = "[" + ",".join("[]" for _ in range(2 * MAX_DEPTH)) + "]"

        self.assertEqual(loads(text), json.loads(text))

    def test_a_refusal_is_readable_as_the_two_errors_callers_already_catch(self):
        with self.assertRaises(ValueError):
            loads(nested(MAX_DEPTH + 1))
        with self.assertRaises(RecursionError):
            loads(nested(MAX_DEPTH + 1))

    def test_a_hundred_thousand_brackets_are_refused_before_the_parser_runs(self):
        with mock.patch.object(reading.json, "loads", side_effect=AssertionError("parser ran")):
            with self.assertRaises(NestedTooDeep):
                loads("[" * 100000)


class Strings(unittest.TestCase):
    def test_brackets_inside_a_string_do_not_count(self):
        text = json.dumps({"a": "[" * 10000 + "{" * 10000})

        self.assertEqual(loads(text), {"a": "[" * 10000 + "{" * 10000})

    def test_brackets_after_an_escape_stay_inside_the_string(self):
        value = '"' + "[" * 10000
        text = json.dumps({"a": value})

        self.assertEqual(loads(text), {"a": value})

    def test_a_closing_bracket_in_a_string_does_not_close_anything(self):
        text = "[" * MAX_DEPTH + '"]"' + "[0]" + "]" * MAX_DEPTH

        with self.assertRaises(NestedTooDeep):
            loads(text)

    def test_an_escaped_backslash_before_the_closing_quote_hides_no_bracket(self):
        text = '{"a": "\\\\", "b": ' + "[" * (MAX_DEPTH + 1) + "]" * (MAX_DEPTH + 1) + "}"

        with self.assertRaises(NestedTooDeep):
            loads(text)

    def test_an_unterminated_string_is_left_to_the_parser(self):
        with self.assertRaises(json.JSONDecodeError):
            loads('{"a": "unterminated')

    def test_an_escaped_quote_followed_by_brackets_stays_inside_the_string(self):
        value = 'say \\" then ' + "[" * 10000
        text = json.dumps({"a": value})

        self.assertEqual(loads(text), {"a": value})

    def test_brackets_after_an_unterminated_string_do_not_count(self):
        with self.assertRaises(json.JSONDecodeError):
            loads("[" + '"' + "[" * 10000)

    def test_a_backslash_at_the_end_of_the_text_is_left_to_the_parser(self):
        with self.assertRaises(json.JSONDecodeError):
            loads('{"a": "x\\')

    def test_an_unterminated_string_ending_in_a_backslash_does_not_count(self):
        with self.assertRaises(json.JSONDecodeError):
            loads('"' + "[" * 10000 + "\\")


class Shapes(unittest.TestCase):
    def test_a_large_shallow_text_is_read(self):
        values = list(range(50000))

        self.assertEqual(loads(json.dumps(values)), values)

    def test_a_scalar_is_read(self):
        self.assertEqual(loads("0"), 0)

    def test_a_stream_is_read(self):
        self.assertEqual(load(io.StringIO('{"a": [1, 2]}')), {"a": [1, 2]})

    def test_a_stream_past_the_limit_is_refused(self):
        with self.assertRaises(NestedTooDeep):
            load(io.StringIO(nested(MAX_DEPTH + 1)))
