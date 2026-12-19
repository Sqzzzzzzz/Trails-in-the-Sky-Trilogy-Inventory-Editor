"""Synthetic contracts and optional, read-only tests of local fixture copies."""

import json
import os
import struct
from dataclasses import replace
from pathlib import Path

import pytest

from sky_editor.adapters import ADAPTERS, Adapter, SaveError

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = Path(os.environ.get("SKY_TEST_SAVES", ROOT / ".work" / "format"))
FOLDERS = {"fc": "FC", "sc": "SC", "3rd": "TC"}

# Keep expected positions independent of the adapter being tested.
LAYOUT = {
    "fc": (212160, 0x24C88, 0x2A6C0),
    "sc": (177184, 0x22ECC, 0x2C),
    "3rd": (184176, 0x22F0C, 0x2C),
}


def sample(adapter: Adapter, items: dict[int, int] | None = None) -> bytes:
    """Make an artificial parser fixture, never a playable save."""
    size, offset, preview = LAYOUT[adapter.game]
    data = bytearray(b"\x5d" * size)
    data[preview : preview + 38400] = b"\x00\xf0" * 19200
    data[offset : offset + 4096] = bytes(4096)
    if adapter.game == "sc":
        data[0x24EE0:0x24EE4] = bytes.fromhex("D6 00 30 00")
    elif adapter.game == "3rd":
        data[0x26760:0x26764] = bytes.fromhex("71 02 30 00")
    if items is None:
        items = {501: 3, 502: 2}
    for index, (item, quantity) in enumerate(items.items()):
        struct.pack_into("<HH", data, offset + index * 4, item, quantity)
    return bytes(data)


@pytest.fixture(params=tuple(LAYOUT))
def adapter(request):
    return ADAPTERS[request.param]


def limits_for(game: str) -> dict[int, int]:
    path = ROOT / "assets" / "catalog" / f"{game}.json"
    return {row["id"]: row["limit"] for row in json.loads(path.read_text(encoding="utf-8"))}


def test_read_write_order_and_zero_padding(adapter):
    assert (adapter.size, adapter.offset, adapter.thumbnail) == LAYOUT[adapter.game]
    assert adapter.end == adapter.offset + 4096
    assert adapter.capacity == 1023
    data = sample(adapter, {503: 4, 501: 2, 502: 3})
    assert list(adapter.read(data).items()) == [(503, 4), (501, 2), (502, 3)]
    limits = {i: 99 for i in range(501, 506)}
    assert adapter.patch(data, {}, limits) == data
    assert adapter.patch(data, {501: 2, 505: 0}, limits) == data
    edited = adapter.patch(data, {501: 0, 503: 3, 505: 4, 504: 1}, limits)
    assert list(adapter.read(edited).items()) == [(503, 3), (502, 3), (505, 4), (504, 1)]
    a = adapter.offset
    assert edited == data[:a] + struct.pack("<8H", 503, 3, 502, 3, 505, 4, 504, 1) + data[a + 16 :]
    cleared = adapter.patch(edited, dict.fromkeys(adapter.read(edited), 0), limits)
    assert cleared == sample(adapter, {})
    assert adapter.read(cleared) == {}
    assert adapter.patch(cleared, {503: 4, 501: 2, 502: 3}, limits) == data


def test_catalog_fits_and_locked_entries_are_protected(adapter):
    limits = limits_for(adapter.game)
    active = {item: n for item, n in limits.items() if n > 0}
    assert 0 < len(active) <= adapter.capacity
    empty = sample(adapter, {})
    filled = adapter.patch(empty, active, limits)
    assert filled == sample(adapter, active)
    assert adapter.read(filled) == active
    for item in limits.keys() - active.keys():
        with pytest.raises(SaveError, match="save_item"):
            adapter.patch(empty, {item: 1}, limits)


def test_only_the_requested_quantity_changes(adapter):
    data = sample(adapter, {505: 7, 501: 17, 510: 2})
    edited = adapter.patch(data, {501: 99}, {501: 99})
    pos = adapter.offset + 6
    assert edited == data[:pos] + b"\x63" + data[pos + 1 :]
    assert adapter.patch(edited, {501: 17}, {501: 99}) == data


