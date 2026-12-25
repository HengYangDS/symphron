"""The hook entry each agent calls at the end of a turn and at each prompt."""

from .events import EVENTS, PROJECTED_STARTS
from .hook import handle, handle_codex, handle_hermes

__all__ = [
    "EVENTS",
    "PROJECTED_STARTS",
    "handle",
    "handle_codex",
    "handle_hermes",
]
