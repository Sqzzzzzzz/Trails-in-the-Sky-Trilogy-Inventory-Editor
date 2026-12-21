"""Verified file transactions and local preferences. No game-folder configuration files."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path

from . import GAMES, TITLE
from .adapters import ADAPTERS


class StorageError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def local_dir() -> Path:
    if override := os.environ.get("SKY_EDITOR_HOME"):
        return Path(override)
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / TITLE


class RedirectedProfileError(OSError):
    code = "redirected_profile"


def check_profile_path(root: Path, path: Path) -> None:
    """Reject links and directory junctions inside the application's own profile."""
    relative = path.relative_to(root)
    if ".." in relative.parts:
        raise RedirectedProfileError(str(path))
    current = root
    for part in ("", *relative.parts):
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            return
        if stat.S_ISLNK(info.st_mode) or (
            os.name == "nt"
            and getattr(info, "st_reparse_tag", 0)
            in (stat.IO_REPARSE_TAG_MOUNT_POINT, stat.IO_REPARSE_TAG_SYMLINK)
        ):
            raise RedirectedProfileError(str(current))


def read_limited(path: Path, size: int) -> bytes:
    with path.open("rb") as stream:
        return stream.read(size + 1)


def unchanged(start: os.stat_result, end: os.stat_result) -> bool:
    return (
        os.path.samestat(start, end)
        and start.st_size == end.st_size
        and start.st_mtime_ns == end.st_mtime_ns
    )


def _verify(
    path: Path, content: bytes, error: str, identity: os.stat_result | None = None
) -> os.stat_result:
    """Check both sides of the read for in-place writes or replacement by another slot."""
    try:
        start = path.stat()
        if (
            path.is_symlink()
            or (identity is not None and not os.path.samestat(identity, start))
            or read_limited(path, len(content)) != content
            or not unchanged(start, path.stat())
        ):
            raise StorageError(error)
        return start
    except FileNotFoundError as exc:
        raise StorageError(error) from exc


def ensure_original(path: Path, original: bytes, identity: os.stat_result | None = None) -> None:
    _verify(path, original, "changed_file", identity)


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
    path: Path,
    content: bytes,
    *,
    expected: bytes | None = None,
    identity: os.stat_result | None = None,
    preferences: bool = False,
) -> os.stat_result:
    """Flush and check a sibling file. A new copy must never replace a file by accident."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, filename = tempfile.mkstemp(prefix=".sky-", suffix=".tmp", dir=path.parent)
    temp = Path(filename)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        _verify(temp, content, "write_verify")
        if expected is not None:
            ensure_original(path, expected, identity)
            os.replace(temp, path)
        elif preferences:
            os.replace(temp, path)
        elif os.name == "nt":
            os.rename(temp, path)
        else:
            os.link(temp, path)
        return _verify(path, content, "write_verify")
    finally:
        temp.unlink(missing_ok=True)


def _valid_folder(value: object) -> bool:
    # JSON can represent unpaired UTF-16 surrogates, which break the next UTF-8 save.
    return (
        isinstance(value, str) and 0 < len(value) <= 32767 and not re.search(r"[\0\ud800-\udfff]", value)
    )


class Preferences:
    def __init__(self, root: Path | None = None):
        self.root = root or local_dir()
        self.path = self.root / "settings.json"
        self.warning = ""
        self._read_error = False
        self._has_settings = False
        data = {}
        try:
            check_profile_path(self.root, self.path)
            raw = json.loads(read_limited(self.path, 1024 * 1024))
            if isinstance(raw, dict):
                data = raw
                self._has_settings = True
                if type(data.get("autoload", True)) is not bool:
                    self.warning = "Invalid autoload setting"
            else:
                self.warning = "Invalid settings format"
        except FileNotFoundError:
            pass
        except (OSError, ValueError, RecursionError) as exc:
            self._read_error = isinstance(exc, OSError)
            self.warning = str(exc)
        self.language = "en" if data.get("language") == "en" else "ru"
        self.game = next((game for game in GAMES if game == data.get("game")), "fc")
        # If the startup preference is unavailable, do not open an arbitrary slot.
        self.autoload = not self.warning and data.get("autoload", True) is True
        # Versions through 1.0.3 rewrite settings.json without unknown fields. Keep an opt-out
        # valid even if an older portable copy still shares this profile.
        self.update_path = self.root / "updates.json"
        self.auto_updates = self._read_updates() and not self.warning
        self._previous_updates = self.auto_updates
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
                {n for n in stars if type(n) is int and 0 < n <= ADAPTERS[game].last_id}
                if isinstance(stars, list)
                else set()
            )
            folder = row.get("folder")
            if _valid_folder(folder):
                self.folders[game] = folder
            install = row.get("game_folder")
            if _valid_folder(install):
                self.game_folders[game] = install
        self._previous = self._snapshot()

    def _read_updates(self) -> bool:
        try:
            check_profile_path(self.root, self.update_path)
            return read_limited(self.update_path, 16) == b"true"
        except FileNotFoundError:
            return True
        except OSError:
            return False

    def _snapshot(self) -> dict:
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
        return data

    def _merge(self, current: dict) -> dict:
        """Only persist this window's changes. Other windows may use a different game."""
        latest = Preferences(self.root)
        # A sharing violation is different from a missing or malformed file.
        # Leave the last good settings and our pending changes intact for retry.
        if latest._read_error:
            raise OSError(latest.warning)
        if not latest._has_settings:
            return current
        merged = latest._previous
        for key in ("language", "game", "autoload", "show_readonly"):
            if current[key] != self._previous[key]:
                merged[key] = current[key]
        for game in GAMES:
            now, before, target = current[game], self._previous[game], merged[game]
            for key in ("folder", "game_folder"):
                if now[key] != before[key]:
                    target[key] = now[key]
            added = set(now["favorites"]) - set(before["favorites"])
            removed = set(before["favorites"]) - set(now["favorites"])
            target["favorites"] = sorted((set(target["favorites"]) | added) - removed)
        return merged

    def save(self) -> None:
        try:
            current = self._snapshot()
            check_profile_path(self.root, self.path)
            self.root.mkdir(parents=True, exist_ok=True)
            with transaction_lock(self.path):
                if self.auto_updates != self._previous_updates:
                    check_profile_path(self.root, self.update_path)
                    publish(
                        self.update_path, b"true" if self.auto_updates else b"false", preferences=True
                    )
                    self._previous_updates = self.auto_updates
                data = self._merge(current)
                check_profile_path(self.root, self.path)
                publish(
                    self.path, json.dumps(data, ensure_ascii=False, indent=2).encode(), preferences=True
                )
            self._previous = current
            self.warning = ""
        except (OSError, ValueError, RuntimeError) as exc:
            self.warning = str(exc)
