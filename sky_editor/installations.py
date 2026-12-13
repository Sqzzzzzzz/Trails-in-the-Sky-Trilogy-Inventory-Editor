"""Find local Sky game archives without starting Steam or walking drives."""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path

from . import GAMES, discovery
from .game_archives import parse_index
from .storage import read_limited

_MAX_INDEX = 1 << 20
_VDF_PAIR = re.compile(r'"(path|appid|installdir|[0-9]{1,3})"\s*"([^"\r\n]{1,2048})"', re.IGNORECASE)
# Zero-size placeholders for some SC sprites remain in the 3rd index.
_MARKERS = {
    "fc": {b"H_STCHR0._CH", b"H_STCHR1._CH"},
    "sc": {b"H_STCH30._CH", b"H_STCH31._CH", b"H_STCH33._CH", b"H_STCH34._CH"},
    "3rd": {b"H_STCH16._CH", b"H_STCH17._CH", b"H_STCH18._CH", b"H_STCH35._CH", b"H_STCH36._CH"},
}
_EXECUTABLE = {"fc": "ed6_win", "sc": "ed6_win2", "3rd": "ed6_win3"}


def _local_file(path: Path) -> int:
    """Return size only for a regular file reached via a local, non-redirected path."""
    if not path.is_absolute() or ".." in path.parts or len(path.parts) > 64 or "\0" in str(path):
        return -1
    if os.name == "nt":
        import ctypes

        # Exclude UNC and device paths *before* any filesystem lookup, then
        # exclude mapped network drives. Reparse points can redirect off drive.
        if not re.fullmatch(r"[a-zA-Z]:", path.drive):
            return -1
        if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3, 5, 6):
            return -1
    elif path.anchor == "//":
        return -1
    try:
        for part in (*reversed(path.parents), path):
            info = part.lstat()
            if stat.S_ISLNK(info.st_mode) or (
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            ):
                return -1
        return info.st_size if stat.S_ISREG(info.st_mode) else -1
    except (OSError, ValueError):
        return -1


def has_game_files(game: str, folder: Path) -> bool:
    """Confirm a bounded icon entry and identify the edition by active sprite names."""
    if game not in GAMES:
        return False
    index = folder / ("ED6_DT00.dir" if game == "fc" else "ED6_DT20.dir")
    if not 16 < _local_file(index) <= _MAX_INDEX:
        return False
    try:
        entries = parse_index(read_limited(index, _MAX_INDEX))
    except (OSError, ValueError):
        return False
    size = _local_file(index.with_suffix(".dat"))
    active = set()
    icon_found = False
    for name, length, offset in entries:
        if not length:
            continue
        if name.replace(b" ", b"") == b"H_ICON1._CH":
            if icon_found or length > _MAX_INDEX or offset + length > size:
                return False
            icon_found = True
        active.add(name)
    if not icon_found:
        return False
    matches = {key for key, markers in _MARKERS.items() if active & markers}
    if matches:
        return matches == {game}
    # Some releases may lack those sprites. In that case require a unique EXE
    # signature by filename only. No executable is ever opened or launched.
    return {
        key
        for key, prefix in _EXECUTABLE.items()
        if any(_local_file(folder / (prefix + suffix)) > 0 for suffix in (".exe", "_DX9.exe"))
    } == {game}


def _vdf_pairs(path: Path):
    """Read only the quoted pairs needed from Steam's text metadata."""
    if not 0 < _local_file(path) <= _MAX_INDEX:
        return
    try:
        data = read_limited(path, _MAX_INDEX)
        if len(data) > _MAX_INDEX:
            return
        text = data.decode("utf-8-sig")
    except (OSError, ValueError):
        return
    for match in _VDF_PAIR.finditer(text):
        key, value = match.groups()
        if "\0" not in value:
            yield key.lower(), value.replace("\\\\", "\\")


def _steam_roots():
    registry = discovery._registry_path
    yield registry("HKEY_CURRENT_USER", r"Software\Valve\Steam", "SteamPath")
    for prefix in (r"SOFTWARE\WOW6432Node", "SOFTWARE"):
        yield registry("HKEY_LOCAL_MACHINE", prefix + r"\Valve\Steam", "InstallPath")
    for key in ("ProgramFiles(x86)", "ProgramFiles"):
        if folder := os.environ.get(key):
            yield Path(folder) / "Steam"


def _libraries():
    for root in dict.fromkeys(_steam_roots()):
        if not root:
            continue
        yield root / "steamapps"
        # In older library lists the numeric key maps directly to a path.
        for subdir in ("steamapps", "config"):
            extra = set()
            for key, value in _vdf_pairs(root / subdir / "libraryfolders.vdf"):
                if key == "path" or key.isdecimal():
                    base = Path(value)
                    if base.is_absolute() and base not in extra:
                        extra.add(base)
                        yield base / "steamapps"
                        if len(extra) >= 32:
                            break


def _candidates(game: str):
    app_id = discovery._LAYOUTS[game].app_id
    standard = f"Trails in the Sky {GAMES[game]}"
    if "SKY_STEAM_COMMON" in os.environ:
        common = os.environ["SKY_STEAM_COMMON"]
        if common:
            yield Path(common) / standard
        return
    for prefix in ("SOFTWARE", r"SOFTWARE\WOW6432Node"):
        key = prefix + rf"\Microsoft\Windows\CurrentVersion\Uninstall\Steam App {app_id}"
        if directory := discovery._registry_path("HKEY_LOCAL_MACHINE", key, "InstallLocation"):
            yield directory
    for library in dict.fromkeys(_libraries()):
        manifest = dict(_vdf_pairs(library / f"appmanifest_{app_id}.acf"))
        name = manifest.get("installdir", "")
        # Never let an untrusted appmanifest escape steamapps/common.
        if (
            manifest.get("appid") == app_id
            and name not in ("", ".", "..")
            and not re.search(r'[\\/:*?"<>|\x00-\x1f]', name)
            and name == name.rstrip(" .")
        ):
            yield library / "common" / name
        yield library / "common" / standard


def candidate_folders(game: str, manual: Path | None = None) -> list[Path]:
    """Return possible local installs. Text and graphics validate their own files."""
    if game not in GAMES:
        raise ValueError(game)
    candidates = ([manual] if manual else []) + list(_candidates(game))
    return list(dict.fromkeys(candidates))


def installation_folders(game: str, manual: Path | None = None) -> list[Path]:
    """Valid installations in priority order, with an explicit choice first."""
    return [folder for folder in candidate_folders(game, manual) if has_game_files(game, folder)]
