"""The one logger the presentation module configures on standard error."""

import json
import logging
import os
import sys

from .layout import is_terminal

LOGGER_NAME = "symphron"
logger = logging.getLogger(LOGGER_NAME)
logger.propagate = False
_STANDARD = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}


class _Formatter(logging.Formatter):
    def __init__(self, human):
        super().__init__()
        self.human = human

    def format(self, record):
        def one_line(value):
            return str(value).replace("\r", "\\r").replace("\n", "\\n")

        attributes = {
            key: value
            for key, value in record.__dict__.items()
            if key not in _STANDARD and not key.startswith("_")
        }
        message = record.getMessage()
        level = record.levelname.lower()
        if self.human:
            line = f"{level} {one_line(message)}"
            for key, value in attributes.items():
                line += f" {key}={one_line(value)}"
            return line
        payload = {**attributes, "level": level, "logger": record.name, "message": message}
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(err=None, *, level=logging.INFO):
    err = sys.stderr if err is None else err
    chosen = os.environ.get("LOG_FORMAT", "")
    if chosen == "human":
        human = True
    elif chosen == "json":
        human = False
    else:
        human = is_terminal(err)
    logger.handlers.clear()
    handler = logging.StreamHandler(err)
    handler.setFormatter(_Formatter(human))
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger
