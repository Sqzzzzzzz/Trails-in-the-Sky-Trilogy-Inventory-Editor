"""Local packaging checks. The tests never run PyInstaller or touch dist/."""

import hashlib
import os
import struct
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock
from zipfile import ZipFile

import pytest
from PySide6.QtGui import QImage

from scripts import build


@pytest.fixture
def release_tree(tmp_path, monkeypatch):
    root = tmp_path / "source"
    # Copy the real license manifest and texts so checksum validation runs normally.
    licenses = build.ROOT / "licenses"
    paths = {name: name.encode() for name in (*build.SOURCE_FILES, *build.DOCS)}
    for path in (licenses / "sources.json", *licenses.glob("*/*.txt")):
        paths[path.relative_to(build.ROOT).as_posix()] = path.read_bytes()
    for name, payload in paths.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(payload)
    monkeypatch.setattr(build, "ROOT", root)
    exe = tmp_path / build.EXE
    exe.write_bytes(b"test payload")
    return exe


def test_standalone_release_and_separate_developer_artifacts(release_tree):
    extras = {
        ".work/format/FC/SVDAT001.SAV",
        "config/settings.json",
        "assets/draft.png",
        "assets/library_hero.jpg",
        "assets/logo.png",
        "assets/banners/other.jpg",
        "assets/banners/temp.png",
        "assets/catalog/fc.png",
        "assets/catalog/sc.png",
        "assets/catalog/3rd.png",
        "assets/icon-cache/3rd/123.png",
        "icons/fc-copy.png",
        "game/ED6_DT00.dat",
        "game/ED6_DT00.dir",
        "game/H_ICON1._CH",
        "game/ed6_win_DX9.exe",
        "sky_editor/temporary.py",
        "scripts/private.py",
        "tests/test_draft.py",
        "docs/screenshots/fc-ru.png",
        "docs/screenshots/settings-ru.png",
        "docs/screenshots/album/3rd-ru.png",
        "docs/REDDIT.md",
        "dump.dmp",
    }
    for extra in extras:
        path = build.ROOT / extra
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"do not include")
    build.publish_local(release_tree)
    executable = build.ROOT / "dist" / build.EXE
    artifacts = build.ROOT / "artifacts"
    project = artifacts / build.SOURCE_ARCHIVE
    sums = artifacts / "SHA256SUMS.txt"
    assert list(executable.parent.iterdir()) == [executable]
    assert executable.read_bytes() == b"test payload"
    assert set(artifacts.iterdir()) == {project, sums}
    docs = set(build.documents())
    assert "CHANGELOG.md" in docs
    assert "names_ru.json" in build.ASSETS
    assert project.name.endswith(f"_v{build.VERSION}_Source.zip")
    assert set(build.ASSETS) & {"catalog/fc.png", "catalog/sc.png", "catalog/3rd.png"} == set()
    with ZipFile(project) as z:
        assert set(z.namelist()) == docs | set(build.SOURCE_FILES)
        assert {name for name in z.namelist() if name.endswith(".png")} == {
            "assets/concept.png",
            "assets/banners/fc-logo.png",
            "assets/banners/sc-logo.png",
            "assets/banners/3rd-logo.png",
            "docs/screenshots/fc-en.png",
            "docs/screenshots/sc-ru.png",
            "docs/screenshots/3rd-en.png",
            "docs/screenshots/3rd-ru.png",
            "docs/screenshots/orbment.png",
        }
        assert {name for name in z.namelist() if name.endswith(".jpg")} == {
            "assets/banners/fc.jpg",
            "assets/banners/sc.jpg",
            "assets/banners/3rd.jpg",
        }
        for name in (
            "README.md",
            "main.py",
            "sky_editor/names.py",
            "sky_editor/game_archives.py",
            "sky_editor/game_icons.py",
            "sky_editor/game_text.py",
            "sky_editor/banner.py",
            "sky_editor/steam_art.py",
            "sky_editor/resources.py",
            "sky_editor/installations.py",
            "sky_editor/documents.py",
            "tests/test_names.py",
            "tests/test_game_icons.py",
            "tests/test_game_text.py",
            "tests/test_resources.py",
            "tests/test_installations.py",
            "tests/test_steam_art.py",
            "tests/test_documents.py",
            "scripts/build.py",
            "scripts/catalog_fallback.py",
            "scripts/catalog_import.py",
            "assets/app.svg",
            "assets/app-small.svg",
            "assets/skyline.svg",
            "assets/names_ru.json",
            "docs/VALIDATION.md",
            "docs/OVERVIEW.md",
            "docs/RELEASE_GITHUB.md",
            "build.bat",
        ):
            assert z.read(name) == (build.ROOT / name).read_bytes()
        assert extras.isdisjoint(z.namelist())
    first = sums.read_bytes()
    assert first.decode("ascii").splitlines() == [
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(build.ROOT).as_posix()}"
        for path in (executable, project)
    ]
    os.utime(build.ROOT / "main.py", (1000000000, 1000000000))
    # A previous archive is not ours to delete. Only the new EXE is replaced.
    old = executable.parent / "previous.zip"
    old.write_bytes(b"keep")
    release_tree.write_bytes(executable.read_bytes())
    build.publish_local(release_tree)
    assert old.read_bytes() == b"keep"
    assert sums.read_bytes() == first


