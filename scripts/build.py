"""Build, validate and locally package the inventory editor for Windows x64."""

from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sky_editor import GAMES, TITLE, VERSION

ASSETS = (
    "app.ico",
    "skyline.svg",
    *(f"banners/{game}.jpg" for game in GAMES),
    *(f"banners/{game}-logo.png" for game in GAMES),
    "concept.png",
    "descriptions_ru.json",
    "names_ru.json",
    "hud_arrow_down.svg",
    "hud_arrow_up.svg",
    "hud_check.svg",
    *(f"catalog/{game}.json" for game in GAMES),
)
# The embedded overview uses local text only. The repository front page and
# its curated screenshots belong to the source distribution.
DOCS = ("docs/OVERVIEW.md", "CHANGELOG.md", "README_RU.md", "README_EN.md", "NOTICES.md", "LICENSE")
# A local workspace can also hold experimental scripts, saves and QA screenshots.
# Make inclusion a deliberate decision for each new source file.
SOURCE_FILES = (
    "README.md",
    "main.py",
    "sky_editor/__init__.py",
    "sky_editor/adapters.py",
    "sky_editor/backend.py",
    "sky_editor/banner.py",
    "sky_editor/catalog.py",
    "sky_editor/descriptions.py",
    "sky_editor/dialogs.py",
    "sky_editor/discovery.py",
    "sky_editor/documents.py",
    "sky_editor/game_archives.py",
    "sky_editor/game_icons.py",
    "sky_editor/game_text.py",
    "sky_editor/hud.py",
    "sky_editor/i18n.py",
    "sky_editor/installations.py",
    "sky_editor/layout.py",
    "sky_editor/names.py",
    "sky_editor/quantity.py",
    "sky_editor/resources.py",
    "sky_editor/steam_art.py",
    "sky_editor/storage.py",
    "sky_editor/tables.py",
    "sky_editor/theme.py",
    "sky_editor/update_feed.py",
    "sky_editor/update_install.py",
    "sky_editor/update_trust.py",
    "sky_editor/updates.py",
    "sky_editor/window.py",
    "scripts/build.py",
    "scripts/catalog_fallback.py",
    "scripts/catalog_import.py",
    "scripts/sign_release.ps1",
    "scripts/validate_saves.py",
    "tests/__init__.py",
    "tests/test_adapters.py",
    "tests/test_backend.py",
    "tests/test_build.py",
    "tests/test_catalog_import.py",
    "tests/test_descriptions.py",
    "tests/test_discovery.py",
    "tests/test_documents.py",
    "tests/test_game_icons.py",
    "tests/test_game_text.py",
    "tests/test_installations.py",
    "tests/test_layout_regressions.py",
    "tests/test_names.py",
    "tests/test_resources.py",
    "tests/test_steam_art.py",
    "tests/test_ui.py",
    "tests/test_update_feed.py",
    "tests/test_update_install.py",
    "tests/test_update_trust.py",
    "tests/test_updates.py",
    "requirements.txt",
    "requirements-dev.txt",
    "build.bat",
    "pyproject.toml",
    ".gitignore",
    ".gitattributes",
    "licenses/.gitattributes",
    "docs/FORMAT.md",
    "docs/CATALOG.md",
    "docs/RELEASE_GITHUB.md",
    "docs/VALIDATION.md",
    "docs/screenshots/fc-en.png",
    "docs/screenshots/sc-ru.png",
    "docs/screenshots/3rd-en.png",
    "docs/screenshots/3rd-ru.png",
    "docs/screenshots/orbment.png",
    "assets/app.svg",
    "assets/app-small.svg",
    *(f"assets/{name}" for name in ASSETS),
)
EXE = TITLE + ".exe"
SOURCE_ARCHIVE = f"{TITLE.replace(' ', '_')}_v{VERSION}_Source.zip"
ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def source(relative: str) -> Path:
    path = ROOT / relative
    if not path.is_file() or path.is_symlink() or path.resolve() != path or not path.stat().st_size:
        raise ValueError(f"Missing, empty or redirected source: {relative}")
    return path


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def documents() -> dict[str, Path]:
    docs = {name: source(name) for name in DOCS}
    manifest = "licenses/sources.json"
    docs[manifest] = source(manifest)
    entries = json.loads(docs[manifest].read_text(encoding="utf-8"))
    required = {
        "Python/LICENSE.txt",
        "PyInstaller/COPYING.txt",
        "Qt/LGPL-3.0-only.txt",
        "Qt/GPL-3.0-only.txt",
    }
    if not required.issubset(entries):
        raise ValueError("Missing runtime license")
    for name, metadata in entries.items():
        if not re.fullmatch(r"(?:Qt|Python|PyInstaller)/[\w.-]+\.txt", name):
            raise ValueError(f"Invalid license file: {name}")
        relative = f"licenses/{name}"
        path = source(relative)
        if checksum(path) != metadata["sha256"]:
            raise ValueError(f"License verification failed: {relative}")
        docs[relative] = path
    return docs


