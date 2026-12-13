"""Windows entry point for the inventory editor."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import QApplication, QMessageBox

from sky_editor import GAMES, TITLE, VERSION
from sky_editor.banner import skyline
from sky_editor.catalog import load_catalog
from sky_editor.descriptions import description
from sky_editor.documents import validate_documents
from sky_editor.game_icons import GameIcons
from sky_editor.hud import concept
from sky_editor.installations import installation_folders
from sky_editor.names import item_name
from sky_editor.steam_art import load_artwork
from sky_editor.storage import Preferences
from sky_editor.window import MainWindow


def self_test(app: QApplication):
    """Check resources, Qt, all three codecs and file transactions in isolation."""
    # A missing chapter image must fail the unattended check before the GUI
    # can open its interactive error dialog when switching games.
    try:
        for game in GAMES:
            load_artwork(game)
    except ValueError:
        return 1
    with tempfile.TemporaryDirectory(prefix="sky-check-") as directory:
        root = Path(directory)
        prefs = Preferences(root)
        prefs.autoload = False
        window = MainWindow(prefs, autoload=False)
        window.show()
        app.processEvents()
        if concept().isNull() or window.windowIcon().isNull() or not validate_documents():
            return 1
        if not skyline().isValid() or b"jpeg" not in QImageReader.supportedImageFormats():
            return 1
        for game in GAMES:
            window.switch_game(game)
            banner = window.banner
            if (
                banner.game != game
                or banner.hero.isNull()
                or banner.logo.isNull()
                or banner.grab().isNull()
            ):
                return 1
            core = window.core
            adapter = core.adapter
            images = window.game_icons
            if len(core.catalog) < 300 or images.game != game:
                return 1
            if bool(installation_folders(game)) != bool(images.folder):
                return 1
            expected = os.environ.get("SKY_EXPECT_GAME_ICONS")
            texts = window.resources.text
            if expected is not None:
                available = (bool(images.folder), texts is not None)
                if expected not in ("0", "1") or available != (expected == "1",) * 2:
                    return 1
            if texts is not None:
                for item_id, row in core.catalog.items():
                    if not row.installed or texts.rows[item_id] != (
                        row.installed.name,
                        row.installed.description,
                    ):
                        return 1
                    if texts.language == "en" and texts.rows[item_id] != (
                        item_name(row, "en"),
                        description(game, row, "en"),
                    ):
                        return 1
            if any(images.icon(row).isNull() for row in core.catalog.values()):
                return 1
            if images.folder:
                cached = GameIcons.load(game, root)
                if not cached.cached or cached.sheet != images.sheet:
                    return 1
            if any(item_name(row, "ru") == row.name for row in load_catalog(game).values()):
                return 1
            if set(window.catalog.rows.ids) != core.editable_ids:
                return 1
            buffer = bytearray(adapter.size)
            buffer[adapter.thumbnail : adapter.thumbnail + 38400] = b"\x00\xf0" * 19200
            if adapter.marker:
                pos, marker = adapter.marker
                buffer[pos : pos + len(marker)] = marker
            tmp = root / (game + ".sav")
            tmp.write_bytes(buffer)
            if not window.open_path(tmp):
                return 1
            window.search.setText("0501")
            window.quantity.setValue(20)
            window.apply_btn.click()
            app.processEvents()
            if core.items != {501: 20} or window.inventory.rows.ids != [501]:
                return 1
            backup = core.overwrite_with_backup()
            if (
                not backup
                or backup.read_bytes() != buffer
                or adapter.read(tmp.read_bytes()) != {501: 20}
            ):
                return 1
            for language in ("en", "ru"):
                window.set_language(language)
                row = core.item(501)
                if window.item_name.text() != item_name(row, language):
                    return 1
                if window.description.toPlainText() != description(game, row, language):
                    return 1
        window.close()
        app.processEvents()
    return 0


def main():
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--game", choices=GAMES)
    parser.add_argument("save", nargs="?", type=Path)
    args = parser.parse_args()
    if args.self_test:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = QApplication([sys.argv[0]])
    app.setApplicationName(TITLE)
    app.setApplicationVersion(VERSION)
    app.setStyle("Fusion")
    if args.self_test:
        return self_test(app)
    try:
        prefs = Preferences()
        if args.game:
            prefs.game = args.game
        window = MainWindow(prefs, autoload=not args.save)
    except (ValueError, KeyError, OSError) as exc:
        QMessageBox.critical(
            None, TITLE, f"Не удалось открыть ресурсы приложения. / Unable to load resources.\n{exc}"
        )
        return 1
    window.show()
    if sys.platform == "win32":
        try:
            import ctypes

            dark = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(int(window.winId())), 20, ctypes.byref(dark), ctypes.sizeof(dark)
            )
        except (OSError, AttributeError):
            pass
    if args.save:
        window.open_path(args.save)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
