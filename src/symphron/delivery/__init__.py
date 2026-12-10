"""The hook entry each agent calls at the end of a turn and at each prompt."""

from .hook import ConfigFault, handle, handle_codex, handle_hermes

__all__ = [
    "ConfigFault",
    "handle",
    "handle_codex",
    "handle_hermes",
]
