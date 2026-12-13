"""Local item tables, including translated synthetic ED6 files and optional Steam copies."""

import hashlib
import os
import shutil
import struct
from dataclasses import replace
from pathlib import Path

import pytest

from scripts.catalog_import import extract
from sky_editor import GAMES, game_text
from sky_editor.catalog import load_catalog
from sky_editor.game_text import read_game_text


def _literal_member(payload):
    """Encode literal-only mode 2 frames for synthetic tables."""
    data = bytearray()
    chunks = [payload[n : n + 32000] for n in range(0, len(payload), 32000)]
    for number, raw in enumerate(chunks):
        frame = bytearray([0])
        size = 8
        while True:
            part, raw = raw[:size], raw[size:]
            # One zero bit per literal. An extended reference at distance zero ends the frame.
            flags = 0 if len(part) == size else 3 << len(part)
            frame.extend((flags & ((1 << size) - 1)).to_bytes(size // 8, "little"))
            frame.extend(part)
            if flags:
                if size - len(part) < 7:
                    frame.extend(struct.pack("<H", flags >> size))
                frame.append(0)
                break
            size = 16
        data.extend(struct.pack("<H", len(frame) + 2))
        data.extend(frame)
        data.append(len(chunks) - number - 1)
    return bytes(data)


def _tables(game, target):
    catalog = load_catalog(game)
    members = {}
    for data_name, strings_name, slots in game_text._PAIRS[game]:
        data = bytearray(2 * len(slots))
        text = bytearray(len(data))
        for i, item in enumerate(slots):
            struct.pack_into("<H", data, 2 * i, len(data))
            struct.pack_into("<H", text, 2 * i, len(text))
            row = catalog.get(item)
            kind = (18 if row.category == "quartz" else row.icon) if row and row.limit else 0
            data.extend(struct.pack("<HxxB25xH4x", item, kind, row.limit if row else 0))
            if game == "3rd":
                text.extend(struct.pack("<I", item))
            name, desc = target if item == 501 else (f"ID {item}".encode(), b"Text")
            text.extend(struct.pack("<HH", len(text) + 4, len(text) + 5 + len(name)))
            text.extend(name + b"\0" + desc + b"\0")
        members[data_name], members[strings_name] = data, text
    return members


def _write(folder, game, tables):
    index = folder / ("ED6_DT02.dir" if game == "fc" else "ED6_DT22.dir")
    header = bytearray(struct.pack("<8sI4x", b"LB DIR\x1a\0", len(tables)))
    data = bytearray()
    for name, raw in tables.items():
        packed = _literal_member(raw)
        member = f"{name:<8}._DT".encode()
        header.extend(struct.pack("<12s4xI12xI", member, len(packed), len(data)))
        data.extend(packed)
    index.write_bytes(header)
    dat = index.with_suffix(".dat")
    dat.write_bytes(data)
    return dat


@pytest.mark.parametrize("game", GAMES)
@pytest.mark.parametrize("encoding", ["cp1251", "utf-8"])
def test_compatible_russian_tables_use_real_archives_and_preserve_ids(game, encoding, tmp_path):
    name = "Травяной бальзам"
    desc = "Целебная мазь\\n#90IВода".encode(encoding) + b"\x81@#186I3"
    pair = name.encode(encoding), desc
    dat = _write(tmp_path, game, _tables(game, pair))
    payload = dat.read_bytes()
    result = read_game_text(game, tmp_path)
    assert result.language == "ru"
    assert result.rows[501] == (name, "Целебная мазь\nВода · Вода 3")
    assert result.rows.keys() == load_catalog(game).keys() and result.rows[502] == ("ID 502", "Text")
    with pytest.raises(TypeError):
        result.rows[501] = ("changed", "bad")
    assert dat.read_bytes() == payload


def test_cache_compares_payload_even_with_unchanged_size_and_timestamp(tmp_path):
    data = _tables("fc", (b"Name A", b"Heals 9 HP"))
    dat = _write(tmp_path, "fc", data)
    info = dat.stat()
    first = read_game_text("fc", tmp_path)
    assert first.language == "en" and first.rows[501] == ("Name A", "Heals 9 HP")
    assert read_game_text("fc", tmp_path) is first
    assert read_game_text("fc", tmp_path, refresh=True) is not first
    data["T_ITEM2"] = data["T_ITEM2"].replace(b"Name A", b"Name B")
    _write(tmp_path, "fc", data)
    os.utime(dat, ns=(info.st_atime_ns, info.st_mtime_ns))
    assert dat.stat().st_size == info.st_size
    assert read_game_text("fc", tmp_path).rows[501][0] == "Name B"
    dat.write_bytes(dat.read_bytes()[:-1])
    with pytest.raises(ValueError):
        read_game_text("fc", tmp_path)


@pytest.mark.parametrize("game,other", [("sc", "3rd"), ("3rd", "sc")])
def test_mixed_installations_never_substitute_another_game(game, other, tmp_path):
    _write(tmp_path, game, _tables(game, (b"Name", b"Description")))
    with pytest.raises(ValueError):
        read_game_text(other, tmp_path)


@pytest.mark.parametrize("game", ["fc", "sc"])
def test_text_pointer_cannot_substitute_another_known_item(game, tmp_path, monkeypatch):
    # FC and SC have no ID in the text record. A swapped pair of pointers
    # still satisfies all the range, length and NUL checks.
    rows = dict(load_catalog(game))
    for key in (501, 502):
        rows[key] = replace(
            rows[key], name=f"ID {key}", source_hash=hashlib.sha256(b"Text").hexdigest()[:16]
        )
    monkeypatch.setattr(game_text, "load_catalog", lambda _: rows)
    tables = _tables(game, (b"ID 501", b"Text"))
    text = tables["T_ITEM2"]
    pos = 501 * 2
    a, b = struct.unpack_from("<HH", text, pos)
    struct.pack_into("<HH", text, pos, b, a)
    _write(tmp_path, game, tables)
    with pytest.raises(ValueError):
        read_game_text(game, tmp_path, refresh=True)

    # An independently repacked patch can store strings in another order.
    # Keep the new names as long as they do not alias another stock record.
    tables["T_ITEM2"] = text.replace(b"ID 501", b"Item B").replace(b"ID 502", b"Item A")
    _write(tmp_path, game, tables)
    translated = read_game_text(game, tmp_path, refresh=True)
    assert translated.rows[501] == ("Item A", "Text")
    assert translated.rows[502] == ("Item B", "Text")


@pytest.mark.parametrize("game", ["sc", "3rd"])
def test_repacked_table_cannot_present_hp_quartz_as_tear_balm(game, tmp_path):
    pair = b"HP 1", b"Max HP+3%"
    assert load_catalog(game)[600].source_hash == hashlib.sha256(pair[1]).hexdigest()[:16]
    _write(tmp_path, game, _tables(game, pair))
    with pytest.raises(ValueError, match="Mismatched ED6 text ID"):
        read_game_text(game, tmp_path, refresh=True)


@pytest.mark.parametrize("member", ["T_ITEM", "T_ITEM2", "T_ITTXT", "T_ITTXT2"])
def test_malformed_table_rejects_the_entire_set(member, tmp_path):
    tables = _tables("3rd", (b"Name", b"Description"))
    blob = tables[member]
    start = struct.unpack_from("<H", blob)[0]
    for offset in (0, 2, start, start + 4):
        original = blob[offset : offset + 2]
        blob[offset : offset + 2] = b"\xff\xff"
        _write(tmp_path, "3rd", tables)
        with pytest.raises(ValueError):
            read_game_text("3rd", tmp_path)
        blob[offset : offset + 2] = original
    blob.pop()
    _write(tmp_path, "3rd", tables)
    with pytest.raises(ValueError):
        read_game_text("3rd", tmp_path)


@pytest.mark.parametrize(
    "name,description",
    [
        (b" ", b"Description"),
        (b"Name", b" "),
        (b"Na\0me", b"Text"),
        (b"\x81", b"Text"),
        ("Мазь".encode("cp1251") + b"\x81", b"Text"),
        (b"Name", "Invalid \ufffd".encode()),
        (b" =1+1", b"Text"),
        ("＋1".encode(), b"Text"),
        (b"Name", b"<img src='file:///anything'>"),
        (b"Name", "Text\u202e".encode()),
        (b"A" * 193, b"Text"),
        (b"Name", b"B" * 2049),
    ],
)
def test_invalid_or_unsafe_text_never_reaches_ui_or_export(name, description, tmp_path):
    _write(tmp_path, "fc", _tables("fc", (name, description)))
    with pytest.raises(ValueError):
        read_game_text("fc", tmp_path)


def test_editable_metadata_mismatch_and_untrusted_paths(tmp_path):
    tables = _tables("sc", (b"Name", b"Text"))
    item = struct.unpack_from("<H", tables["T_ITEM"], 501 * 2)[0]
    tables["T_ITEM"][item + 30] = 50
    _write(tmp_path, "sc", tables)
    for path in (tmp_path, Path("relative"), Path("//host/share")):
        with pytest.raises(ValueError):
            read_game_text("sc", path)
    with pytest.raises(ValueError):
        read_game_text("other", tmp_path)


@pytest.mark.skipif(not os.environ.get("SKY_STEAM_COMMON"), reason="Optional installed game check")
@pytest.mark.parametrize("game", GAMES)
def test_all_steam_strings_match_reference_importer_on_copies(game, tmp_path):
    folder = Path(os.environ["SKY_STEAM_COMMON"]) / f"Trails in the Sky {GAMES[game]}"
    prefix = "0" if game == "fc" else "2"
    before = {}
    for suffix in ("0.dir", "0.dat", "2.dir", "2.dat"):
        source = folder / f"ED6_DT{prefix}{suffix}"
        before[source] = hashlib.sha256(source.read_bytes()).digest()
        shutil.copyfile(source, tmp_path / source.name)
    expected = {r["id"]: (r["name"], r["description"]) for r in extract(game, tmp_path)[0]}
    text = read_game_text(game, tmp_path)
    assert text.language == "en" and text.rows == expected
    assert read_game_text(game, tmp_path) is text
    assert read_game_text(game, tmp_path, refresh=True) == text
    for source, digest in before.items():
        assert hashlib.sha256(source.read_bytes()).digest() == digest
        assert hashlib.sha256((tmp_path / source.name).read_bytes()).digest() == digest