def executable_data() -> dict[str, Path]:
    """Keep resource paths identical in a source checkout and the one-file executable."""
    data = {f"assets/{name}": source(f"assets/{name}") for name in ASSETS}
    data.update(documents())
    return data


def make_icon() -> None:
    """Render the application's own vector icon to a multi-size ICO with PNG frames."""
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    large = QSvgRenderer(str(source("assets/app.svg")))
    small = QSvgRenderer(str(source("assets/app-small.svg")))
    if not large.isValid() or not small.isValid():
        raise ValueError("Invalid app.svg or app-small.svg")
    frames = bytearray()
    headers = bytearray(struct.pack("<HHH", 0, 1, len(ICON_SIZES)))
    start = len(headers) + len(ICON_SIZES) * 16
    for side in ICON_SIZES:
        image = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        with QPainter(image) as painter:
            (small if side <= 32 else large).render(painter)
        out = QBuffer()
        out.open(QIODevice.OpenModeFlag.WriteOnly)
        if not image.save(out, "PNG"):
            raise ValueError(f"Cannot encode icon at {side}px")
        data = bytes(out.data())
        headers.extend(
            struct.pack("<BBBBHHII", side % 256, side % 256, 0, 0, 1, 32, len(data), start + len(frames))
        )
        frames.extend(data)
    icon = ROOT / "assets/app.ico"
    if icon.is_symlink():
        raise ValueError("Unexpected app.ico link")
    if not icon.exists() or icon.read_bytes() != headers + frames:
        icon.write_bytes(headers + frames)


def version_resource(path: Path) -> None:
    if not re.fullmatch(r"\d+\.\d+\.\d+", VERSION):
        raise ValueError("Use a three-part release version")
    numbers = tuple(map(int, VERSION.split("."))) + (0,)
    strings = {
        "FileDescription": TITLE,
        "ProductName": TITLE,
        "FileVersion": VERSION,
        "ProductVersion": VERSION,
        "OriginalFilename": EXE,
    }
    strings_text = ",\n".join(f"StringStruct({key!r}, {value!r})" for key, value in strings.items())
    path.write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={numbers!r}, prodvers={numbers!r}, "
        "mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0,0)), "
        f"kids=[StringFileInfo([StringTable('040904B0', [{strings_text}])]), "
        "VarFileInfo([VarStruct('Translation', [1033,1200])])])\n",
        encoding="utf-8",
    )


def verify_exe(exe: Path) -> None:
    import pefile
    from PyInstaller.archive.readers import CArchiveReader

    with pefile.PE(str(exe)) as pe:
        if pe.FILE_HEADER.Machine != 0x8664 or pe.OPTIONAL_HEADER.Subsystem != 2:
            raise ValueError("Expected Windows x64 GUI executable")
        fields = {
            k: v
            for group in pe.FileInfo
            for entry in group
            for table in getattr(entry, "StringTable", [])
            for k, v in table.entries.items()
        }
        if (
            fields.get(b"FileVersion") != VERSION.encode()
            or fields.get(b"ProductName") != TITLE.encode()
        ):
            raise ValueError("Executable metadata mismatch")
        if not {3, 14}.issubset(entry.id for entry in pe.DIRECTORY_ENTRY_RESOURCE.entries):
            raise ValueError("Missing Windows icon")
    verify_payload(CArchiveReader(str(exe)))


def verify_payload(archive) -> None:
    """Accept only the listed editor data and the Python / Qt runtime."""
    expected = executable_data()
    files = {name.replace("\\", "/"): name for name in archive.toc}
    if len(files) != len(archive.toc) or not expected.keys() <= files.keys():
        raise ValueError("Executable resource list mismatch")
    for relative, stored in files.items():
        if relative in expected:
            if archive.extract(stored) != expected[relative].read_bytes():
                raise ValueError(f"Executable resource mismatch: {relative}")
            continue
        path = PurePosixPath(relative.lower())
        if path.is_absolute() or ":" in relative or ".." in path.parts:
            raise ValueError(f"Invalid executable path: {relative}")
        if relative in {"base_library.zip", "PYZ.pyz"}:
            continue
        if len(path.parts) == 1 and archive.toc[stored][-1] in {"m", "s"} and not path.suffix:
            continue
        if (
            path.parts
            and path.parts[0] in {"pyside6", "shiboken6"}
            and path.suffix in {".dll", ".pyd", ".qm"}
        ):
            continue
        if len(path.parts) == 1 and (
            path.suffix == ".pyd"
            or re.fullmatch(r"(?:python|vcruntime|msvcp|libcrypto|libssl|libffi)[\w.-]*\.dll", path.name)
        ):
            continue
        raise ValueError(f"Unexpected executable payload: {relative}")


