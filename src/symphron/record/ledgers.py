"""One record's ledger folder: the files in it and the two reads its callers ask of it."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from .. import reading
from ..extraction import Cursor
from . import state, view, withdrawals


@dataclass(frozen=True)
class Ledgers:
    """The folder holding one record's ledgers. Every name of a file in it is spelled here, once;
    `agreement()` and `verify_quotes()` are the two reads over them."""

    folder: Path

    def __post_init__(self) -> None:
        object.__setattr__(self, "folder", Path(self.folder))

    def __fspath__(self) -> str:
        return os.fspath(self.folder)

    def __str__(self) -> str:
        return os.fspath(self.folder)

    def __truediv__(self, name: str) -> Path:
        return self.folder / name

    @property
    def words(self) -> Path:
        return self.folder / "words.jsonl"

    @property
    def questions(self) -> Path:
        return self.folder / "questions.jsonl"

    @property
    def readings(self) -> Path:
        return self.folder / "readings.jsonl"

    @property
    def items(self) -> Path:
        return self.folder / "items.jsonl"

    @property
    def original(self) -> Path:
        """The body as it was before the items ledger took over."""
        return self.folder / "body.before-items.md"

    @property
    def destinations(self) -> Path:
        return self.folder / "destinations.jsonl"

    @property
    def destination_mark(self) -> Path:
        return self.folder / "destinations.json"

    @property
    def declared(self) -> Path:
        return self.folder / "declared.json"

    @property
    def deliveries(self) -> Path:
        return self.folder / "deliveries.jsonl"

    @property
    def withdrawals(self) -> Path:
        return self.folder / "withdrawals.jsonl"

    def withdrawn(self) -> set[tuple[str, str]]:
        """The (ledger, message id) pairs a withdrawal covers."""
        return withdrawals.withdrawn(self)

    def live(self) -> withdrawals.Live:
        """One reading of the withdrawals ledger, applied to the rows of the words and questions
        ledgers."""
        return withdrawals.Live(self)

    @property
    def status_folder(self) -> Path:
        return self.folder / "status"

    def status(self, session: str) -> Path:
        return self.status_folder / f"{session}.json"

    @property
    def cursors_folder(self) -> Path:
        return self.folder / "cursors"

    def cursor(self, file: Path) -> Path:
        """Where the cursor of one session record is kept, named by a hash of the record's path."""
        name = hashlib.sha256(str(file).encode("utf-8")).hexdigest()[:16]
        return self.cursors_folder / f"{name}.json"

    def cursors(self) -> dict[Path, Cursor]:
        """The cursors kept in the folder, by the session record each belongs to. Each is written
        in one step, so one that cannot be read was changed by something else; the caller stops on
        it rather than guess which record it belonged to."""
        kept: dict[Path, Cursor] = {}
        folder = self.cursors_folder
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else ():
            try:
                found = reading.loads(path.read_text(encoding="utf-8"))
                kept[Path(found["path"])] = Cursor.from_dict(found)
            except (ValueError, KeyError, TypeError) as error:
                raise ValueError(f"the cursor {path} cannot be read ({error})") from None
        return kept

    def place(self, agent: str, file: Path, session: str | None = None) -> Path:
        """Where a read of one session record stopped: under the agent, named by a hash of the
        record's path — and, for a store holding several sessions, by the session too."""
        folder = self.cursors_folder / agent
        name = hashlib.sha256(str(file).encode("utf-8")).hexdigest()[:16]
        return folder / name / f"{session}.json" if session else folder / f"{name}.json"

    def agreement(self, *, words=None, live=None) -> state.States:
        """The agreement state computed from the words, question and readings ledgers."""
        return state.compute(self, words=words, live=live)

    def verify_quotes(self, items: list[view.Item], *, words=None, live=None):
        """For each (item, quote): where it was said, as the record id and, for one answer of a
        form, its question; None when found nowhere."""
        return view.verify_quotes(items, self, words=words, live=live)
