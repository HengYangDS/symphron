"""The criteria TOML is parsed once per process, not on every call."""

import tomllib
import unittest
from unittest import mock

from symphron.extraction import extraction as extraction_module


class CriteriaRead(unittest.TestCase):
    def test_the_criteria_file_is_parsed_once(self):
        clear = getattr(extraction_module._criteria, "cache_clear", None)
        if clear is not None:
            clear()
        toml = mock.Mock(loads=mock.Mock(wraps=tomllib.loads))
        with mock.patch.object(extraction_module, "tomllib", toml):
            first = extraction_module._criteria("claude-code")
            second = extraction_module._criteria("claude-code")
        self.assertEqual(toml.loads.call_count, 1)
        self.assertEqual(first, second)
        self.assertIn("agent", first)
