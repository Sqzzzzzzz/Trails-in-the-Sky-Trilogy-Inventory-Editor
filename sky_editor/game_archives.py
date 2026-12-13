"""Read-only, bounded ED6 archive and HD tile decoding for the original PC trilogy."""

from __future__ import annotations

import os
import struct
from collections.abc import Iterator
from pathlib import Path

_HEADER = struct.Struct("<8sI4x")
_ENTRY = struct.Struct("<12s4xI12xI")
_MAX_INDEX = 1 << 20
_MAX_MEMBER = 1 << 20
_ROW = struct.Struct("<32H")
_RGBA = struct.Struct("4B")


def _decode_frame(frame: bytes) -> bytes:
    """Falcom mode 2. A flag reservoir initially holds 8 bits, then 16 per refill."""
    src = iter(frame)
    if next(src) != 0:
        raise ValueError("Unsupported compression mode")
    flags = next(src) | 256

    def read_flags(n=1):
        nonlocal flags
        value = 0
        for _ in range(n):
            if flags == 1:
                flags = next(src) + (next(src) << 8) + 65536
            value = (value << 1) + (flags & 1)
            flags >>= 1
        return value

    out = bytearray()
    while len(out) <= 65535:
        if not read_flags():
            out.append(next(src))
            continue
        extended = read_flags()
        distance = (read_flags(5) * 256 if extended else 0) + next(src)
        if extended and distance == 0:
            if next(src, None) is not None:
                raise ValueError("Trailing bytes in ED6 frame")
            return bytes(out)
        if extended and distance == 1:
            long = read_flags()
            length = read_flags(4)
            if long:
                length = length * 256 + next(src)
            out.extend(bytes([next(src)]) * (14 + length))
            continue
        if not 0 < distance <= len(out):
            raise ValueError("Invalid archive back-reference")
        length = 2
        while length < 6 and not read_flags():
            length += 1
        if length == 6:
            length += read_flags(3) if read_flags() else 8 + next(src)
        for _ in range(length):
            out.append(out[-distance])
    raise ValueError("Oversized ED6 frame")


def unpack(data: bytes) -> bytes:
    """Unpack the ED6 mode-2 frames in one member with a fixed output budget."""
    if len(data) > _MAX_MEMBER:
        raise ValueError("Oversized ED6 member")
    cursor = 0
    remaining = None
    decoded = bytearray()
    while cursor < len(data):
        if cursor + 2 > len(data):
            raise ValueError("Incomplete ED6 length")
        end = cursor + struct.unpack_from("<H", data, cursor)[0]
        if end < cursor + 4 or end >= len(data):
            raise ValueError("Invalid ED6 frame bounds")
        if remaining is not None and data[end] != remaining - 1:
            raise ValueError("Invalid ED6 frame count")
        remaining = data[end]
        try:
            frame = _decode_frame(data[cursor + 2 : end])
        except StopIteration as exc:
            raise ValueError("Truncated ED6 command") from exc
        if len(decoded) + len(frame) > _MAX_MEMBER:
            raise ValueError("Oversized ED6 data")
        decoded.extend(frame)
        cursor = end + 1
        if not data[end]:
            if cursor != len(data):
                raise ValueError("Unexpected trailing frame bytes")
            return bytes(decoded)
    raise ValueError("Incomplete ED6 data")


def parse_index(data: bytes) -> Iterator[tuple[bytes, int, int]]:
    """Validate the LB DIR header and yield 12-byte names, sizes and DAT offsets."""
    if not _HEADER.size <= len(data) <= _MAX_INDEX:
        raise ValueError("Invalid archive index size")
    signature, count = _HEADER.unpack_from(data)
    if signature != b"LB DIR\x1a\x00" or len(data) != _HEADER.size + count * _ENTRY.size:
        raise ValueError("Invalid archive index")
    return _ENTRY.iter_unpack(memoryview(data)[_HEADER.size :])


def read_member(directory: Path, archive: str, member: str) -> bytes:
    """Read exactly one compressed member, never the full DAT file."""
    if len(archive) != 2 or not (archive.isascii() and archive.isdecimal()):
        raise ValueError("Invalid ED6 archive number")
    target = member.encode("ascii")
    index = directory / f"ED6_DT{archive}.dir"
    with index.open("rb") as stream:
        entries = stream.read(_MAX_INDEX + 1)
    match = None
    for name, size, offset in parse_index(entries):
        if name.replace(b" ", b"") == target and size:
            if size > _MAX_MEMBER or match is not None:
                raise ValueError(f"Invalid member {member} in {index}")
            match = size, offset
    if match is None:
        raise ValueError(f"Missing {member} in {index}")
    size, offset = match
    with index.with_suffix(".dat").open("rb") as stream:
        if offset + size > os.fstat(stream.fileno()).st_size:
            raise ValueError(f"Invalid bounds for {member}")
        stream.seek(offset)
        data = stream.read(size)
        if len(data) != size:
            raise ValueError(f"Truncated {member}")
    return data


def get_member(directory: Path, archive: str, member: str) -> bytes:
    return unpack(read_member(directory, archive, member))


def decode_icons(raw: bytes, used: set[int]) -> tuple[int, int, bytes]:
    """Return width, height and RGBA8888 bytes on the game's 16-column tile grid."""
    width = 512
    if len(raw) != width * width * 2:
        raise ValueError("Invalid H_ICON1 sheet")
    if not used or any(type(tile) is not int or not 0 <= tile < 256 for tile in used):
        raise ValueError("Invalid HD icon selection")
    height = (max(used) // 16 + 1) * 32
    image = bytearray(width * height * 4)
    for tile in used:
        left, top = tile % 16 * 32, tile // 16 * 32
        visible = False
        for y in range(top, top + 32):
            start = y * width + left
            for index, word in enumerate(_ROW.unpack_from(raw, start * 2), start):
                # The source stores little-endian ARGB4444. Hide RGB when alpha is zero.
                if word >> 12:
                    visible = True
                    _RGBA.pack_into(
                        image,
                        index * 4,
                        (word >> 8 & 15) * 17,
                        (word >> 4 & 15) * 17,
                        (word & 15) * 17,
                        (word >> 12) * 17,
                    )
        if not visible:
            raise ValueError(f"Empty icon {tile}")
    return width, height, bytes(image)
