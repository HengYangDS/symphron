"""The hook entry each agent calls at the end of a turn and at each prompt."""

from .hook import handle, handle_codex, handle_hermes

__all__ = [
    "handle",
    "handle_codex",
    "handle_hermes",
]
