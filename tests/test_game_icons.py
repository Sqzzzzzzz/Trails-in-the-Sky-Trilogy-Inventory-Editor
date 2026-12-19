"""Original pixels, cache validity, read-only profiles and display scaling."""

import hashlib
import os

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from sky_editor import GAMES, game_icons
from sky_editor.catalog import load_catalog
from sky_editor.game_icons import GameIcons, enlarge
from sky_editor.installations import installation_folders
from tests.test_catalog_import import REFERENCE


@pytest.fixture(scope="module")
def app():
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("QT_QPA_PLATFORM", "offscreen")
        instance = QApplication.instance() or QApplication(["icon-tests"])
        assert instance.platformName() == "offscreen"
        yield instance


@pytest.fixture
def graphics(tmp_path, monkeypatch):
    folder = tmp_path / "Game"
    folder.mkdir()
    member = folder / "test.bin"
    member.write_bytes(b"R")
    monkeypatch.setattr(game_icons, "installation_folders", lambda *args: [folder])
    monkeypatch.setattr(game_icons, "has_game_files", lambda game, path: path == folder)

    def decode(payload):
        if payload == b"R":
            return b"\x00\xff" * 512**2
        if payload == b"G":
            return b"\xf0\xf0" * 512**2
        raise ValueError("Invalid fixture")

    monkeypatch.setattr(game_icons, "read_member", lambda path, *_: (path / "test.bin").read_bytes())
    monkeypatch.setattr(game_icons, "unpack", decode)
    return member


@pytest.mark.parametrize("game", GAMES)
def test_missing_installation_draws_category_icons_without_files(tmp_path, app, monkeypatch, game):
    monkeypatch.setenv("SKY_STEAM_COMMON", str(tmp_path))
    result = GameIcons.load(game, tmp_path)
    assert not result.folder and not result.cached and result.sheet.isNull()
    for row in load_catalog(game).values():
        assert not result.icon(row).isNull()
    assert result.portrait(load_catalog(game)[501], 63, 2).width() == 126
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("game", GAMES)
def test_cache_refresh_hashes_content_and_rejects_bad_data(tmp_path, graphics, monkeypatch, game):
    root = tmp_path / "Profile"
    cache = root / "IconCache" / f"{game}.bin"
    initial = GameIcons.load(game, root)
    assert initial.folder == graphics.parent and not initial.cached
    assert initial.tile(14).pixelColor(12, 12) == QColor("red")
    original = cache.read_bytes()
    with monkeypatch.context() as patch:
        patch.setattr(game_icons, "unpack", lambda *_: pytest.fail("A warm load must not decompress"))
        warm = GameIcons.load(game, root)
        assert warm.cached and warm.sheet == initial.sheet
    assert not GameIcons.load(game, root, refresh=True).cached
    for damaged in [original[:-5], original + b"x", original[:-1] + bytes([original[-1] ^ 1])]:
        cache.write_bytes(damaged)
        repaired = GameIcons.load(game, root)
        assert repaired.sheet == initial.sheet and not repaired.cached
        assert cache.read_bytes() == original
    # A same-size update is detected even if a game patch restores the old timestamp.
    timestamp = graphics.stat().st_mtime
    graphics.write_bytes(b"G")
    os.utime(graphics, (timestamp, timestamp))
    updated = GameIcons.load(game, root)
    assert not updated.cached and updated.tile(14).pixelColor(12, 12) == QColor("#00ff00")
    graphics.write_bytes(b"!")
    broken = GameIcons.load(game, root)
    assert broken.invalid and broken.sheet.isNull() and not broken.cached
    with pytest.raises(ValueError):
        GameIcons.load(game, root, graphics.parent, strict=True)
    with pytest.raises(ValueError):
        GameIcons.load(game, root, tmp_path / "Other", strict=True)
    assert sorted(graphics.parent.iterdir()) == [graphics]


def test_fresh_load_survives_readonly_cache_and_skips_broken_game(tmp_path, graphics, monkeypatch):
    profile = tmp_path / "profile"
    profile.write_bytes(b"cannot create a directory here")
    monkeypatch.setattr(game_icons, "installation_folders", lambda *args: [tmp_path, graphics.parent])
    result = GameIcons.load("fc", profile)
    assert result.folder == graphics.parent and not result.cached
    assert not result.sheet.isNull() and profile.read_bytes().startswith(b"cannot")


def test_redirected_icon_cache_cannot_read_or_overwrite_other_files(tmp_path, graphics):
    profile = tmp_path / "profile"
    profile.mkdir()
    foreign = tmp_path / "unrelated"
    foreign.mkdir()
    target = foreign / "fc.bin"
    cache = profile / "IconCache"
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(foreign), str(cache))
    else:
        cache.symlink_to(foreign, target_is_directory=True)
    target.write_bytes(b"Unrelated data")
    for refresh in (False, True):
        result = GameIcons.load("fc", profile, refresh=refresh)
        assert result.folder == graphics.parent and not result.cached
        assert target.read_bytes() == b"Unrelated data"
    # Even a valid external cache should not be read through the redirect.
    good = tmp_path / "local"
    GameIcons.load("fc", good)
    target.write_bytes((good / "IconCache" / "fc.bin").read_bytes())
    assert not GameIcons.load("fc", profile).cached


def test_preview_preserves_transparency_edges_native_pixels_and_scale(app, tmp_path, graphics):
    tile = QImage(32, 32, QImage.Format.Format_RGBA8888)
    tile.fill(QColor(255, 0, 0, 0))
    for y in range(7, 26):
        for x in range(4, 17):
            tile.setPixelColor(x, y, QColor(0, 162, 255, 255))
    raw = bytes(tile.constBits())
    enlarged = enlarge(tile)
    assert bytes(tile.constBits()) == raw
    assert enlarged.width() == enlarged.height() == 96
    assert enlarged.pixelColor(0, 0).alpha() == 0
    assert enlarged.pixelColor(25, 30) == tile.pixelColor(8, 10)
    pixel = bytes(enlarged.constBits())
    assert all(max(pixel[p : p + 3]) <= pixel[p + 3] for p in range(0, len(pixel), 4))
    assert not any(pixel[::4]), "Transparent red must not bleed into the visible image"
    with pytest.raises(ValueError):
        enlarge(QImage(16, 16, QImage.Format.Format_RGB32))
    result = GameIcons.load("sc", tmp_path)
    row = load_catalog("sc")[501]
    assert result.icon(row).pixmap(48, 48).width() == 48
    for ratio in (1, 1.25, 1.5, 2):
        pix = result.portrait(row, 72, ratio)
        assert pix.width() == round(72 * ratio)
        assert pix.devicePixelRatioF() == ratio
    assert result.tile(row.icon).pixelColor(12, 12) == QColor("red")


@pytest.mark.skipif(not os.environ.get("SKY_STEAM_COMMON"), reason="Optional installed game check")
@pytest.mark.parametrize("game", GAMES)
def test_real_steam_sheet_at_runtime_and_after_restart(tmp_path, app, game):
    folders = installation_folders(game)
    assert folders
    result = GameIcons.load(game, tmp_path)
    assert result.folder == folders[0] and not result.cached
    assert hashlib.sha256(bytes(result.sheet.constBits())).hexdigest() == REFERENCE[game][1]
    assert all(not result.icon(row).isNull() for row in load_catalog(game).values())
    warm = GameIcons.load(game, tmp_path)
    assert warm.cached and result.sheet == warm.sheet
