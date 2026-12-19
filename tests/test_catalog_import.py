"""Integrity checks for the three English PC item lists and their original tile maps."""

import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

import pytest
from PIL import Image

from scripts import catalog_import
from scripts.catalog_fallback import offline_catalog
from scripts.catalog_import import GAMES, extract
from sky_editor import catalog
from sky_editor.game_archives import decode_icons, get_member, parse_index, read_member, unpack

CATALOG = Path(__file__).resolve().parents[1] / "assets" / "catalog"
# Full decoded RGBA snapshots from independently verified local reference PNGs.
# No original sprite data is required in the repository or release archives.
REFERENCE = {
    "fc": (192, "c95f20e37f0d0b3d4f8b3cec430c6178f73774371d4be38f947db7430f825b5c"),
    "sc": (192, "e51f9aa2f5d575d4549d0d048268dd1905b1239098a015e375853490d56b40b6"),
    "3rd": (384, "6c01028469f7b5bb9d7571141e1112a58aa9fd77539c2d4bf05d426b1d8f15b2"),
}


def load_catalog(game):
    return json.loads((CATALOG / f"{game}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("game", "total", "writable", "icons"),
    [("fc", 366, 366, 23), ("sc", 661, 661, 31), ("3rd", 702, 668, 39)],
)
def test_unique_ids_limits_and_tile_indices(game, total, writable, icons):
    rows = load_catalog(game)
    ids = [row["id"] for row in rows]
    assert len(rows) == total
    assert ids == sorted(set(ids)) and ids[0] > 0
    assert sum(row["limit"] > 0 for row in rows) == writable
    assert len({row["icon"] for row in rows}) == icons
    for row in rows:
        assert row["name"] and 0 <= row["limit"] <= 99
        assert row["description"] or row["limit"] == 0
        assert re.fullmatch(r"[a-f0-9]{16}", row["source_hash"])
        assert "#" not in row["description"]
        assert type(row["icon"]) is int and 0 <= row["icon"] < 256
    assert (max(row["icon"] for row in rows) // 16 + 1) * 32 == REFERENCE[game][0]


def test_version_and_name_collisions_and_invalid_entries():
    fc, sc, third = ({row["id"]: row for row in load_catalog(g)} for g in GAMES)
    assert fc[501]["icon"] == sc[501]["icon"] == third[501]["icon"] == 14
    assert "200 HP" in fc[501]["description"] and "800 HP" in sc[501]["description"]
    assert "2000 HP" in third[501]["description"] and "200 HP" in third[515]["description"]
    assert fc[816]["description"] != fc[819]["description"]
    assert len({third[i]["description"] for i in (529, 808, 830)}) == 3
    assert third[210]["description"] != third[241]["description"]
    assert sc[957]["description"] != third[957]["description"]
    assert fc[600]["icon"] == 90 and fc[606]["icon"] == 91
    assert sc[91]["name"] == "0-Type Orbal Gun α" and 91 not in fc
    assert [sc[i]["limit"] for i in [337, 982, 1010, 1015, 1036]] == [5, 99, 2, 3, 3]
    assert third[850]["name"] == third[851]["name"] == "Sealing Stone"
    assert third[850]["limit"] == 1
    assert fc[1000]["limit"] == sc[1000]["limit"] == 99
    assert all(third[i]["limit"] == 0 for i in (520, 526, 680, 690, 990, 997, 1000, 1317, 1466))


@pytest.mark.parametrize("game", GAMES)
def test_offline_cards_cannot_swap_items_with_identical_limits(game, tmp_path, monkeypatch):
    rows = load_catalog(game)
    catalog.verify_offline_cards(game, rows[::-1])
    a, b = (next(row for row in rows if row["id"] == i) for i in (501, 502))
    assert a["limit"] == b["limit"]
    a["id"], b["id"] = b["id"], a["id"]
    folder = tmp_path / "catalog"
    folder.mkdir()
    (folder / f"{game}.json").write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setattr(catalog, "ASSETS", tmp_path)
    catalog.load_catalog.cache_clear()
    try:
        with pytest.raises(ValueError, match="Invalid offline item cards"):
            catalog.load_catalog(game)
    finally:
        catalog.load_catalog.cache_clear()


@pytest.mark.parametrize("data", [b"", b"\0", b"\4\0\1\0x", b"\2\0" + bytes(35)])
def test_import_rejects_truncated_or_overlapping_fixed_records(data):
    with pytest.raises(ValueError):
        catalog_import._offsets(data, 36)


def test_import_rejects_a_pointer_into_a_different_text_record(monkeypatch, tmp_path):
    from tests.test_game_text import _tables

    tables = _tables("fc", (b"Tear Balm", b"Heals 200 HP"))
    tables["T_QUARTZ"] = b"\2\0" + bytes(32)
    strings = tables["T_ITEM2"]
    first, second = struct.unpack_from("<HH", strings)
    strings[first : first + 4] = strings[second : second + 4]
    monkeypatch.setattr(catalog_import, "get_member", lambda _, __, name: tables[name.split(".")[0]])
    with pytest.raises(ValueError, match="Invalid text record offsets"):
        extract("fc", tmp_path)


@pytest.mark.skipif(not os.getenv("SKY_STEAM_COMMON"), reason="Local XSEED PC installation required")
def test_default_import_rejects_displaced_cards_before_writing(tmp_path, monkeypatch):
    def read(folder, archive, name):
        data = bytearray(get_member(folder, archive, name))
        if name == "T_ITEM2._DT":
            # The pointers are still valid, but labels are bound to different IDs.
            a, b = struct.unpack_from("<HH", data, 502 * 2)
            struct.pack_into("<HH", data, 502 * 2, b, a)
        return data

    script = tmp_path / "scripts" / "catalog_import.py"
    monkeypatch.setattr(catalog_import, "__file__", str(script))
    monkeypatch.setattr(catalog_import, "get_member", read)
    monkeypatch.setattr(sys, "argv", [str(script), os.environ["SKY_STEAM_COMMON"], "--game", "fc"])
    with pytest.raises(ValueError, match="Invalid offline item cards"):
        catalog_import.main()
    assert not (tmp_path / "assets").exists()


def test_fc_compares_item_kinds_with_original_hd_tiles():
    rows = {r["id"]: r for r in load_catalog("fc")}
    assert all(rows[i]["icon"] == 14 for i in range(501, 513))
    assert all(rows[i]["icon"] == 8 for i in (211, 212, 213, 214, 217))
    assert all(rows[i]["icon"] == 12 for i in (284, 285))
    assert {r["icon"] for r in rows.values() if r["category"] == "key"} == {16}


def test_monster_quartz_is_read_only():
    rows = load_catalog("3rd")
    restricted = {r["id"]: r["limit"] for r in rows if r["description"].startswith("Monster Only:")}
    assert restricted == {650: 0, 651: 0, 654: 0, 655: 0}
    assert next(row for row in rows if row["id"] == 647)["limit"] == 99


def test_falcom_frame_and_rejected_truncation():
    frame = bytes([6, 0, 0, 6, 65, 0, 0])
    assert unpack(frame) == b"A"
    assert unpack(frame[:-1] + b"\x01" + frame) == b"AA"
    for length in range(len(frame)):
        with pytest.raises(ValueError):
            unpack(frame[:length])
    for broken in (
        bytes([4, 0, 0, 0, 0]),
        bytes([5, 0, 0, 1, 1, 0]),  # back-reference before the beginning
        bytes([7, 0, 0, 6, 65, 0, 9, 0]),  # trailing command
        frame + b"\x00",
        frame[:-1] + b"\x02" + frame,
        bytes(1_048_577),
    ):
        with pytest.raises(ValueError):
            unpack(broken)


def _index(*entries):
    head = struct.pack("<8sI4x", b"LB DIR\x1a\x00", len(entries))
    return head + b"".join(struct.pack("<12s4xI12xI", *row) for row in entries)


def test_packed_member_only_reads_the_bounded_slice(tmp_path):
    frame = bytes([6, 0, 0, 6, 65, 0, 0])
    before = b"prefix" + frame + b"suffix"
    index = tmp_path / "ED6_DT20.dir"
    dat = index.with_suffix(".dat")
    dat.write_bytes(before)
    entries = [(b"H_ICON1 ._CH", 0, 0), (b"H_ICON1 ._CH", len(frame), 6)]
    index.write_bytes(_index(*entries))
    assert list(parse_index(index.read_bytes())) == entries
    assert read_member(tmp_path, "20", "H_ICON1._CH") == frame
    assert get_member(tmp_path, "20", "H_ICON1._CH") == b"A"
    assert index.read_bytes() == _index(*entries)
    assert dat.read_bytes() == before
    with pytest.raises(ValueError):
        read_member(tmp_path, "20", "NOT_HERE")


def test_invalid_or_ambiguous_directory_does_not_read_arbitrary_data(tmp_path):
    index = tmp_path / "ED6_DT00.dir"
    index.with_suffix(".dat").write_bytes(b"X" * 10)
    entry = (b"H_ICON1 ._CH", 6, 2)
    valid = _index(entry)
    for malformed in (
        b"",
        b"X" + valid[1:],
        valid[:8] + bytes(4) + valid[12:],
        valid[:-1],
        valid + b"X",
        bytes(1_048_577),
        _index(entry, entry),
        _index((entry[0], 1024 * 1024 + 1, 0)),
        _index((entry[0], 8, 3)),
        _index((entry[0], 2, 0xFFFFFFFF)),
    ):
        index.write_bytes(malformed)
        with pytest.raises(ValueError):
            read_member(tmp_path, "00", "H_ICON1._CH")
    with pytest.raises(ValueError):
        read_member(tmp_path, "../00", "H_ICON1._CH")


def test_decode_argb4444_selective_tiles_and_transparency():
    raw = bytearray(512 * 512 * 2)
    struct.pack_into("<HH", raw, 0, 0xF123, 0x0123)
    struct.pack_into("<H", raw, 32 * 2, 0xFFFF)
    struct.pack_into("<H", raw, len(raw) - 2, 0x8456)
    width, height, rgba = decode_icons(bytes(raw), {0, 255})
    assert (width, height) == (512, 512)
    assert rgba[:4] == bytes((17, 34, 51, 255))
    assert not any(rgba[4:-4])  # alpha zero and unrequested tile number 1
    assert rgba[-4:] == bytes((68, 85, 102, 136))
    assert decode_icons(bytes(raw), {0})[1] == 32
    for used in (set(), {-1}, {256}, {True}, {2}, {0, 2}):
        with pytest.raises(ValueError):
            decode_icons(bytes(raw), used)
    with pytest.raises(ValueError):
        decode_icons(bytes(raw[:-1]), {0})


def test_cli_only_exports_preview_png_with_explicit_output(tmp_path, monkeypatch):
    script = tmp_path / "scripts" / "catalog_import.py"
    monkeypatch.setattr(catalog_import, "__file__", str(script))
    rows = [
        {
            "icon": 14,
            "name": "Fixture",
            "description": "[Heals 91HP]\nPrivate prose.",
            "category": "consumable",
        }
    ]
    monkeypatch.setattr(catalog_import, "extract", lambda *_: (rows, Image.new("RGBA", (32, 32))))
    args = [str(script), str(tmp_path), "--game", "fc"]
    monkeypatch.setattr(sys, "argv", args)
    catalog_import.main()
    catalog = tmp_path / "assets" / "catalog"
    assert sorted(p.name for p in catalog.iterdir()) == ["fc.json"]
    (offline,) = json.loads((catalog / "fc.json").read_text(encoding="utf-8"))
    assert offline["description"] == "[Restore 91 HP]"
    assert offline["source_hash"] == hashlib.sha256(b"[Heals 91HP]\nPrivate prose.").hexdigest()[:16]
    target = tmp_path / "export"
    monkeypatch.setattr(sys, "argv", [*args, "--out", str(target)])
    catalog_import.main()
    assert sorted(p.name for p in target.iterdir()) == ["fc.json", "fc.png"]
    assert json.loads((target / "fc.json").read_text(encoding="utf-8")) == rows


def test_offline_cards_reject_unknown_text_and_clip_broken_effect_headers():
    row = {"name": "Fixture", "category": "weapon", "description": "[STR+15/RNG+2\nNarrative text."}
    assert offline_catalog([row])[0]["description"] == "[STR+15 / RNG+2]"
    with pytest.raises(ValueError):
        offline_catalog([{**row, "description": "Unreviewed narrative."}])


@pytest.mark.skipif(not os.getenv("SKY_STEAM_COMMON"), reason="Local XSEED PC installation required")
@pytest.mark.parametrize("game", GAMES)
def test_owned_game_reimport(game):
    folder = Path(os.environ["SKY_STEAM_COMMON"]) / f"Trails in the Sky {GAMES[game]}"
    rows, atlas = extract(game, folder)
    offline = offline_catalog(rows)
    assert offline == load_catalog(game)
    for source, card in zip(rows, offline, strict=True):
        desc = source["description"]
        assert card["source_hash"] == hashlib.sha256(desc.encode()).hexdigest()[:16]
        assert not desc or desc != card["description"]
        if source["category"] == "quartz":
            assert sorted(re.findall(r"\d+%?", desc)) == sorted(
                re.findall(r"\d+%?", card["description"])
            )
        if source["category"] in {"weapon", "armor", "accessory", "quartz"}:
            stats = r"[A-Z]{2,3}[+-]\d+%?"
            assert re.findall(stats, desc) == re.findall(stats, card["description"])
    height, expected = REFERENCE[game]
    assert atlas.size == (512, height) and atlas.mode == "RGBA"
    assert hashlib.sha256(atlas.tobytes()).hexdigest() == expected
    for tile in {row["icon"] for row in rows}:
        x, y = tile % 16 * 32, tile // 16 * 32
        assert atlas.crop((x, y, x + 32, y + 32)).getbbox()
    if game == "fc":
        assert atlas.getpixel((14 * 32 + 13, 20)) == (187, 153, 102, 255)
        assert atlas.getpixel((8 * 32 + 13, 20)) == (0, 51, 85, 255)
        assert atlas.getpixel((13, 32 + 20)) == (153, 170, 187, 255)
