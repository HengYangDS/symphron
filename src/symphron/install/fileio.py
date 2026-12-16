"""The file operations an applying run needs: the product's one atomic replacement, a digest, and
text read as UTF-8."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ..reading import replace_file as atomic_bytes
from .faults import InstallFault


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_text(path: Path, text: str) -> None:
    atomic_bytes(path, text.encode("utf-8"))


def read_text(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise InstallFault(f"{path} cannot be read as UTF-8 text ({error})") from None
