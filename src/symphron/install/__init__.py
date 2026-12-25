"""Installing, checking and uninstalling what Symphron writes into each agent's configuration."""

from .check import check
from .convention import convention_text
from .faults import InstallFault
from .inspect import ENTRIES
from .install import apply, block_body, plan, skill_text, uninstall
from .report import apply_result, check_result, plan_result, uninstall_result

__all__ = [
    "ENTRIES",
    "InstallFault",
    "apply",
    "apply_result",
    "block_body",
    "check",
    "check_result",
    "convention_text",
    "plan",
    "plan_result",
    "skill_text",
    "uninstall",
    "uninstall_result",
]
