"""The share of an update's time a hook gives one read of a session record: the deadline the read
is given and the update's own deadline, which `store_words` receives, recorded as the hook passes
them. The update is made to start with less than its limit left, so a share of the time left differs
from the same share of the limit."""

import time
from unittest.mock import patch

from symphron.delivery import sources

LIMIT, SPENT = 10.0, 6.0


def read_share(reader: str, act) -> float:
    """Run `act` with an update limit of `LIMIT` seconds, `SPENT` of them gone before the read, and
    return the time the hook's `reader` was given over the time its update had left when the read
    started."""
    seen = {}
    read, store, clock = getattr(sources, reader), sources.store_words, time.monotonic
    start = clock()

    def late():
        # the clock the hook reads: `SPENT` seconds on once the update's deadline is set
        return clock() + (SPENT if seen.get("set") else 0.0)

    def limit():
        seen["set"] = True
        return LIMIT

    def reading(*args, deadline, **named):
        seen["start"], seen["read"] = late(), deadline
        return read(*args, deadline=deadline, **named)

    def storing(*args, deadline, **named):
        seen["update"] = deadline
        return store(*args, deadline=deadline, **named)

    with (
        patch.object(sources, reader, reading),
        patch.object(sources, "store_words", storing),
        patch.object(sources, "update_limit", limit),
        patch.object(sources.time, "monotonic", late),
    ):
        act()
    assert seen["update"] - seen["start"] < LIMIT - SPENT + 1, "the read did not start late"
    assert clock() - start < 5, "the run was too slow to measure a share"
    return (seen["read"] - seen["start"]) / (seen["update"] - seen["start"])