def write_zip(target: Path, contents: dict[str, Path]) -> None:
    """Keep member order and metadata independent of local mtimes and permissions."""
    expected = sorted(contents)
    with ZipFile(target, "w") as archive:
        for name in expected:
            entry = ZipInfo(name)
            entry.compress_type = ZIP_DEFLATED
            archive.writestr(entry, contents[name].read_bytes())
    with ZipFile(target) as archive:
        if archive.namelist() != expected or archive.testzip() is not None:
            raise ValueError("Unexpected ZIP contents or CRC mismatch")
        for name, path in contents.items():
            if hashlib.sha256(archive.read(name)).hexdigest() != checksum(path):
                raise ValueError(f"Archive verification failed: {name}")


def package(exe: Path) -> tuple[Path, Path]:
    """Stage local developer artifacts separately from the standalone EXE."""
    docs = documents()
    sources = {name: source(name) for name in SOURCE_FILES}
    project = exe.parent / SOURCE_ARCHIVE
    write_zip(project, {**sources, **docs})
    sums = exe.parent / "SHA256SUMS.txt"
    sums.write_text(
        f"{checksum(exe)}  dist/{EXE}\n{checksum(project)}  artifacts/{SOURCE_ARCHIVE}\n",
        encoding="ascii",
        newline="\n",
    )
    return project, sums


def publish_local(exe: Path) -> None:
    project, sums = package(exe)
    output = ROOT / "dist"
    artifacts = ROOT / "artifacts"
    output.mkdir(exist_ok=True)
    artifacts.mkdir(exist_ok=True)
    exe.replace(output / EXE)
    project.replace(artifacts / project.name)
    sums.replace(artifacts / sums.name)
    print((artifacts / sums.name).read_text(encoding="ascii"))
    print("Verified local executable", output / EXE)


def run_self_tests(command: tuple, sandbox: Path, env: dict[str, str]) -> None:
    """Force an empty library first. A supplied real library gets a separate fresh profile."""
    empty = sandbox / "empty"
    empty.mkdir(parents=True)
    cases = {"fallback": empty}
    if installed := env.get("SKY_STEAM_COMMON"):
        cases["installed"] = Path(installed).expanduser().resolve(strict=True)
    for mode, library in cases.items():
        work = sandbox / mode
        work.mkdir()
        isolated = {
            **env,
            "APPDATA": str(work / "roaming"),
            "LOCALAPPDATA": str(work / "local"),
            "SKY_EDITOR_HOME": str(work / "profile"),
            "SKY_STEAM_COMMON": str(library),
            "SKY_EXPECT_GAME_ICONS": "1" if mode == "installed" else "0",
        }
        args = [*map(str, command), "--self-test"]
        print(f"Self-test ({mode})", subprocess.list2cmdline(args), flush=True)
        subprocess.run(args, cwd=work, env=isolated, check=True, timeout=180)


def build() -> None:
    if os.name != "nt" or sys.maxsize < 2**32 or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Run build.bat using 64-bit CPython 3.12 on Windows")
    make_icon()
    data = executable_data()
    for name in SOURCE_FILES:
        source(name)

    windows = Path(os.environ["SystemRoot"])
    system_path = os.pathsep.join(map(str, (windows / "System32", windows)))
    env = dict(os.environ)
    env.update(
        PYTHONHASHSEED="0",
        SOURCE_DATE_EPOCH="1797120000",
        PATH=str(Path(sys.executable).parent) + os.pathsep + system_path,
    )
    for key in (
        "PYTHONHOME",
        "PYTHONPATH",
        "QT_PLUGIN_PATH",
        "QT_QPA_PLATFORM_PLUGIN_PATH",
        "QML2_IMPORT_PATH",
    ):
        env.pop(key, None)

    def run(*cmd):
        args = list(map(str, cmd))
        print("Running", subprocess.list2cmdline(args), flush=True)
        subprocess.run(args, cwd=ROOT, env=env, check=True, timeout=1200)

    work = ROOT / ".work/packaging"
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work, prefix="stage-") as directory:
        stage = Path(directory)
        sandbox = stage / "isolated"
        sandbox.mkdir()
        env["SKY_EDITOR_HOME"] = str(sandbox / "profile")
        run(sys.executable, "-m", "pytest", "-q")
        run_self_tests((sys.executable, ROOT / "main.py"), sandbox / "source", env)
        version = stage / "version.txt"
        version_resource(version)
        options = [
            "--clean",
            "--noconfirm",
            "--windowed",
            "--onefile",
            "--noupx",
            "--name",
            TITLE,
            "--specpath",
            stage,
            "--workpath",
            stage / "build",
            "--distpath",
            stage,
            "--version-file",
            version,
            "--icon",
            ROOT / "assets/app.ico",
            "--exclude-module",
            "PIL",
            "--exclude-module",
            "pytest",
            "--exclude-module",
            "tkinter",
        ]
        for name, path in data.items():
            options += ["--add-data", f"{path};{PurePosixPath(name).parent}"]
        run(sys.executable, "-m", "PyInstaller", *options, ROOT / "main.py")
        exe = stage / EXE
        verify_exe(exe)
        run_self_tests((exe,), sandbox / "frozen", {**env, "PATH": system_path})
        publish_local(exe)


if __name__ == "__main__":
    build()
