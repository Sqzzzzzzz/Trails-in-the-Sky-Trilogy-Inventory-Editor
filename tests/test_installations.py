"""Installation probes use synthetic files unless local Steam testing is requested."""

import os
import struct
from pathlib import Path

import pytest

from sky_editor import GAMES, installations
from sky_editor.installations import has_game_files, installation_folders

MARKERS = {
    "fc": b"H_STCHR0._CH",
    "sc": b"H_STCH30._CH",
    "3rd": b"H_STCH16._CH",
}


def fixture_game(folder, game, *, markers=None):
    folder.mkdir(parents=True, exist_ok=True)
    if markers is None:
        markers = [(MARKERS[game], 8)]
        if game == "3rd":
            # SC-only rows exist but are unused in the third game.
            markers.append((MARKERS["sc"], 0))
    records = [(b"H_ICON1 ._CH", 16), *markers]
    archive = folder / ("ED6_DT00.dir" if game == "fc" else "ED6_DT20.dir")
    archive.write_bytes(
        struct.pack("<8sII", b"LB DIR\x1a\0", len(records), 0)
        + b"".join(struct.pack("<12s4xI12xI", name, size, 4) for name, size in records)
    )
    archive.with_suffix(".dat").write_bytes(bytes(20))
    return folder


@pytest.fixture
def steam(tmp_path, monkeypatch):
    primary = tmp_path / "Steam"
    (primary / "steamapps" / "common").mkdir(parents=True)
    for key in ("SKY_STEAM_COMMON", "ProgramFiles(x86)", "ProgramFiles"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(
        installations.discovery,
        "_registry_path",
        lambda branch, key, name: primary if name == "SteamPath" else None,
    )
    return primary


@pytest.mark.parametrize("game", GAMES)
def test_identify_game_including_renamed_directories(tmp_path, game):
    path = fixture_game(tmp_path / "Папка игры", game)
    assert {g for g in GAMES if has_game_files(g, path)} == {game}
    assert not has_game_files("wrong_game", path)


def test_ambiguous_archives_cannot_be_confused(tmp_path):
    path = fixture_game(tmp_path / "SC", "sc", markers=[])
    assert not has_game_files("sc", path)
    exe = path / "ed6_win2_DX9.exe"
    exe.write_bytes(b"synthetic test marker")
    assert has_game_files("sc", path)
    assert not has_game_files("3rd", path)
    (path / "ed6_win3.exe").write_bytes(b"conflicting marker")
    assert not has_game_files("sc", path)
    fixture_game(path, "sc", markers=[(MARKERS["sc"], 8), (MARKERS["3rd"], 8)])
    assert not has_game_files("sc", path) and not has_game_files("3rd", path)


@pytest.mark.parametrize("legacy", [False, True])
def test_secondary_steam_library_from_vdf_and_manifest(steam, tmp_path, legacy):
    second = tmp_path / "Библиотека игр"
    steamapps = second / "steamapps"
    folder = fixture_game(steamapps / "common" / "Custom SC", "sc")
    manifest = steamapps / "appmanifest_251290.acf"
    manifest.write_text('"AppState"\n{\n"appid" "251290"\n"installdir" "Custom SC"\n}', encoding="utf-8")
    path = str(second).replace("\\", "\\\\")
    entry = f'"1" "{path}"' if legacy else f'"1" {{ "path" "{path}" }}'
    metadata = steam / ("config" if legacy else "steamapps") / "libraryfolders.vdf"
    metadata.parent.mkdir(exist_ok=True)
    metadata.write_text(f'"libraryfolders" {{ {entry}\n{entry} }}', encoding="utf-8-sig")
    assert installation_folders("sc") == [folder]
    manifest.write_text('"appid" "436670"\n"installdir" "Custom SC"', encoding="utf-8")
    assert not installation_folders("sc")
    assert installation_folders("sc", folder) == [folder]


def test_default_and_manual_precedence_override_and_dedup(steam, tmp_path, monkeypatch):
    main = fixture_game(steam / "steamapps/common/Trails in the Sky FC", "fc")
    manual = fixture_game(tmp_path / "manual", "fc")
    assert installation_folders("fc", manual) == [manual, main]
    assert installation_folders("fc", main) == [main]
    assert installation_folders("fc", tmp_path / "stale") == [main]
    assert installation_folders("fc", Path("invalid\x00path")) == [main]
    monkeypatch.setenv("SKY_STEAM_COMMON", "")
    assert installation_folders("fc") == []
    assert installation_folders("fc", manual) == [manual]
    isolated = fixture_game(tmp_path / "isolated/Trails in the Sky FC", "fc")
    monkeypatch.setenv("SKY_STEAM_COMMON", str(isolated.parent))
    assert installation_folders("fc", manual) == [manual, isolated]
    with pytest.raises(ValueError):
        installation_folders("unknown")


def test_uninstall_and_program_files(steam, tmp_path, monkeypatch):
    uninstall = fixture_game(tmp_path / "custom TC", "3rd")
    default = fixture_game(steam / "steamapps/common/Trails in the Sky the 3rd", "3rd")
    monkeypatch.setattr(
        installations.discovery,
        "_registry_path",
        lambda branch, key, name: (
            uninstall if name == "InstallLocation" and key.endswith("Steam App 436670") else None
        ),
    )
    monkeypatch.setenv("ProgramFiles(x86)", str(steam.parent))
    assert installation_folders("3rd") == [uninstall, default]
    assert installation_folders("sc") == []


def test_invalid_manifest_cannot_escape_common(steam, tmp_path):
    outside = fixture_game(tmp_path / "elsewhere", "fc")
    manifest = steam / "steamapps/appmanifest_251150.acf"
    for value in ("../../../elsewhere", r"..\..\..\elsewhere", str(outside), "../", ".. ", "NUL:"):
        manifest.write_text(f'"appid" "251150"\n"installdir" "{value}"', encoding="utf-8")
        assert not installation_folders("fc")
    metadata = steam / "steamapps/libraryfolders.vdf"
    metadata.write_bytes(b"\xff\xff")
    assert not installation_folders("fc")


def test_oversized_or_invalid_indices_and_truncated_dat(steam, monkeypatch):
    folder = fixture_game(steam / "steamapps/common/Trails in the Sky SC", "sc")
    index = folder / "ED6_DT20.dir"
    raw = index.read_bytes()
    for invalid in (
        b"malformed",
        raw[:-1],
        raw + b"\0",
        raw.replace(b"H_ICON1", b"H_ICON2"),
        raw.replace(b"H_STCH30._CH", b"H_ICON1 ._CH"),
    ):
        index.write_bytes(invalid)
        assert not has_game_files("sc", folder)
    index.write_bytes(raw)
    index.with_suffix(".dat").write_bytes(bytes(19))
    assert not has_game_files("sc", folder)
    index.write_bytes(bytes(installations._MAX_INDEX + 1))
    (steam / "steamapps/libraryfolders.vdf").write_bytes(bytes(installations._MAX_INDEX + 1))

    def forbid(*args):
        raise AssertionError("Oversized metadata must not be read")

    monkeypatch.setattr(installations, "read_limited", forbid)
    assert not installation_folders("sc")


def test_network_and_traversal_paths_rejected_before_probe(tmp_path, monkeypatch):
    def forbid(*args):
        raise AssertionError("Unexpected filesystem probe")

    monkeypatch.setattr(Path, "lstat", forbid)
    for bad in (Path("//test-server/share/Steam"), tmp_path / ".." / "x", Path("relative")):
        assert not has_game_files("fc", bad)


@pytest.mark.skipif(not os.environ.get("SKY_STEAM_COMMON"), reason="Local Steam data not supplied")
@pytest.mark.parametrize("game", GAMES)
def test_game_archives_against_installed_english_steam_build(game):
    root = Path(os.environ["SKY_STEAM_COMMON"])
    folder = root / f"Trails in the Sky {GAMES[game]}"
    assert installation_folders(game) == [folder]
    assert {key for key in GAMES if has_game_files(key, folder)} == {game}
