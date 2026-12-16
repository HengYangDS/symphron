"""The share of an update's time a hook gives one read of a session record: the deadline the read
is given and the update's own deadline, which `store_words` receives, recorded as the hook passes
them."""

import time
from unittest.mock import patch

from symphron.delivery import hook


def read_share(reader: str, act) -> float:
    """Run `act` and return the time the hook's `reader` was given over the time its update had
    left when the read started."""
    seen = {}
    read, store = getattr(hook, reader), hook.store_words

    def reading(*args, deadline, **named):
        seen["start"], seen["read"] = time.monotonic(), deadline
        return read(*args, deadline=deadline, **named)

    def storing(*args, deadline, **named):
        seen["update"] = deadline
        return store(*args, deadline=deadline, **named)

    with patch.object(hook, reader, reading), patch.object(hook, "store_words", storing):
        act()
    return (seen["read"] - seen["start"]) / (seen["update"] - seen["start"])
