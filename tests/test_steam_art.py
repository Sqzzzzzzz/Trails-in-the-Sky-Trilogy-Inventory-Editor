"""The game's banner is part of the editor, independent of any Steam installation."""

import os

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage

from sky_editor import banner, installations, steam_art
from sky_editor.catalog import ASSETS
from sky_editor.steam_art import load_artwork
from tests import test_ui

app = test_ui.app


@pytest.mark.parametrize("game,logo_size", [("fc", (626, 360)), ("sc", (552, 298)), ("3rd", (562, 360))])
def test_load_packaged_artwork_without_steam(monkeypatch, tmp_path, game, logo_size):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SKY_STEAM_COMMON", raising=False)
    monkeypatch.setattr(installations, "_steam_roots", lambda: pytest.fail("unexpected Steam lookup"))
    hero, logo = load_artwork(game)
    assert hero.size().toTuple() == (1920, 620)
    assert logo.size().toTuple() == logo_size and logo.hasAlphaChannel()
    assert hero == QImage(str(ASSETS / "banners" / f"{game}.jpg"))
    assert logo == QImage(str(ASSETS / "banners" / f"{game}-logo.png"))
    assert not list(tmp_path.iterdir())


def test_cache_cannot_override_embedded_images(tmp_path, monkeypatch):
    monkeypatch.setenv("SKY_STEAM_COMMON", str(tmp_path / "steamapps" / "common"))
    cache = tmp_path / "appcache" / "librarycache" / "251150"
    cache.mkdir(parents=True)
    for source, target in (("sc.jpg", "library_hero.jpg"), ("sc-logo.png", "logo.png")):
        (cache / target).write_bytes((ASSETS / "banners" / source).read_bytes())
    hero, logo = load_artwork("fc")
    assert hero == QImage(str(ASSETS / "banners" / "fc.jpg"))
    assert logo == QImage(str(ASSETS / "banners" / "fc-logo.png"))


@pytest.mark.parametrize("game", ["", "FC", "../fc", "tc"])
def test_invalid_chapter(game):
    with pytest.raises(ValueError):
        load_artwork(game)


@pytest.mark.parametrize("name", ["fc.jpg", "fc-logo.png"])
@pytest.mark.parametrize("fault", ["absent", "truncated", "wrong_game"])
def test_bad_packaged_resource(tmp_path, monkeypatch, name, fault):
    monkeypatch.setattr(steam_art, "ASSETS", tmp_path)
    folder = tmp_path / "banners"
    folder.mkdir()
    for filename in ("fc.jpg", "fc-logo.png"):
        data = (ASSETS / "banners" / filename).read_bytes()
        if filename == name:
            if fault == "absent":
                continue
            if fault == "truncated":
                data = data[: len(data) // 2]
            else:
                data = (ASSETS / "banners" / name.replace("fc", "sc")).read_bytes()
        (folder / filename).write_bytes(data)
    with pytest.raises(ValueError, match=name):
        load_artwork("fc")


def test_decoded_banner_cache_rechecks_files_and_isolates_edits(monkeypatch, tmp_path):
    monkeypatch.setattr(steam_art, "ASSETS", tmp_path)
    folder = tmp_path / "banners"
    folder.mkdir()
    for name in ("fc.jpg", "fc-logo.png"):
        (folder / name).write_bytes((ASSETS / "banners" / name).read_bytes())
    hero, logo = load_artwork("fc")
    other_hero, other_logo = load_artwork("fc")
    assert hero.cacheKey() == other_hero.cacheKey()
    assert logo.cacheKey() == other_logo.cacheKey()
    hero.fill(0)
    logo.fill(0)
    assert hero != other_hero and logo != other_logo
    assert load_artwork("fc") == (other_hero, other_logo)
    (folder / "fc.jpg").write_bytes((ASSETS / "banners" / "sc.jpg").read_bytes())
    with pytest.raises(ValueError, match="fc.jpg"):
        load_artwork("fc")


def test_skyline_reuses_only_the_background_for_the_same_size_and_dpi(app, monkeypatch):
    draws = []
    original = banner._landscape

    def count(*args):
        draws.append(1)
        original(*args)

    monkeypatch.setattr(banner, "_landscape", count)
    size = QSize(1367, 107)
    fc = load_artwork("fc")
    first = banner.render_banner(size, 1.0, "fc", *fc, "Inventory")
    expected = first.toImage()
    first.fill(0)
    sc = banner.render_banner(size, 1.0, "sc", *load_artwork("sc"), "Инвентарь")
    assert sc.toImage() != expected
    assert banner.render_banner(size, 1.0, "fc", *fc, "Inventory").toImage() == expected
    assert len(draws) == 1
    for dimensions, ratio in ((size, 1.25), (QSize(1500, 107), 1.25), (QSize(1500, 128), 1.25)):
        frame = banner.render_banner(dimensions, ratio, "fc", *fc, "Inventory")
        assert frame.size() == dimensions * ratio and frame.devicePixelRatioF() == ratio
    assert len(draws) == 4


def test_skyline_reloads_changed_or_missing_svg_even_with_matching_metadata(app, tmp_path, monkeypatch):
    monkeypatch.setattr(banner, "ASSETS", tmp_path)
    svg = tmp_path / "skyline.svg"
    data = (ASSETS / svg.name).read_bytes()
    svg.write_bytes(data)
    info = svg.stat()
    args = (QSize(1440, 114), 1.0, "fc", *load_artwork("fc"), "Inventory")
    first = banner.render_banner(*args).toImage()
    svg.write_bytes(data.replace(b"#21528a", b"#ff0000"))
    os.utime(svg, ns=(info.st_atime_ns, info.st_mtime_ns))
    changed = banner.render_banner(*args).toImage()
    assert changed != first
    svg.unlink()
    assert banner.render_banner(*args).toImage() not in (first, changed)
    svg.write_bytes(data)
    assert banner.render_banner(*args).toImage() == first
