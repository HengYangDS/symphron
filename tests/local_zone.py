"""Run a block with the process's local time zone set to a named zone, so that a test reads local
time the same way on every host; a host that cannot set the zone skips the test."""

import os
import time
import unittest
from contextlib import contextmanager
from datetime import UTC, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# A zone whose offset is not a whole hour, so a test cannot pass by reading UTC or a round offset.
ZONE, OFFSET = "Asia/Kathmandu", "+05:45"
# A zone with daylight saving time, so a test can hold a stamp and the present on either side of it.
SEASONAL = "America/New_York"


@contextmanager
def local_zone(name: str = ZONE):
    if not hasattr(time, "tzset"):
        raise unittest.SkipTest("this system cannot set the process's time zone")
    before = os.environ.get("TZ")
    os.environ["TZ"] = name
    time.tzset()
    try:
        _check(name)
        yield
    finally:
        if before is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = before
        time.tzset()


def _check(name: str) -> None:
    """Skip when the system clock did not take the zone, which it does silently when its zone
    database lacks it."""
    moment = datetime(2031, 1, 1, tzinfo=UTC)
    try:
        expected = moment.astimezone(ZoneInfo(name)).utcoffset()
    except ZoneInfoNotFoundError:
        raise unittest.SkipTest(f"this system has no zone {name}") from None
    if moment.astimezone().utcoffset() != expected:
        raise unittest.SkipTest(f"the system clock did not take the zone {name}")
