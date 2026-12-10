"""The file operations an applying run needs: one atomic replacement, a digest, and text read as
UTF-8."""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

from .faults import InstallFault


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_bytes(path: Path, data: bytes, mode: int | None = None) -> None:
    """Replace a file's bytes in one step, keeping its mode and its symbolic link."""
    target = path.resolve() if path.is_symlink() else path
    target.parent.mkdir(parents=True, exist_ok=True)
    if mode is None and target.exists():
        mode = target.stat().st_mode & 0o7777
    descriptor, scratch = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    scratch_path = Path(scratch)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(scratch_path, mode if mode is not None else 0o600)
        os.replace(scratch_path, target)
    except BaseException:
        scratch_path.unlink(missing_ok=True)
        raise


def atomic_text(path: Path, text: str) -> None:
    atomic_bytes(path, text.encode("utf-8"))


def read_text(path: Path) -> str:
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise InstallFault(f"{path} cannot be read as UTF-8 text ({error})") from None