def test_old_overlimit_and_unknown_entries_are_preserved():
    adapter = ADAPTERS["sc"]
    data = sample(adapter, {501: 1, 982: 999, 91: 1})
    limits = {501: 99, 982: 99}
    assert adapter.patch(data, adapter.read(data), limits) == data
    edited = adapter.patch(data, {501: 0}, limits)
    assert edited == sample(adapter, {982: 999, 91: 1})
    with pytest.raises(SaveError, match="save_quantity"):
        adapter.patch(data, {982: 100}, limits)
    for quantity in (0, 2):
        with pytest.raises(SaveError, match="save_item"):
            adapter.patch(data, {91: quantity}, limits)


def test_wrong_layout_or_bad_preview(adapter):
    data = sample(adapter)
    for wrong in (data[:-1], data + b"\0"):
        with pytest.raises(SaveError, match="save_size"):
            adapter.patch(wrong, {}, {})
    for other in ADAPTERS.values():
        if other != adapter:
            with pytest.raises(SaveError, match="save_size"):
                other.read(data)
            resized = data[: other.size].ljust(other.size, b"\0")
            with pytest.raises(SaveError, match="save_format"):
                other.read(resized)
    pos = adapter.thumbnail + 38399
    for bad in (bytes(adapter.size), data[:pos] + b"\xef" + data[pos + 1 :]):
        with pytest.raises(SaveError, match="save_format"):
            adapter.read(bad)


def test_hidden_or_malformed_records_are_never_overwritten(adapter):
    data = sample(adapter)
    start = adapter.offset + 4
    for pair in [(0, 3), (502, 0), (501, 1), (503, 1000), (adapter.last_id + 1, 1)]:
        damaged = data[:start] + struct.pack("<HH", *pair) + data[start + 4 :]
        with pytest.raises(SaveError, match="save_format"):
            adapter.patch(damaged, {501: 5}, {501: 99})
    for pos in (adapter.offset + 12, adapter.end - 1):
        damaged = data[:pos] + b"\x01" + data[pos + 1 :]
        with pytest.raises(SaveError, match="save_format"):
            adapter.patch(damaged, {503: 3}, {503: 99})


def test_capacity_is_checked_for_the_entire_batch():
    adapter = replace(ADAPTERS["fc"], capacity=2)
    limits = {501: 99, 502: 99, 503: 99}
    full = sample(adapter)
    with pytest.raises(SaveError, match="save_capacity"):
        adapter.patch(full, {503: 1}, limits)
    assert adapter.patch(full, {503: 1, 501: 0}, limits) == sample(adapter, {502: 2, 503: 1})
    unterminated = sample(adapter, {501: 1, 502: 2, 503: 3})
    with pytest.raises(SaveError, match="save_format"):
        adapter.read(unterminated)


def test_invalid_batch_is_atomic(adapter):
    data = sample(adapter)
    limits = {501: 99, 502: 2}
    for invalid in (3, -1, 0.1, "1", True, False, None, 100000):
        with pytest.raises(SaveError, match="save_quantity"):
            adapter.patch(data, {501: 10, 502: invalid}, limits)
    for item in (True, False, 0, 501.0, "501", -1, 9999, adapter.last_id + 1):
        with pytest.raises(SaveError, match="save_item"):
            adapter.patch(data, {item: 1}, {item: 99})
    for invalid_limit in (0, 100, -1, 1.0, "1", True, None):
        with pytest.raises(SaveError, match="save_item"):
            adapter.patch(data, {501: 1}, {501: invalid_limit})
    assert adapter.read(data) == {501: 3, 502: 2}


def _check_append_and_remove(adapter, data, count, item, limits):
    pos = LAYOUT[adapter.game][1] + 4 * count
    appended = adapter.patch(data, {item: 1}, limits)
    assert appended == data[:pos] + struct.pack("<HH", item, 1) + data[pos + 4 :]
    assert adapter.patch(appended, {item: 0}, limits) == data


