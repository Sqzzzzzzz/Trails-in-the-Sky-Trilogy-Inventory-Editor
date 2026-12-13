"""Inventory-only codecs for the original Windows Sky trilogy.

The three adapters share the on-disk record format. Offsets and supported
layouts are described in docs/FORMAT.md. A snapshot is always immutable.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from struct import Struct

_RECORD = Struct("<HH")
_PREVIEW_SIZE = 160 * 120 * 2
_OPAQUE = bytes(range(0xF0, 0x100))


class SaveError(ValueError):
    """A stable error code for the GUI to translate."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True, slots=True)
class Adapter:
    game: str
    size: int
    offset: int
    thumbnail: int
    last_id: int
    marker: tuple[int, bytes] | None = None
    # Only use the first 1024 slots, reserving a zero terminator. All three
    # catalogs fit without assuming that more distant zeroed areas are free.
    capacity: int = 1023

    @property
    def end(self) -> int:
        """Exclusive upper bound of the checked window, including terminator."""
        return self.offset + (self.capacity + 1) * _RECORD.size

    def _check_layout(self, data: bytes) -> None:
        if not isinstance(data, bytes):
            raise SaveError("save_format")
        if len(data) != self.size:
            raise SaveError("save_size")
        # SC and the 3rd share a preview offset. Check the game-specific
        # signature too, so padding/truncation cannot masquerade as conversion.
        if self.marker is not None:
            position, signature = self.marker
            if not data.startswith(signature, position):
                raise SaveError("save_format")
        # The upper nibble of each little-endian ARGB4444 pixel is opaque.
        # Deleting all valid high bytes leaves only malformed ones.
        high = data[self.thumbnail + 1 : self.thumbnail + _PREVIEW_SIZE : 2]
        if high.translate(None, _OPAQUE):
            raise SaveError("save_format")

    def read(self, data: bytes) -> dict[int, int]:
        """Read in game order, including valid records unknown to the catalog."""
        self._check_layout(data)
        region = data[self.offset : self.end]
        items: dict[int, int] = {}
        for item, quantity in _RECORD.iter_unpack(region):
            if item == 0 and quantity == 0:
                # Reject holes or unrecognised data instead of overwriting it.
                if any(region[len(items) * _RECORD.size :]):
                    raise SaveError("save_format")
                return items
            # Existing SC saves can contain 999 Dumplings (ID 982). Never
            # clamp an old stack when editing a different one.
            if not 1 <= item <= self.last_id or not 1 <= quantity <= 999 or item in items:
                raise SaveError("save_format")
            items[item] = quantity
        raise SaveError("save_format")  # missing terminator

    def patch(self, data: bytes, changes: Mapping[int, int], limits: Mapping[int, int]) -> bytes:
        """Apply one atomic batch. Quantities are absolute, zero means remove.

        Surviving entries retain their original order. New entries append in
        request order. Unknown or protected entries can only pass through.
        """
        original = self.read(data)
        if not isinstance(changes, Mapping) or not isinstance(limits, Mapping):
            raise SaveError("save_item")
        wanted = original.copy()
        for item, quantity in changes.items():
            if type(item) is not int or not 1 <= item <= self.last_id:
                raise SaveError("save_item")
            if type(quantity) is not int:
                raise SaveError("save_quantity")
            if quantity == original.get(item):
                continue
            limit = limits.get(item)
            if type(limit) is not int or not 1 <= limit <= 99:
                raise SaveError("save_item")
            if not 0 <= quantity <= limit:
                raise SaveError("save_quantity")
            if quantity:
                wanted[item] = quantity
            else:
                wanted.pop(item, None)

        if len(wanted) > self.capacity:
            raise SaveError("save_capacity")
        if wanted == original:
            return data

        # Zero only the slots vacated by deletions. The first unused slot
        # after an append was already verified to be empty by read().
        span = max(len(wanted), len(original)) * _RECORD.size
        block = bytearray(span)
        for index, pair in enumerate(wanted.items()):
            _RECORD.pack_into(block, index * _RECORD.size, *pair)
        start, stop = self.offset, self.offset + span
        view = memoryview(data)
        result = b"".join((view[:start], block, view[stop:]))
        if (
            len(result) != len(data)
            or not result.startswith(view[:start])
            or not result.endswith(view[stop:])
            or tuple(self.read(result).items()) != tuple(wanted.items())
        ):
            raise SaveError("save_verify")
        return result


ADAPTERS: dict[str, Adapter] = {
    "fc": Adapter("fc", 212160, 0x24C88, 0x2A6C0, 1009),
    "sc": Adapter("sc", 177184, 0x22ECC, 0x2C, 1059, (0x24EE0, bytes.fromhex("D6 00 30 00"))),
    "3rd": Adapter("3rd", 184176, 0x22F0C, 0x2C, 1649, (0x26760, bytes.fromhex("71 02 30 00"))),
}