def test_exact_embedded_documents_and_catalog_data(release_tree):
    payload = build.executable_data()
    assert set(payload) == {
        "docs/OVERVIEW.md",
        "README_EN.md",
        "README_RU.md",
        "CHANGELOG.md",
        "NOTICES.md",
        "LICENSE",
        "licenses/sources.json",
        *(name for name in build.documents() if name.startswith("licenses/")),
        "assets/app.ico",
        "assets/skyline.svg",
        "assets/banners/fc.jpg",
        "assets/banners/fc-logo.png",
        "assets/banners/sc.jpg",
        "assets/banners/sc-logo.png",
        "assets/banners/3rd.jpg",
        "assets/banners/3rd-logo.png",
        "assets/concept.png",
        "assets/descriptions_ru.json",
        "assets/names_ru.json",
        "assets/hud_arrow_down.svg",
        "assets/hud_arrow_up.svg",
        "assets/hud_check.svg",
        "assets/catalog/fc.json",
        "assets/catalog/sc.json",
        "assets/catalog/3rd.json",
    }
    archive = Mock()
    files = {name.replace("/", "\\"): path.read_bytes() for name, path in payload.items()}
    archive.toc = {key: ("b",) for key in [*files, "base_library.zip", "PYZ.pyz", "PySide6/Qt6Core.dll"]}
    archive.extract.side_effect = files.__getitem__
    build.verify_payload(archive)
    for bad in (
        "README.md",
        "docs/RELEASE_GITHUB.md",
        "docs/screenshots/3rd-ru.png",
        "assets/catalog/fc.png",
        "assets/library_hero.jpg",
        "assets/logo.png",
        "copy/3rd.PNG",
        "game/ED6_DT22.dat",
        "ED6_DT00.dir",
        "H_ICON1._CH",
        "ed6_win_DX9.exe",
        "cache/fc.bin",
        "Steam_api.dll",
        ".work/profile.ini",
    ):
        archive.toc[bad] = ("b",)
        with pytest.raises(ValueError, match="Unexpected executable payload"):
            build.verify_payload(archive)
        del archive.toc[bad]
    files["README_RU.md"] = b"corrupted"
    with pytest.raises(ValueError, match="resource mismatch"):
        build.verify_payload(archive)
    del archive.toc["LICENSE"]
    with pytest.raises(ValueError, match="list mismatch"):
        build.verify_payload(archive)


@pytest.mark.parametrize("with_games", [False, True])
def test_each_self_test_has_isolated_profile_and_empty_library_first(tmp_path, monkeypatch, with_games):
    run = Mock()
    monkeypatch.setattr(build.subprocess, "run", run)
    common = tmp_path / "library"
    common.mkdir()
    env = {"SKY_STEAM_COMMON": str(common)} if with_games else {}
    for name, command in (("source", ("python", "main.py")), ("frozen", (build.EXE,))):
        run.reset_mock()
        build.run_self_tests(command, tmp_path / name, env)
        assert run.call_count == (2 if with_games else 1)
        profiles = set()
        for n, call in enumerate(run.call_args_list):
            assert call.args == ([*command, "--self-test"],)
            assert call.kwargs["check"]
            options = call.kwargs["env"]
            library = Path(options["SKY_STEAM_COMMON"])
            assert options["SKY_EXPECT_GAME_ICONS"] == str(n)
            if n:
                assert library == common
            else:
                assert library != common and library.is_dir() and not list(library.iterdir())
            for key in ("SKY_EDITOR_HOME", "APPDATA", "LOCALAPPDATA"):
                assert Path(options[key]).is_relative_to(call.kwargs["cwd"])
                assert Path(options[key]).is_relative_to(tmp_path / name)
            profiles.add(options["SKY_EDITOR_HOME"])
        assert len(profiles) == run.call_count
    assert env == ({"SKY_STEAM_COMMON": str(common)} if with_games else {})


def test_installed_self_test_rejects_an_empty_library(tmp_path):
    library = tmp_path / "empty"
    library.mkdir()
    env = dict(os.environ, SKY_STEAM_COMMON=str(library), SKY_EDITOR_HOME=str(tmp_path / "profile"))
    for expected, code in (("0", 0), ("1", 1)):
        result = subprocess.run(
            [sys.executable, build.ROOT / "main.py", "--self-test"],
            cwd=tmp_path,
            check=False,
            env={**env, "SKY_EXPECT_GAME_ICONS": expected},
            timeout=90,
        )
        assert result.returncode == code


@pytest.mark.parametrize(
    "missing",
    [
        "assets/names_ru.json",
        "assets/banners/fc.jpg",
        "assets/banners/sc-logo.png",
        "docs/screenshots/fc-en.png",
        "docs/OVERVIEW.md",
    ],
)
def test_missing_source_stops_packaging(release_tree, missing):
    (build.ROOT / missing).unlink()
    with pytest.raises(ValueError, match=Path(missing).name):
        build.package(release_tree)
    assert not (release_tree.parent / "SHA256SUMS.txt").exists()


def test_icon_selects_small_and_large_vectors_at_32px(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "ROOT", tmp_path)
    assets = tmp_path / "assets"
    assets.mkdir()
    for name, color in (("app.svg", "#ff0000"), ("app-small.svg", "#0000ff")):
        (assets / name).write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32">'
            f'<rect width="32" height="32" fill="{color}"/></svg>',
            encoding="ascii",
        )
    build.make_icon()
    data = (assets / "app.ico").read_bytes()
    assert struct.unpack_from("<HHH", data) == (0, 1, len(build.ICON_SIZES))
    for index, side in enumerate(build.ICON_SIZES):
        length, start = struct.unpack_from("<II", data, 6 + 16 * index + 8)
        image = QImage.fromData(data[start : start + length], "PNG")
        assert image.width() == image.height() == side
        assert image.pixelColor(side // 2, side // 2).name() == ("#0000ff" if side <= 32 else "#ff0000")
