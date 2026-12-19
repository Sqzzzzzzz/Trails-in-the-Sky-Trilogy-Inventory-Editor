"""Per-window item graphics, loaded only from local game files or editor artwork."""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QImage, QPixmap

from .catalog import Item, load_catalog
from .game_archives import decode_icons, read_member, unpack
from .hud import BLUE, GOLD, GREEN, WHITE, icon
from .installations import has_game_files, installation_folders
from .storage import check_profile_path, publish, read_limited

_MAGIC = b"SkyIcons\x01"
_TILE = 32
_COLORS = {
    "weapon": "#ffae85",
    "armor": BLUE,
    "accessory": GOLD,
    "consumable": "#80d9ff",
    "key": GOLD,
    "book": "#dbbeff",
    "food": "#ffb78d",
    "material": GREEN,
}
_ELEMENTS = ("#f0b768", "#82caff", "#ff8784", "#76dfae", "#bbc8d8", "#ffe989", "#e7b6ff")


def _sheet(game: str, folder: Path, profile: Path, *, refresh: bool = False) -> tuple[QImage, bool]:
    """Cache only referenced RGBA tiles. Always fingerprint the actual compressed member."""
    used = {row.icon for row in load_catalog(game).values()}
    packed = read_member(folder, "00" if game == "fc" else "20", "H_ICON1._CH")
    key = hashlib.sha256(game.encode() + bytes(sorted(used)) + hashlib.sha256(packed).digest()).digest()
    header = _MAGIC + key
    path = profile / "IconCache" / f"{game}.bin"
    width, height = 512, (max(used) // 16 + 1) * _TILE
    total = len(header) + 32 + width * height * 4
    rgba = None
    if not refresh:
        try:
            check_profile_path(profile, path)
            cache = read_limited(path, total)
            if len(cache) == total and cache.startswith(header):
                payload = cache[len(header) + 32 :]
                if hashlib.sha256(payload).digest() == cache[len(header) : len(header) + 32]:
                    rgba = payload
        except (OSError, ValueError):
            pass
    cached = rgba is not None
    if rgba is None:
        width, height, rgba = decode_icons(unpack(packed), used)
        try:
            check_profile_path(profile, path)
            publish(path, header + hashlib.sha256(rgba).digest() + rgba, preferences=True)
        except (OSError, ValueError):
            # A read-only profile must still be able to display original graphics.
            pass
    image = QImage(rgba, width, height, width * 4, QImage.Format.Format_RGBA8888).copy()
    if image.isNull():
        raise ValueError("Invalid icon grid")
    return image, cached


def _triple(data: bytes, stride: int) -> bytes:
    """Three samples per source pixel with a cubic kernel (a = -0.75) and clamped edges."""
    out = bytearray(len(data) * 3)
    line = _TILE * stride
    for start in range(0, len(data), line):
        for pos in range(start, start + line, stride):
            prev = max(start, pos - stride)
            following = min(start + line - stride, pos + stride)
            left = max(start, prev - stride)
            right = min(start + line - stride, following + stride)
            target = 3 * pos
            out[target + stride : target + 2 * stride] = data[pos : pos + stride]
            for k in range(stride):
                mid = 43 * data[pos + k] + 27
                a, b = data[prev + k], data[following + k]
                lo = (mid + 20 * a - 6 * b - 3 * data[left + k]) // 54
                hi = (mid + 20 * b - 6 * a - 3 * data[right + k]) // 54
                out[target + k] = 0 if lo < 0 else min(lo, 255)
                out[target + 2 * stride + k] = 0 if hi < 0 else min(hi, 255)
    return bytes(out)


def enlarge(tile: QImage) -> QImage:
    """Build a crisp 96px preview once. Interpolate premultiplied colours to avoid edge halos."""
    if tile.width() != _TILE or tile.height() != _TILE:
        raise ValueError("Expected a 32px item")
    fmt = QImage.Format.Format_RGBA8888_Premultiplied
    src = tile.convertToFormat(fmt)
    if src.bytesPerLine() != _TILE * 4:
        src = src.copy()
    return QImage(_preview_bytes(bytes(src.constBits())), 96, 96, 96 * 4, fmt).copy()


@lru_cache(maxsize=96)
def _preview_bytes(original: bytes) -> bytes:
    """Share previews across game switches only when the source pixels match."""
    data = bytearray(original)
    # Gently restore edge contrast on the enlarged view only. Restrict changes
    # to 18 levels and keep the original alpha to avoid bright outlines.
    for y in range(1, _TILE - 1):
        for x in range(1, _TILE - 1):
            start = (y * _TILE + x) * 4
            alpha = original[start + 3]
            if alpha < 32:
                continue
            for i in range(start, start + 3):
                detail = (
                    4 * original[i]
                    - original[i - 4]
                    - original[i + 4]
                    - original[i - 128]
                    - original[i + 128]
                )
                data[i] = min(alpha, max(0, original[i] + max(-18, min(18, round(detail / 8)))))
    rgba = bytearray(_triple(_triple(bytes(data), 4), 96 * 4))
    for pos in range(0, len(rgba), 4):
        alpha = rgba[pos + 3]
        if alpha != 255:
            for n in range(pos, pos + 3):
                rgba[n] = min(rgba[n], alpha)
    return bytes(rgba)


def _fallback(row: Item) -> QIcon:
    if row.icon < 0:
        return icon("inventory", GOLD)
    if row.category == "quartz" and 89 <= row.icon <= 95:
        return icon("quartz", _ELEMENTS[row.icon - 89])
    return icon(row.category, _COLORS.get(row.category, WHITE))


class GameIcons:
    def __init__(self, game: str):
        self.game = game
        self.folder: Path | None = None
        self.sheet = QImage()
        self.cached = False
        self.invalid = False
        self._icons: dict[int, QIcon] = {}
        self._portraits: dict[int, QPixmap] = {}

    @classmethod
    def load(
        cls,
        game: str,
        profile: Path,
        manual: Path | None = None,
        *,
        refresh: bool = False,
        strict: bool = False,
    ) -> GameIcons:
        """Explicit selections never silently resolve to a different install."""
        result = cls(game)
        if strict:
            if manual is None or not has_game_files(game, manual):
                raise ValueError("Missing or incompatible game")
            candidates = [manual]
        else:
            candidates = installation_folders(game, manual)
        for folder in candidates:
            try:
                result.sheet, result.cached = _sheet(game, folder, profile, refresh=refresh)
            except (OSError, ValueError):
                if strict:
                    raise
                continue
            result.folder = folder
            return result
        result.invalid = bool(candidates or manual)
        return result

    def tile(self, index: int) -> QImage:
        return self.sheet.copy(index % 16 * _TILE, index // 16 * _TILE, _TILE, _TILE)

    def icon(self, row: Item) -> QIcon:
        if self.folder is None or row.icon < 0:
            return _fallback(row)
        if row.icon not in self._icons:
            pix = QPixmap.fromImage(self.tile(row.icon))
            result = QIcon(pix)
            result.addPixmap(pix, QIcon.Mode.Selected)
            # A single 32 px QIcon shrinks at high Windows display scales.
            large = pix.scaledToWidth(64, Qt.TransformationMode.SmoothTransformation)
            result.addPixmap(large)
            result.addPixmap(large, QIcon.Mode.Selected)
            self._icons[row.icon] = result
        return self._icons[row.icon]

    def portrait(self, row: Item, side: int, ratio: float) -> QPixmap:
        if self.folder is None or row.icon < 0:
            source = _fallback(row).pixmap(72, 72)
        else:
            if row.icon not in self._portraits:
                self._portraits[row.icon] = QPixmap.fromImage(enlarge(self.tile(row.icon)))
            source = self._portraits[row.icon]
        px = max(1, round(side * ratio))
        result = source.scaled(
            px, px, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        result.setDevicePixelRatio(ratio)
        return result
