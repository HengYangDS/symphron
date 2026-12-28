"""The logger the presentation module configures once on standard error."""

import io
import json
import logging
import os
import unittest
from unittest import mock

from symphron.screen import configure_logging, logger


class Terminal(io.StringIO):
    def isatty(self):
        return True


class Logger(unittest.TestCase):
    def setUp(self):
        self.saved = (list(logger.handlers), logger.level, logger.propagate)
        self.addCleanup(self.restore)

    def restore(self):
        handlers, level, propagate = self.saved
        logger.handlers[:] = handlers
        logger.setLevel(level)
        logger.propagate = propagate

    def configure(self, err, **env):
        environment = {k: v for k, v in os.environ.items() if k != "LOG_FORMAT"}
        environment.update(env)
        with mock.patch.dict(os.environ, environment, clear=True):
            return configure_logging(err)

    def test_a_pipe_gets_one_json_object_per_line_with_its_attributes(self):
        err = io.StringIO()
        self.configure(err)
        logger.info("wrote the body", extra={"record": "invented", "items": 2})
        lines = err.getvalue().splitlines()
        self.assertEqual(len(lines), 1)
        record = json.loads(lines[0])
        self.assertEqual(record["level"], "info")
        self.assertEqual(record["logger"], "symphron")
        self.assertEqual(record["message"], "wrote the body")
        self.assertEqual(record["record"], "invented")
        self.assertEqual(record["items"], 2)

    def test_the_header_fields_win_over_attributes_of_the_same_name(self):
        err = io.StringIO()
        self.configure(err)
        logger.error("real", extra={"level": "info", "logger": "other"})
        record = json.loads(err.getvalue())
        self.assertEqual(record["level"], "error")
        self.assertEqual(record["logger"], "symphron")
        self.assertEqual(record["message"], "real")

    def test_a_terminal_gets_a_readable_record(self):
        err = Terminal()
        self.configure(err)
        logger.warning("ledger busy", extra={"record": "invented"})
        self.assertEqual(err.getvalue().splitlines(), ["warning ledger busy record=invented"])

    def test_log_format_overrides_the_stream(self):
        human = io.StringIO()
        self.configure(human, LOG_FORMAT="human")
        logger.info("hello")
        self.assertEqual(human.getvalue(), "info hello\n")
        machine = Terminal()
        self.configure(machine, LOG_FORMAT="json")
        logger.info("hello")
        self.assertEqual(json.loads(machine.getvalue())["message"], "hello")

    def test_an_unknown_log_format_is_ignored(self):
        err = io.StringIO()
        self.configure(err, LOG_FORMAT="verbose")
        logger.info("hello")
        self.assertEqual(json.loads(err.getvalue())["message"], "hello")

    def test_configuring_twice_keeps_one_handler(self):
        err = io.StringIO()
        self.configure(err)
        self.configure(err)
        self.assertEqual(len(logger.handlers), 1)
        logger.info("once")
        self.assertEqual(len(err.getvalue().splitlines()), 1)

    def test_info_is_the_default_and_debug_is_set_by_the_caller(self):
        err = io.StringIO()
        self.configure(err)
        logger.debug("hidden")
        self.assertEqual(err.getvalue(), "")
        configure_logging(err, level=logging.DEBUG)
        logger.debug("shown")
        self.assertEqual(json.loads(err.getvalue())["message"], "shown")

    def test_records_do_not_propagate_to_the_root_logger(self):
        self.assertFalse(logger.propagate)


if __name__ == "__main__":
    unittest.main()
