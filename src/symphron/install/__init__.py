"""Installing, checking and uninstalling what Symphron writes into each agent's configuration."""

from .check import check
from .faults import InstallFault
from .install import apply, plan, uninstall

__all__ = ["InstallFault", "apply", "check", "plan", "uninstall"]
