"""Codex lifecycle hook: put the record's view in front of the agent.

For now the view is one line that names the event, so that delivery itself can be
checked. The hook acts only in directories listed in `enabled.json` under the
person's symphron folder (`SYMPHRON_HOME`, by default
`~/.config/symphron`), and never blocks a turn: on anything it cannot read
it exits quietly.
"""

import json
import os
import sys
import time
from pathlib import Path


def main() -> int:
    data = Path(os.environ.get("SYMPHRON_HOME") or Path.home() / ".config" / "symphron")
    try:
        payload = json.load(sys.stdin)
        enabled = json.loads((data / "enabled.json").read_text(encoding="utf-8"))["directories"]
        here = Path(payload["cwd"]).resolve()
        if not any(here.is_relative_to(Path(d).resolve()) for d in enabled):
            return 0
    except (OSError, ValueError, KeyError, TypeError):
        return 0

    event = payload.get("hook_event_name", "")
    source = payload.get("source")
    entry = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "event": event,
        "source": source,
        "session": payload.get("session_id"),
    }
    with open(data / "deliveries.jsonl", "a", encoding="utf-8") as log:
        log.write(json.dumps(entry) + "\n")
    print(
        f"symphron delivery check: {event}{f' ({source})' if source else ''} reached this session."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
