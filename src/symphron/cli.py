"""The `symphron` command. `symphron hook claude-code`, `symphron hook codex` and
`symphron hook hermes` read a hook payload on standard input and print the hook's output; they
always exit 0, so that they never block a turn."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def _home() -> Path:
    return Path(os.environ.get("SYMPHRON_HOME") or Path.home() / ".config" / "symphron")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:2] not in (["hook", "claude-code"], ["hook", "codex"], ["hook", "hermes"]):
        print(
            "usage: symphron hook claude-code|codex|hermes  (reads the hook payload on standard "
            "input)",
            file=sys.stderr,
        )
        return 2
    which = argv[1]
    try:
        payload = json.load(sys.stdin)
    except (ValueError, RecursionError):
        return 0
    try:
        from symphron import hook

        if which == "hermes":
            output = hook.handle_hermes(payload, _home())
        elif which == "codex":
            output = hook.handle_codex(payload, _home())
        else:
            output = hook.handle(payload, _home())
    except Exception as error:
        # never block the turn; where the client shows the output, show the failure to the agent
        event = payload.get("hook_event_name") if isinstance(payload, dict) else None
        if which == "hermes":
            if event != "pre_llm_call":
                return 0
            output = {
                "context": (
                    f"symphron hook failed ({type(error).__name__}: {error}); "
                    "the record was not put in front of you."
                )
            }
        elif event in ("UserPromptSubmit", "SessionStart"):
            output = {
                "hookSpecificOutput": {
                    "hookEventName": event,
                    "additionalContext": (
                        f"symphron hook failed ({type(error).__name__}: {error}); "
                        "the record was not put in front of you."
                    ),
                }
            }
        else:
            return 0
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
