"""Inventory controller. It only ever serializes a delta against immutable input bytes."""

from __future__ import annotations

import csv
import io
import os
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .adapters import ADAPTERS, SaveError
from .catalog import Item, load_catalog
from .names import item_name
from .storage import (
    StorageError,
    check_profile_path,
    ensure_original,
    local_dir,
    publish,
    read_limited,
    transaction_lock,
    unchanged,
)


@dataclass(frozen=True, slots=True)
class ItemChange:
    item_id: int
    before: int
    after: int


def differences(before: dict[int, int], after: dict[int, int]) -> list[ItemChange]:
    return [
        ItemChange(i, before.get(i, 0), after.get(i, 0))
        for i in sorted(before.keys() | after.keys())
        if before.get(i, 0) != after.get(i, 0)
    ]


def _destination(path: Path, extension: str, error: str) -> Path:
    path = Path(path)
    if path.name in ("", "..") or path.is_dir():
        raise IsADirectoryError(path)
    if not path.suffix:
        path = path.with_suffix(extension)
    if path.suffix.lower() != extension:
        raise StorageError(error)
    return path


class EditorCore:
    def __init__(self, game: str, root: Path | None = None):
        self.game = game
        self.adapter = ADAPTERS[game]
        self.catalog = load_catalog(game)
        self.limits = {i: row.limit for i, row in self.catalog.items()}
        self.editable_ids = frozenset(i for i, limit in self.limits.items() if limit)
        self.profile = root or local_dir()
        self.backup_dir = self.profile / "Backups" / game
        self.source: Path | None = None
        self._source_stat: os.stat_result | None = None
        self.original = b""
        self.before: dict[int, int] = {}
        self.items: dict[int, int] = {}
        self.undo_stack: deque[dict[int, int]] = deque(maxlen=100)
        self.redo_stack: deque[dict[int, int]] = deque(maxlen=100)

    def item(self, item_id: int) -> Item:
        row = self.catalog.get(item_id)
        return row or Item(item_id, f"ID {item_id:04}", "", "other", -1, 0)

    @property
    def dirty(self) -> bool:
        return self.before != self.items

    @property
    def changes(self) -> list[ItemChange]:
        return differences(self.before, self.items)

    def _accept(self, path: Path, data: bytes, identity: os.stat_result) -> None:
        items = self.adapter.read(data)
        self.source = path
        self._source_stat = identity
        self.original = data
        self.before = items
        self.items = items.copy()
        self.undo_stack.clear()
        self.redo_stack.clear()

    def open_file(self, path: Path) -> None:
        try:
            path = Path(path).expanduser().absolute()
        except RuntimeError as exc:
            raise OSError(str(exc)) from exc
        start = path.stat()
        if start.st_size != self.adapter.size:
            raise StorageError("save_size")
        data = read_limited(path, self.adapter.size)
        end = path.stat()
        if not unchanged(start, end):
            raise StorageError("changed_file")
        self._accept(path, data, end)

    def _loaded(self) -> Path:
        if self.source is None:
            raise StorageError("no_file")
        return self.source

    def change(self, quantities: dict[int, int]) -> bool:
        self._loaded()
        # Validate even a no-op request. Existing out-of-range stacks stay untouched
        # unless the user explicitly changes that item.
        staged = self.items.copy()
        for key, quantity in quantities.items():
            if type(key) is not int or not self.limits.get(key):
                raise SaveError("save_item")
            if type(quantity) is not int or not 0 <= quantity <= self.limits[key]:
                raise SaveError("save_quantity")
            if quantity:
                staged[key] = quantity
            else:
                staged.pop(key, None)
        if staged == self.items:
            return False
        if len(staged) > self.adapter.capacity:
            raise SaveError("save_capacity")
        # Restoring a deleted row restores its original slot in the logical order.
        ordered = {i: staged[i] for i in self.before if i in staged}
        ordered.update(staged)
        self.undo_stack.append(self.items)
        self.redo_stack.clear()
        self.items = ordered
        return True

    def undo(self) -> None:
        if self.undo_stack:
            self.redo_stack.append(self.items)
            self.items = self.undo_stack.pop()

    def redo(self) -> None:
        if self.redo_stack:
            self.undo_stack.append(self.items)
            self.items = self.redo_stack.pop()

    def reset(self) -> None:
        if self.dirty:
            self.undo_stack.append(self.items)
            self.redo_stack.clear()
            self.items = self.before.copy()

    def payload(self) -> bytes:
        self._loaded()
        delta = {i: q for i, q in self.items.items() if q != self.before.get(i)}
        delta.update({i: 0 for i in self.before if i not in self.items})
        result = self.adapter.patch(self.original, delta, self.limits)
        if self.adapter.read(result) != self.items:
            raise SaveError("save_verify")
        return result

    def backup(self) -> Path:
        source = self._loaded()
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        path = self.backup_dir / f"{source.stem[:80]}.{stamp}.bak"
        check_profile_path(self.profile, path)
        publish(path, self.original)
        return path

    @property
    def can_overwrite(self) -> bool:
        return (
            self.source is not None
            and self.source.suffix.lower() == ".sav"
            and not self.source.is_symlink()
        )

    def overwrite_with_backup(self) -> Path | None:
        source = self._loaded()
        if not self.can_overwrite:
            raise StorageError("copy_only")
        if not self.dirty:
            return None
        data = self.payload()
        with transaction_lock(source):
            ensure_original(source, self.original, self._source_stat)
            backup = self.backup()
            identity = publish(source, data, expected=self.original, identity=self._source_stat)
            self._accept(source, data, identity)
        return backup

    def save_copy(self, destination: Path) -> Path:
        source = self._loaded()
        destination = _destination(destination, ".sav", "copy_extension").absolute()
        if destination.exists():
            raise FileExistsError(destination)
        # A disappeared original must not be silently recreated as its own copy.
        if Path(os.path.realpath(destination)) == Path(os.path.realpath(source)):
            raise StorageError("changed_file")
        publish(destination, self.payload())
        return destination

    def compare(self, path: Path) -> list[ItemChange]:
        self._loaded()
        other = self.adapter.read(read_limited(path, self.adapter.size))
        return differences(self.items, other)

    def export_csv(self, destination: Path, *, language: str = "en") -> Path:
        self._loaded()
        destination = _destination(destination, ".csv", "csv_extension")
        out = io.StringIO(newline="")
        writer = csv.writer(out)
        writer.writerow(
            ["ID", "Название", "Количество"] if language == "ru" else ["ID", "Name", "Quantity"]
        )
        for i, qty in self.items.items():
            name = item_name(self.item(i), language)
            if name.lstrip().startswith(("=", "+", "-", "@")):
                name = "'" + name
            writer.writerow([i, name, qty])
        publish(destination, out.getvalue().encode("utf-8-sig"))
        return destination
