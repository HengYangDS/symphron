"""Installing, checking and uninstalling what Symphron writes into each agent's configuration."""

from .check import check
from .convention import convention_text
from .faults import InstallFault
from .install import apply, block_body, plan, uninstall

__all__ = ["InstallFault", "apply", "block_body", "check", "convention_text", "plan", "uninstall"]
