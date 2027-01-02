"""One applying run's backup: a numbered directory beside its manifest, written before the first
write of each file, so an interrupted run can always be restored."""

from __future__ import annotations

import json
import os
import secrets
import shutil
import time
from pathlib import Path

from .faults import InstallFault
from .fileio import atomic_bytes, prune_empty, remove_created, sha256

_NOT_GIVEN = object()


def prune_created(items: list[dict]) -> None:
    """Remove the folders the run created for a file, deepest first, only while they are empty.
    Done once after every file is gone, so a shared folder like `.claude/skills` empties last."""
    folders = {
        folder
        for item in items
        if isinstance(item.get("file"), str) and isinstance(item.get("folders"), list)
        for folder in item["folders"]
        if isinstance(folder, str)
        and Path(folder).resolve() in Path(item["file"]).resolve().parents
    }
    for folder in sorted(folders, key=lambda path: len(Path(path).parts), reverse=True):
        prune_empty(Path(folder))


class Run:
    """One applying run's backup and its restore paths."""

    def __init__(self, state: Path):
        seconds, nanos = divmod(time.time_ns(), 1_000_000_000)
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(seconds))
        self.name = f"{stamp}-{nanos:09d}-{os.getpid()}-{secrets.token_hex(2)}"
        self.root = state / "install" / self.name
        self.items: list[dict] = []
        self.started = False

    def _start(self) -> None:
        if not self.started:
            self.root.mkdir(parents=True, exist_ok=False)
            os.chmod(self.root, 0o700)
            self.started = True

    def _persist(self) -> None:
        if not self.items:
            if self.started and self.root.exists():
                shutil.rmtree(self.root)
            self.started = False
            return
        self._start()
        payload = json.dumps({"run": self.name, "items": self.items}, indent=2) + "\n"
        atomic_bytes(self.root / "manifest.json", payload.encode("utf-8"), 0o600)

    def record(
        self,
        path: Path,
        *,
        kind: str,
        agent: str | None,
        added: list[str],
        created: list[str] | None = None,
        block: bool = False,
        folders: list[Path] | None = None,
        data: bytes | None = _NOT_GIVEN,
        extra: dict | None = None,
    ) -> bytes | None:
        if any(item["file"] == str(path) for item in self.items):
            return data if data is not _NOT_GIVEN else None
        exists = path.exists() if data is _NOT_GIVEN else data is not None
        if data is _NOT_GIVEN:
            data = path.read_bytes() if exists else None
        item = {
            "file": str(path),
            "kind": kind,
            "agent": agent,
            "added": added,
            "created": created or [],
            "block_created": block,
            "folders": [str(folder) for folder in folders or []],
            "before_exists": exists,
            "before_sha256": sha256(data) if data is not None else None,
            "mode": (path.stat().st_mode & 0o7777) if exists else None,
            "link": path.is_symlink(),
            "real": str(path.resolve()),
            "before": None,
            "after_sha256": None,
        } | (extra or {})
        if data is not None:
            name = f"before-{len(self.items)}"
            self._start()
            atomic_bytes(self.root / name, data, 0o600)
            item["before"] = name
        self.items.append(item)
        self._persist()
        return data

    def forget(self, path: Path) -> None:
        """Drop an item this run did not change, with its backup."""
        kept = []
        for item in self.items:
            if item["file"] == str(path):
                if item["before"]:
                    (self.root / item["before"]).unlink(missing_ok=True)
            else:
                kept.append(item)
        self.items = kept
        self._persist()

    def wrote(self, path: Path, written: bytes) -> None:
        """Record the hash of the exact bytes this run wrote, not whatever the file holds later."""
        for item in self.items:
            if item["file"] == str(path):
                item["after_sha256"] = sha256(written)
        self._persist()

    def finish(self) -> None:
        self._persist()

    def restore(self, item: dict) -> bool:
        """Put the item back as it was before the run; False, touching nothing, when the path no
        longer leads where the run wrote it."""
        path = Path(item["file"])
        if "real" in item and str(path.resolve()) != item["real"]:
            return False
        if item["before_exists"]:
            name = item.get("before")
            if not isinstance(name, str) or not name or Path(name).name != name:
                raise InstallFault(f"the manifest names a backup outside its run: {name!r}")
            atomic_bytes(path, (self.root / name).read_bytes(), item["mode"])
        else:
            remove_created(path)
        return True

    def rollback(self) -> None:
        errors = []
        for item in reversed(self.items):
            try:
                path = Path(item["file"])
                unchanged = (
                    sha256(path.read_bytes()) == item["before_sha256"]
                    if path.exists() and item["before_exists"]
                    else not path.exists() and not item["before_exists"]
                )
                if unchanged:
                    continue
                if not self.restore(item):
                    errors.append(str(path))
                elif item["before_exists"] and sha256(path.read_bytes()) != item["before_sha256"]:
                    errors.append(str(path))
            except OSError as error:
                errors.append(f"{item['file']} ({error})")
        prune_created(self.items)
        if errors:
            raise InstallFault(
                f"the run could not be restored at: {', '.join(errors)}",
                impact="the files named above may still hold this run's changes",
            )
        if self.started and self.root.exists():
            shutil.rmtree(self.root)
