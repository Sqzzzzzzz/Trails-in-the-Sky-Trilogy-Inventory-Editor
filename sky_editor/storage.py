"""Verified file transactions and local preferences. No game-folder configuration files."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from . import GAMES, TITLE


class StorageError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def local_dir() -> Path:
    if override := os.environ.get("SKY_EDITOR_HOME"):
        return Path(override)
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / TITLE


def read_limited(path: Path, size: int) -> bytes:
    with path.open("rb") as stream:
        return stream.read(size + 1)


def ensure_original(path: Path, original: bytes) -> None:
    if path.is_symlink() or read_limited(path, len(original)) != original:
        raise StorageError("changed_file")


@contextmanager
def transaction_lock(path: Path):
    """Serialize editors writing this slot. Windows drops the lock even after a crash."""
    normalized = os.path.normcase(str(path.resolve()))
    key = hashlib.sha256(os.fsencode(normalized)).hexdigest()[:32]
    lock = path.with_name(f".sky-{key}.lock")
    temporary = getattr(os, "O_TEMPORARY", 0)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_RDWR | temporary, 0o600)
    except FileExistsError as exc:
        raise StorageError("save_busy") from exc
    try:
        yield
    finally:
        os.close(fd)
        if not temporary:
            lock.unlink(missing_ok=True)


def publish(
    path: Path, content: bytes, *, expected: bytes | None = None, preferences: bool = False
) -> None:
    """Flush and check a sibling file. A new copy must never replace a file by accident."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, filename = tempfile.mkstemp(prefix=".sky-", suffix=".tmp", dir=path.parent)
    temp = Path(filename)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if read_limited(temp, len(content)) != content:
            raise StorageError("write_verify")
        if expected is not None:
            ensure_original(path, expected)
            os.replace(temp, path)
        elif preferences:
            os.replace(temp, path)
        elif os.name == "nt":
            os.rename(temp, path)
        else:
            os.link(temp, path)
        if read_limited(path, len(content)) != content:
            raise StorageError("write_verify")
    finally:
        temp.unlink(missing_ok=True)


class Preferences:
    def __init__(self, root: Path | None = None):
        self.root = root or local_dir()
        self.path = self.root / "settings.json"
        self.warning = ""
        data = {}
        if self.path.is_file():
            try:
                raw = json.loads(read_limited(self.path, 1024 * 1024))
                if isinstance(raw, dict):
                    data = raw
            except (OSError, ValueError, RecursionError) as exc:
                self.warning = str(exc)
        self.language = "en" if data.get("language") == "en" else "ru"
        self.game = next((game for game in GAMES if game == data.get("game")), "fc")
        self.autoload = data.get("autoload") is not False
        self.show_readonly = data.get("show_readonly") is True
        self.folders: dict[str, str] = {}
        self.game_folders: dict[str, str] = {}
        self.favorites: dict[str, set[int]] = {}
        for game in GAMES:
            row = data.get(game)
            if not isinstance(row, dict):
                row = {}
            stars = row.get("favorites")
            self.favorites[game] = (
                {n for n in stars if type(n) is int and n > 0} if isinstance(stars, list) else set()
            )
            folder = row.get("folder")
            if isinstance(folder, str) and folder and "\0" not in folder:
                self.folders[game] = folder
            install = row.get("game_folder")
            if isinstance(install, str) and 0 < len(install) <= 32767 and "\0" not in install:
                self.game_folders[game] = install

    def save(self) -> None:
        data = {
            "language": self.language,
            "game": self.game,
            "autoload": self.autoload,
            "show_readonly": self.show_readonly,
        }
        for game in GAMES:
            data[game] = {
                "favorites": sorted(self.favorites[game]),
                "folder": self.folders.get(game, ""),
                "game_folder": self.game_folders.get(game, ""),
            }
        try:
            publish(self.path, json.dumps(data, ensure_ascii=False, indent=2).encode(), preferences=True)
            self.warning = ""
        except (OSError, ValueError) as exc:
            self.warning = str(exc)
