"""Read item labels from local Sky archives without importing any editing rules."""

from __future__ import annotations

import hashlib
import re
import struct
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from .catalog import load_catalog
from .game_archives import read_member, unpack
from .installations import _local_file

# These are pointer-table slots, including unused records. Physical record
# order differs from slot order. The 3rd has a sentinel at the end of each pair.
_PAIRS = {
    "fc": (("T_ITEM", "T_ITEM2", range(1010)),),
    "sc": (("T_ITEM", "T_ITEM2", range(1060)),),
    "3rd": (
        (
            "T_ITEM",
            "T_ITTXT",
            (0, *range(100, 290), *range(300, 530), *range(590, 751), *range(800, 1000), 9999),
        ),
        ("T_ITEM2", "T_ITTXT2", (*range(1000, 1650), 9999)),
    ),
}
_ELEMENTS = ("Earth", "Water", "Fire", "Wind", "Time", "Space", "Mirage")
_ELEMENTS_RU = ("Земля", "Вода", "Огонь", "Ветер", "Время", "Пространство", "Мираж")
_CYRILLIC = re.compile("[А-Яа-яЁё]")
_GLYPHS = {ch.encode("cp932"): ch for ch in "’α♪＃\u3000"}
_NATIVE = re.compile(b"(" + b"|".join(map(re.escape, _GLYPHS)) + b")")
_RECORD = struct.Struct("<HBxB25xH4x")
_CONTROL = re.compile(rb"[\x00-\x1f\x7f]")


@dataclass(frozen=True, slots=True)
class GameText:
    rows: Mapping[int, tuple[str, str]]
    language: str


# Keep at most one successful result per game. Compare the compressed bytes
# on every visit, even if a patch kept the archive size and timestamp.
_cache: dict[str, tuple[tuple[bytes, ...], GameText]] = {}


def _decode(raw: bytes) -> str:
    # A translated field can still contain the original CP932 glyphs, e.g.
    # the full-width space separating two quartz stats. Decode those explicitly.
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        parts = _NATIVE.split(raw)
        try:
            text = "".join(_GLYPHS.get(p) or p.decode("utf-8") for p in parts)
        except UnicodeDecodeError:
            text = "".join(_GLYPHS.get(p) or p.decode("cp1251") for p in parts)
            if not _CYRILLIC.search(text) or re.search("[ЀЂ-Џѐђ-џ]", text):
                raise ValueError("Unrecognized item text encoding") from None
    if (
        not text.replace("\u3000", " ").replace("\xa0", " ").isprintable()
        or "<" in text
        or "\ufffd" in text
    ):
        raise ValueError("Invalid characters in item text")
    return text.strip()


def _description(text: str) -> str:
    text = text.replace("\\n", "\n").replace("\u3000", " · ")
    if "#" in text:
        elements = _ELEMENTS_RU if _CYRILLIC.search(text) else _ELEMENTS
        for i, element in enumerate(elements):
            text = text.replace(f"#{89 + i}I", "").replace(f"#{185 + i}I", f"{element} ")
    return text.removeprefix("＃")


def _pointers(table: bytes, count: int) -> tuple[int, ...]:
    if not count * 2 < len(table) <= 65536:
        raise ValueError("Invalid ED6 table size")
    offsets = struct.unpack_from(f"<{count}H", table)
    if offsets[0] != min(offsets) or offsets[0] != count * 2 or len(set(offsets)) != count:
        raise ValueError("Invalid ED6 pointer array")
    return offsets


def _pair(game: str, ids, records: bytes, strings: bytes, result: dict[int, tuple[str, str]]) -> None:
    count = len(ids)
    offsets = _pointers(records, count)
    pointers = _pointers(strings, count)
    if len(records) != count * (2 + _RECORD.size) or sorted(offsets) != list(
        range(2 * count, len(records), _RECORD.size)
    ):
        raise ValueError("Invalid ED6 record boundaries")
    order = sorted(pointers)
    ends = dict(zip(order, [*order[1:], len(strings)], strict=True))
    catalog = load_catalog(game)
    stock = {(row.name, row.source_hash) for row in catalog.values()}
    for item, offset, start in zip(ids, offsets, pointers, strict=True):
        stored, flags, kind, limit = _RECORD.unpack_from(records, offset)
        if stored != item or kind > 31 or limit > 99:
            raise ValueError("Unexpected ED6 item identity or layout")
        end = ends[start]
        # A text record contains the optional 32-bit ID, two 16-bit offsets,
        # then contiguous name and description strings, both NUL terminated.
        if end - start < (10 if game == "3rd" else 6) or end > len(strings):
            raise ValueError("Invalid ED6 text record bounds")
        if game == "3rd":
            if struct.unpack_from("<I", strings, start)[0] != item:
                raise ValueError("Mismatched ED6 text ID")
            start += 4
        name, desc = struct.unpack_from("<HH", strings, start)
        if not (
            name == start + 4
            and name < desc < end
            and desc - name <= 193
            and end - desc <= 2049
            and strings[desc - 1] == strings[end - 1] == 0
        ):
            raise ValueError("Invalid ED6 string offsets")
        title, body = strings[name : desc - 1], strings[desc : end - 1]
        if _CONTROL.search(title) or _CONTROL.search(body):
            raise ValueError("Unexpected control byte in item text")
        row = catalog.get(item)
        if row is None:
            continue
        if row.limit and (
            flags & 0x80 or limit != row.limit or kind != (18 if row.category == "quartz" else row.icon)
        ):
            raise ValueError("Incompatible item metadata")
        label = _decode(title)
        description = _description(_decode(body))
        # Repacked text can be in any physical order. Reject a displaced
        # stock card even when its pointers and numeric record ID look valid.
        signature = label, hashlib.sha256(description.encode()).hexdigest()[:16]
        if signature != (row.name, row.source_hash) and signature in stock:
            raise ValueError("Mismatched ED6 text ID")
        # The same names can appear in both Qt tooltips and exported CSV.
        if (
            not label
            or unicodedata.normalize("NFKC", label).startswith(("=", "+", "-", "@"))
            or (not description and row.limit)
            or item in result
        ):
            raise ValueError("Invalid item label or duplicate ID")
        result[item] = label, description


def read_game_text(game: str, folder: Path, *, refresh: bool = False) -> GameText:
    """Return all supported labels or fail as a unit. Never read or modify a save."""
    if game not in _PAIRS:
        raise ValueError(game)
    archive = "02" if game == "fc" else "22"
    index = folder / f"ED6_DT{archive}.dir"
    if not 16 < _local_file(index) <= 1 << 20 or _local_file(index.with_suffix(".dat")) <= 0:
        raise ValueError("Missing or redirected ED6 item archive")
    blocks = tuple(
        read_member(folder, archive, member + "._DT")
        for records, strings, _ in _PAIRS[game]
        for member in (records, strings)
    )
    previous = _cache.get(game)
    if not refresh and previous and previous[0] == blocks:
        return previous[1]
    rows = {}
    for (_, _, ids), records, strings in zip(_PAIRS[game], blocks[::2], blocks[1::2], strict=True):
        _pair(game, ids, unpack(records), unpack(strings), rows)
    if rows.keys() != load_catalog(game).keys():
        raise ValueError("Incomplete item tables")
    language = "ru" if any(_CYRILLIC.search(s) for pair in rows.values() for s in pair) else "en"
    current = GameText(MappingProxyType(rows), language)
    _cache[game] = blocks, current
    return current
