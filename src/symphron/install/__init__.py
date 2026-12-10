"""Installing, checking and uninstalling what Symphron writes into each agent's configuration."""

from .check import check
from .faults import InstallFault
from .fileio import atomic_bytes, atomic_text, read_text, sha256
from .hermes_hooks import auto_accept, states, with_entries, without_entries
from .install import apply, plan, uninstall
from .install_run import Run
from .trust import Unread, codex, fix, hermes

__all__ = [
    "InstallFault",
    "Run",
    "Unread",
    "apply",
    "atomic_bytes",
    "atomic_text",
    "auto_accept",
    "check",
    "codex",
    "fix",
    "hermes",
    "plan",
    "read_text",
    "sha256",
    "states",
    "uninstall",
    "with_entries",
    "without_entries",
]
