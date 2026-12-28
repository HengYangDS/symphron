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


def remove_created(path: Path) -> None:
    """Remove a file a run created, through a symbolic link it was written behind."""
    target = path.resolve() if path.is_symlink() else path
    target.unlink(missing_ok=True)


def prune_empty(folder: Path) -> None:
    """Remove a folder a run created, only when nothing is left in it."""
    try:
        folder.rmdir()
    except OSError:
        pass


def read_text(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise InstallFault(f"{path} cannot be read as UTF-8 text ({error})") from None