def _check_copy(adapter, data, limits):
    start = LAYOUT[adapter.game][1]
    original = adapter.read(data)
    assert adapter.patch(data, {}, limits) == data
    assert adapter.patch(data, original, limits) == data

    missing = next((i for i, n in limits.items() if n and i not in original), None)
    if missing is not None and len(original) == adapter.capacity:
        with pytest.raises(SaveError, match="save_capacity"):
            adapter.patch(data, {missing: 1}, limits)
    elif missing is not None:
        _check_append_and_remove(adapter, data, len(original), missing, limits)

    item = next((i for i in original if limits.get(i, 0) > 0), None)
    if item is None:
        for locked in original:
            with pytest.raises(SaveError, match="save_item"):
                adapter.patch(data, {locked: 0}, limits)
        return
    pos = start + 4 * list(original).index(item)
    removed = adapter.patch(data, {item: 0}, limits)
    last = start + 4 * len(original)
    assert removed == data[:pos] + data[pos + 4 : last] + bytes(4) + data[last:]
    if missing is None or len(original) == adapter.capacity:
        # A complete catalog or a full window needs a deletion before an append.
        _check_append_and_remove(adapter, removed, len(original) - 1, item, limits)

    editable = next((i for i in original if limits.get(i, 0) > 1), None)
    if editable is not None:
        quantity = 1 if original[editable] != 1 else 2
        pos = start + 4 * list(original).index(editable) + 2
        edited = adapter.patch(data, {editable: quantity}, limits)
        assert edited == data[:pos] + struct.pack("<H", quantity) + data[pos + 2 :]


def test_copy_check_with_complete_catalog(adapter):
    limits = limits_for(adapter.game)
    complete = {i: n for i, n in limits.items() if n}
    _check_copy(adapter, sample(adapter, complete), limits)


def test_copy_check_with_only_read_only_entries(adapter):
    limits = limits_for(adapter.game)
    unknown = next(i for i in range(1, adapter.last_id + 1) if i not in limits)
    locked = {i: 1 for i, n in limits.items() if not n}
    _check_copy(adapter, sample(adapter, {unknown: 1, **locked}), limits)


@pytest.mark.parametrize("game", ["sc", "3rd"])
def test_copy_check_with_full_window_and_missing_item(game):
    adapter = ADAPTERS[game]
    full = {i: 1 for i in range(1, 1025) if i != 501}
    data = sample(adapter, full)
    if game == "sc":
        # Public SC slots 002 and 003 contain a second sequence after the window.
        following = bytes.fromhex("5C 03 01 00 08 02 01 00").ljust(4096, b"\0")
        data = data[:0x23ECC] + following + data[0x24ECC:]
    _check_copy(adapter, data, limits_for(game))


def test_copied_game_saves(adapter):
    """SKY_TEST_SAVES can point at a folder of FC, SC and TC save copies."""
    folder = FOLDERS[adapter.game]
    paths = [
        path
        for root in (SAMPLES, SAMPLES / "public")
        for path in (root / folder).glob("*")
        if path.is_file() and path.suffix.casefold() == ".sav"
    ]
    if not paths:
        pytest.skip(f"No {folder} save copies in SKY_TEST_SAVES")
    limits = limits_for(adapter.game)
    for path in paths:
        _check_copy(adapter, path.read_bytes(), limits)


@pytest.mark.parametrize(
    "game,source,target,changes",
    [
        ("fc", "SVDAT110.SAV", "SVDAT111.SAV", {417: 8}),
        ("fc", "SVDAT022.SAV", "SVDAT023.SAV", {532: 1}),
        ("fc", "SVDAT066.SAV", "SVDAT068.SAV", {873: 0}),
        ("sc", "SVDAT026.SAV", "SVDAT027.SAV", {501: 6, 510: 13}),
        ("sc", "Auto0.sav", "SVDAT029.SAV", {505: 0, 572: 0, 501: 6, 506: 2}),
        ("3rd", "SVDAT022.SAV", "SVDAT023.SAV", {368: 6}),
        ("3rd", "SVDAT001.SAV", "SVDAT002.SAV", {808: 1, 501: 8}),
        ("3rd", "Auto0.sav", "Auto1.sav", {862: 0}),
    ],
)
def test_observed_transitions(game, source, target, changes):
    """Reproduce known inventory deltas between MartinF99/Falcom-saves pairs."""
    root = SAMPLES / "public" / FOLDERS[game]
    paths = [root / source, root / target]
    if not all(path.is_file() for path in paths):
        pytest.skip(f"Optional reference pair for {game} is unavailable")
    first, second = (path.read_bytes() for path in paths)
    start = LAYOUT[game][1]
    stop = start + 4096
    expected = first[:start] + second[start:stop] + first[stop:]
    assert ADAPTERS[game].patch(first, changes, limits_for(game)) == expected
