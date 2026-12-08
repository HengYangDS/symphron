"""The `symphron` command. `symphron hook claude-code` reads a Claude Code hook payload on
standard input and prints the hook's output; it always exits 0, so that it never blocks a turn."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def _home() -> Path:
    return Path(os.environ.get("SYMPHRON_HOME") or Path.home() / ".config" / "symphron")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:2] != ["hook", "claude-code"]:
        print(
            "usage: symphron hook claude-code  (reads the hook payload on standard input)",
            file=sys.stderr,
        )
        return 2
    try:
        payload = json.load(sys.stdin)
    except (ValueError, RecursionError):
        return 0
    try:
        from symphron import hook

        output = hook.handle(payload, _home())
    except Exception as error:
        # never block the turn; on a prompt or a session start, show the failure to the agent
        event = payload.get("hook_event_name") if isinstance(payload, dict) else None
        if event not in ("UserPromptSubmit", "SessionStart"):
            return 0
        output = {
            "hookSpecificOutput": {
                "hookEventName": event,
                "additionalContext": (
                    f"symphron hook failed ({type(error).__name__}: {error}); "
                    "the record was not put in front of you."
                ),
            }
        }
    if output:
        _write(json.dumps(output, ensure_ascii=False) + "\n")
    return 0


def _write(text: str) -> None:
    """Write UTF-8 whatever encoding standard output was opened with, since the agent reads UTF-8
    JSON."""
    stream = getattr(sys.stdout, "buffer", None)
    if stream is None:
        sys.stdout.write(text)
        return
    sys.stdout.flush()
    stream.write(text.encode("utf-8"))
    stream.flush()


if __name__ == "__main__":
    sys.exit(main())
