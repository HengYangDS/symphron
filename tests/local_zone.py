"""Run a block with the process's local time zone set to a named zone, so that a test reads local
time the same way on every host."""

import os
import time
from contextlib import contextmanager

# A zone whose offset is not a whole hour, so a test cannot pass by reading UTC or a round offset.
ZONE, OFFSET = "Asia/Kathmandu", "+05:45"


@contextmanager
def local_zone(name: str = ZONE):
    before = os.environ.get("TZ")
    os.environ["TZ"] = name
    time.tzset()
    try:
        yield
    finally:
        if before is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = before
        time.tzset()
