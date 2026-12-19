"""Read-only save discovery and slot metadata for the Windows Sky releases."""

from __future__ import annotations

import os
import re
import stat
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from .adapters import ADAPTERS

if TYPE_CHECKING:
    from PySide6.QtGui import QImage


@dataclass(frozen=True, slots=True)
class Candidate:
    path: Path
    modified: float


@dataclass(frozen=True, slots=True)
class _Layout:
    local_folder: str
    steam_folder: str
    app_id: str
    frame_offset: int
    clock_offset: int


_LAYOUTS = {
    "fc": _Layout("ED6", "FC", "251150", 0x2A6C0, 0x0C),
    "sc": _Layout("ED_SORA2", "SC", "251290", 0x2C, 0x14),
    "3rd": _Layout("ED_SORA3", "TC", "436670", 0x2C, 0x14),
}
_SLOT = re.compile(r"(?:svdat([0-9]{3,4})|auto[0-9]{1,3})\.sav", re.IGNORECASE)
_SHELL_FOLDERS = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
_SAVED_GAMES = "{4C5C32FF-BB9D-43B0-B5B4-2D72E54EAAA4}"
_WIDTH, _HEIGHT = 160, 120
_FRAME_BYTES = _WIDTH * _HEIGHT * 2


def _registry_path(branch: str, key: str, name: str) -> Path | None:
    try:
        import winreg

        with winreg.OpenKey(getattr(winreg, branch), key) as handle:
            value, _ = winreg.QueryValueEx(handle, name)
        if isinstance(value, str) and value:
            return Path(os.path.expandvars(value))
    except (ImportError, OSError, ValueError):
        pass
    return None


def save_directories(game: str, last: Path | None = None) -> list[Path]:
    """Look in known locations and the user's last folder only; no drive scan."""
    layout = _LAYOUTS[game]
    choices: list[Path] = []
    if last:
        try:
            path = Path(last).expanduser()
            choices.append(path.parent if path.is_file() else path)
        except (OSError, RuntimeError, ValueError):
            # A stale recent entry must not hide valid local and Cloud slots.
            pass

    home = Path(os.environ.get("USERPROFILE") or Path.home())
    bases = [
        home / "Saved Games",
        _registry_path("HKEY_CURRENT_USER", _SHELL_FOLDERS, _SAVED_GAMES),
        Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming"),
    ]
    for base in bases:
        if base:
            choices.append(base / "FALCOM" / layout.local_folder)

    steam = [
        _registry_path("HKEY_CURRENT_USER", r"Software\Valve\Steam", "SteamPath"),
        _registry_path("HKEY_LOCAL_MACHINE", r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
        _registry_path("HKEY_LOCAL_MACHINE", r"SOFTWARE\Valve\Steam", "InstallPath"),
    ]
    for var in ("ProgramFiles(x86)", "ProgramFiles"):
        if os.environ.get(var):
            steam.append(Path(os.environ[var]) / "Steam")
    for root in dict.fromkeys(steam):
        if not root:
            continue
        try:
            for user in (root / "userdata").iterdir():
                if user.name.isdecimal():
                    # The complete trilogy normally shares FC's Cloud directory.
                    for app_id in dict.fromkeys(("251150", layout.app_id)):
                        remote = user / app_id / "remote"
                        choices.extend((remote / layout.steam_folder, remote))
        except OSError:
            continue

    folders: dict[Path, None] = {}
    for folder in choices:
        try:
            if folder.is_dir():
                folders[folder.resolve(strict=True)] = None
        except (OSError, RuntimeError, ValueError):
            continue
    return list(folders)


def discover(game: str, last: Path | None = None) -> list[Candidate]:
    """List matching names and sizes, newest first. Opening always needs validation."""
    expected = ADAPTERS[game].size
    matches: dict[Path, Candidate] = {}
    for folder in save_directories(game, last):
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if not _SLOT.fullmatch(entry.name):
                        continue
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if stat.S_ISREG(info.st_mode) and info.st_size == expected:
                        path = Path(entry.path)
                        matches[path] = Candidate(path, info.st_mtime)
        except OSError:
            continue
    return sorted(matches.values(), key=lambda c: (-c.modified, str(c.path).casefold()))


def free_slot(game: str, last: Path | None = None) -> Path:
    """Reserve existing slots and the open file, even if it disappeared from disk."""
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    base = _registry_path("HKEY_CURRENT_USER", _SHELL_FOLDERS, _SAVED_GAMES) or home / "Saved Games"
    local = base / "FALCOM" / _LAYOUTS[game].local_folder
    used = set()
    copies = set()

    def reserve(name):
        match = _SLOT.fullmatch(name)
        # SVDAT0001 and SVDAT001 both display as slot 01. Only suggest 001–999.
        if match and match[1] and int(match[1]) < 1000:
            used.add(int(match[1]))
        elif name.casefold().startswith("inventory-copy"):
            copies.add(name.casefold())

    if last is not None:
        try:
            last = Path(last).expanduser()
            if not last.is_dir():
                reserve(last.name)
                last = last.parent
        except (OSError, RuntimeError, ValueError):
            last = None
    for folder in save_directories(game, last):
        try:
            for entry in folder.iterdir():
                reserve(entry.name)
        except OSError:
            continue
    start = max(used, default=0) + 1
    number = next((i for i in [*range(start, 1000), *range(1, start)] if i not in used), None)
    if number is None:
        name = "inventory-copy.sav"
        suffix = 2
        while name in copies:
            name = f"inventory-copy-{suffix}.sav"
            suffix += 1
        return (last or local) / name
    return local / f"SVDAT{number:03}.SAV"


def is_candidate(game: str, path: Path) -> bool:
    """Optional cheap frame fingerprint for slot lists, never a write guard."""
    try:
        with Path(path).open("rb", buffering=0) as stream:
            if os.fstat(stream.fileno()).st_size != ADAPTERS[game].size:
                return False
            stream.seek(_LAYOUTS[game].frame_offset)
            sample = stream.read(32)
            return len(sample) == 32 and all(byte >= 0xF0 for byte in sample[1::2])
    except OSError:
        return False


def playtime(game: str, data: bytes) -> str:
    """Format the slot's little-endian millisecond counter without wrapping at 24 h."""
    if len(data) != ADAPTERS[game].size:
        return ""
    milliseconds = struct.unpack_from("<I", data, _LAYOUTS[game].clock_offset)[0]
    minutes, seconds = divmod(milliseconds // 1000, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"


def preview(game: str, data: bytes) -> QImage | None:
    """Decode a native ARGB4444 screenshot. Empty slots may have an all-black frame."""
    if len(data) != ADAPTERS[game].size:
        return None
    start = _LAYOUTS[game].frame_offset
    frame = data[start : start + _FRAME_BYTES]
    if frame == frame[:2] * (_WIDTH * _HEIGHT):
        return None
    from PySide6.QtGui import QImage

    # Windows x64 stores the opaque 0xFRGB words in little-endian order.
    # Detach the thumbnail from the local bytes before returning it to Qt.
    return QImage(frame, _WIDTH, _HEIGHT, _WIDTH * 2, QImage.Format.Format_RGB444).copy()
