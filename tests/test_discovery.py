"""Discovery never needs to modify a save or start the game."""

import os
import struct
from pathlib import Path

import pytest

from sky_editor import discovery

GAMES = [
    ("fc", "FC", "ED6", 212160, 0x2A6C0, 0x0C),
    ("sc", "SC", "ED_SORA2", 177184, 0x2C, 0x14),
    ("3rd", "TC", "ED_SORA3", 184176, 0x2C, 0x14),
]


@pytest.mark.parametrize("game,cloud,local,size,frame,clock", GAMES)
def test_discover_windows_paths(monkeypatch, tmp_path, game, cloud, local, size, frame, clock):
    profile, steam, saved = tmp_path / "profile", tmp_path / "Steam", tmp_path / "redirect"
    monkeypatch.setenv("USERPROFILE", str(profile))
    monkeypatch.setenv("APPDATA", str(profile / "appdata"))
    for var in ("ProgramFiles", "ProgramFiles(x86)"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(
        discovery,
        "_registry_path",
        lambda branch, key, name: {"SteamPath": steam, discovery._SAVED_GAMES: saved}.get(name),
    )
    folders = [
        profile / "Saved Games" / "FALCOM" / local,
        saved / "FALCOM" / local,
        profile / "appdata" / "FALCOM" / local,
        steam / "userdata" / "777" / "251150" / "remote" / cloud,
        steam / "userdata" / "888" / "251150" / "remote" / cloud,
    ]
    expected = []
    for k, folder in enumerate(folders):
        folder.mkdir(parents=True)
        path = folder / ("SVDAT002.SAV" if k % 2 else "Auto7.sav")
        path.write_bytes(bytes(size))
        modified = 1700000000 + k
        os.utime(path, (modified, modified))
        expected.append(discovery.Candidate(path.resolve(), modified))
    (folders[-1] / "Auto0.sav").write_bytes(b"short")
    (folders[-1] / "Auto8.sav.bak").write_bytes(bytes(size))
    (folders[-1] / "copy.sav").write_bytes(bytes(size))
    (folders[-1] / "Auto2.sav").mkdir()
    (folders[-1] / "SVDAT001.SAV").write_bytes(bytes(size + 1))

    # Listing is stat-only, even for many slots. Last file and directory dedupe.
    def forbid_read(*args, **kwargs):
        raise AssertionError("Unexpected file open during discovery")

    monkeypatch.setattr(Path, "open", forbid_read)
    assert discovery.discover(game, expected[-1].path) == expected[::-1]
    assert discovery.discover(game, folders[-1]) == expected[::-1]
    assert discovery.discover(game, Path("bad\0folder")) == expected[::-1]


@pytest.mark.parametrize("game,cloud,local,size,frame,clock", GAMES)
def test_slot_metadata(tmp_path, game, cloud, local, size, frame, clock):
    path = tmp_path / "Auto2.sav"
    assert not discovery.is_candidate(game, path)
    path.write_bytes(b"bad")
    assert not discovery.is_candidate(game, path)
    assert discovery.preview(game, b"") is None
    assert discovery.playtime(game, b"") == ""
    data = bytearray(size)
    path.write_bytes(data)
    assert not discovery.is_candidate(game, path)
    struct.pack_into("<I", data, clock, 90061123)
    assert discovery.playtime(game, data) == "25:01:01"
    data[frame : frame + 38400] = b"\x00\xf0" * 19200
    assert discovery.preview(game, bytes(data)) is None
    struct.pack_into("<H", data, frame + 2 * (160 * 3 + 2), 0xFF80)
    path.write_bytes(data)
    assert discovery.is_candidate(game, path)
    image = discovery.preview(game, bytes(data))
    assert (image.width(), image.height()) == (160, 120)
    assert image.pixelColor(2, 3).getRgb() == (255, 136, 0, 255)
    assert image.pixelColor(3, 2).getRgb() == (0, 0, 0, 255)
    assert path.read_bytes() == data


def test_custom_folder_missing_directory_and_stable_order(tmp_path, monkeypatch):
    monkeypatch.setattr(
        discovery, "save_directories", lambda game, last: [tmp_path / "inaccessible", last, last]
    )
    for name in ("svdat012.SAV", "SVDAT003.sav", "aUto6.sAV"):
        path = tmp_path / name
        path.write_bytes(bytes(212160))
        os.utime(path, (1700000000, 1700000000))
    assert [c.path.name for c in discovery.discover("fc", tmp_path)] == [
        "aUto6.sAV",
        "SVDAT003.sav",
        "svdat012.SAV",
    ]


def _sample_paths(cloud):
    base = Path(os.environ.get("SKY_TEST_SAVES", Path(__file__).parents[1] / ".work" / "format"))
    return [
        path
        for root in (base, base / "public")
        for path in (root / cloud).glob("*.[sS][aA][vV]")
        if path.is_file()
    ]


def test_fixture_override_for_copied_slots(tmp_path, monkeypatch):
    monkeypatch.setenv("SKY_TEST_SAVES", str(tmp_path))
    expected = []
    for root in (tmp_path, tmp_path / "public"):
        folder = root / "TC"
        folder.mkdir(parents=True)
        (folder / "other.sav").mkdir()
        path = folder / "Auto0.sav"
        path.touch()
        expected.append(path)
    assert _sample_paths("TC") == expected


@pytest.mark.parametrize("game,cloud,local,size,frame,clock", GAMES)
def test_copied_slots_when_available(game, cloud, local, size, frame, clock):
    paths = _sample_paths(cloud)
    if not paths:
        pytest.skip("Optional save copies not available")
    for path in paths:
        source = path.read_bytes()
        assert discovery.is_candidate(game, path)
        assert len(discovery.playtime(game, source)) >= 8
        preview = discovery.preview(game, source)
        pixels = source[frame : frame + 38400]
        if pixels == pixels[:2] * 19200:
            assert preview is None
        else:
            assert (preview.width(), preview.height()) == (160, 120)
        assert path.read_bytes() == source


def test_next_slot_reserves_cloud_local_and_bad_files(tmp_path, monkeypatch):
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setattr(discovery, "_registry_path", lambda *_: None)
    local = tmp_path / "Saved Games" / "FALCOM" / "ED_SORA2"
    cloud = tmp_path / "remote" / "SC"
    for folder in (local, cloud):
        folder.mkdir(parents=True)
    (cloud / "SVDAT010.SAV").write_bytes(b"malformed")
    (local / "svdat011.sav").touch()
    (cloud / "Auto999.sav").touch()
    assert discovery.free_slot("sc", cloud) == local / "SVDAT012.SAV"
    assert not (local / "SVDAT012.SAV").exists()


@pytest.fixture
def local_only(tmp_path, monkeypatch):
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    for var in ("ProgramFiles", "ProgramFiles(x86)"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(discovery, "_registry_path", lambda *_: None)
    return tmp_path / "Saved Games" / "FALCOM"


@pytest.mark.parametrize("game,cloud,local,size,frame,clock", GAMES)
def test_missing_source_still_reserves_its_number(local_only, game, cloud, local, size, frame, clock):
    folder = local_only / local
    folder.mkdir(parents=True)
    source = folder / "SVDAT001.SAV"
    source.write_bytes(bytes(size))
    assert discovery.free_slot(game, source) == folder / "SVDAT002.SAV"
    source.unlink()
    assert discovery.free_slot(game, source) == folder / "SVDAT002.SAV"
    assert not list(folder.iterdir())


@pytest.mark.parametrize("game,cloud,local,size,frame,clock", GAMES)
def test_discovery_and_copy_agree_on_four_digit_slots(
    local_only, tmp_path, game, cloud, local, size, frame, clock
):
    folder = tmp_path / cloud
    folder.mkdir()
    slot = folder / "sVdAt0001.sAv"
    slot.write_bytes(bytes(size))
    (folder / "SVDAT9999.SAV").touch()
    (folder / "Auto998.sav").touch()
    assert [row.path for row in discovery.discover(game, folder)] == [slot]
    assert discovery.free_slot(game, folder) == local_only / local / "SVDAT002.SAV"


def test_copy_suggestion_keeps_scanning_parent_of_missing_custom_file(local_only, tmp_path):
    custom = tmp_path / "custom"
    custom.mkdir()
    (custom / "SVDAT011.SAV").touch()
    for name in ("restored.bak", "backup", "save.other"):
        assert discovery.free_slot("fc", custom / name) == local_only / "ED6" / "SVDAT012.SAV"


def test_full_slot_list_proposes_a_different_copy_name(local_only, tmp_path, monkeypatch):
    custom = tmp_path / "custom"
    custom.mkdir()
    source = custom / "Inventory-Copy.sav"
    (custom / "inventory-copy-2.SAV").touch()
    real_iterdir = Path.iterdir

    def full(folder):
        yield from real_iterdir(folder)
        if folder == custom:
            for number in range(1, 1000):
                yield custom / f"SVDAT{number:03}.SAV"

    monkeypatch.setattr(Path, "iterdir", full)
    assert discovery.free_slot("fc", source) == custom / "inventory-copy-3.sav"
