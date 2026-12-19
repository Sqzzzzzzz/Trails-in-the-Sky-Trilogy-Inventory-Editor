"""Qt widget workflows using only synthetic slots and a temporary local profile."""

import sys
from collections import deque
from itertools import pairwise

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QFileDialog, QPushButton, QTableWidget

from sky_editor import discovery
from sky_editor.dialogs import Dialog
from sky_editor.storage import Preferences
from sky_editor.window import MainWindow
from tests.test_adapters import sample

CTRL = Qt.KeyboardModifier.ControlModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier


@pytest.fixture(scope="module")
def app():
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("QT_QPA_PLATFORM", "offscreen")
        instance = QApplication.instance() or QApplication(["sky-ui-tests"])
        assert instance.platformName() == "offscreen"
        instance.setStyle("Fusion")
        yield instance


@pytest.fixture
def answer(monkeypatch, app):
    """Run real modal dialogs with deterministic choices and no unattended prompts."""
    queue = deque()
    errors = []
    original_exec = Dialog.exec

    def run(dialog):
        def respond():
            try:
                assert queue, f"Unexpected dialog: {dialog.windowTitle()}"
                key, inspect = queue.popleft()
                if inspect:
                    inspect(dialog)
                action = dialog.findChild(QPushButton, key)
                assert action and action.isEnabled(), (key, dialog.windowTitle())
                action.click()
                assert not dialog.isVisible(), f"{key} did not dismiss the dialog"
            finally:
                # Ensure an assertion in the queued callback cannot stall the suite.
                if dialog.isVisible():
                    dialog.reject()

        QTimer.singleShot(0, respond)
        return original_exec(dialog)

    # Exceptions from Qt signal callbacks normally go to stderr, outside pytest.
    monkeypatch.setattr(sys, "excepthook", lambda kind, exc, tb: errors.append(exc))
    monkeypatch.setattr(Dialog, "exec", run)
    yield lambda key, inspect=None: queue.append((key, inspect))
    if errors:
        raise errors[0]
    assert not queue, "An expected dialog was not shown"


@pytest.fixture
def window(tmp_path, app, answer, monkeypatch):
    prefs = Preferences(tmp_path / "Profile")
    prefs.autoload = False
    # Exercise the portable interface even when no archives are installed.
    monkeypatch.setenv("SKY_STEAM_COMMON", str(tmp_path / "empty"))
    monkeypatch.setattr(discovery, "save_directories", lambda game, last=None: [tmp_path])
    monkeypatch.setattr(discovery, "free_slot", lambda game, last=None: tmp_path / "SVDAT002.SAV")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: ("", ""))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: ("", ""))
    widget = MainWindow(prefs, autoload=False)
    widget.resize(1400, 800)
    widget.show()
    app.processEvents()
    yield widget
    # Never dismiss unsaved changes implicitly via a user-facing confirmation.
    widget.hide()
    widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


@pytest.fixture
def loaded(window, tmp_path):
    path = tmp_path / "SVDAT001.SAV"
    path.write_bytes(sample(window.core.adapter))
    assert window.open_path(path)
    QApplication.processEvents()
    return window


def click_row(table, row, modifier=Qt.KeyboardModifier.NoModifier):
    index = table.rows.index(row, 0)
    table.scrollTo(index)
    point = table.visualRect(index).center()
    assert table.viewport().rect().contains(point)
    QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, modifier, point)


def test_self_test_accepts_fallback_for_broken_optional_archives(app, tmp_path, monkeypatch):
    from main import self_test
    from tests.test_installations import fixture_game

    fixture_game(tmp_path / "Trails in the Sky FC", "fc")
    monkeypatch.setenv("SKY_STEAM_COMMON", str(tmp_path))
    monkeypatch.delenv("SKY_EXPECT_GAME_ICONS", raising=False)
    assert self_test(app) == 0
    monkeypatch.setenv("SKY_EXPECT_GAME_ICONS", "1")
    assert self_test(app) == 1


@pytest.mark.parametrize("exit_mode", ["success", "documents", "dirty"])
def test_self_test_releases_its_window_on_every_exit(app, tmp_path, monkeypatch, exit_mode):
    import main
    from sky_editor.backend import EditorCore

    monkeypatch.setenv("SKY_STEAM_COMMON", str(tmp_path))
    monkeypatch.setenv("SKY_EXPECT_GAME_ICONS", "0")
    if exit_mode == "documents":
        monkeypatch.setattr(main, "validate_documents", lambda: False)
    if exit_mode == "dirty":
        monkeypatch.setattr(EditorCore, "overwrite_with_backup", lambda *_: None)
    monkeypatch.setattr(Dialog, "exec", lambda *_: pytest.fail("Interactive self-test dialog"))
    previous = {w for w in app.topLevelWidgets() if isinstance(w, MainWindow)}
    for _ in range(2):
        assert main.self_test(app) == (0 if exit_mode == "success" else 1)
        assert {w for w in app.topLevelWidgets() if isinstance(w, MainWindow)} == previous


@pytest.mark.parametrize("mode", ["complete_second", "split", "icons_only"])
def test_self_test_checks_only_the_selected_installation_cache(app, tmp_path, monkeypatch, mode):
    from main import self_test
    from sky_editor import game_icons, resources
    from sky_editor.game_text import GameText

    first, second = tmp_path / "first", tmp_path / "second"
    text_folder = {"complete_second": second, "split": first, "icons_only": None}[mode]
    monkeypatch.delenv("SKY_EXPECT_GAME_ICONS", raising=False)
    monkeypatch.setattr(resources, "candidate_folders", lambda game: [first, second])
    monkeypatch.setattr(game_icons, "installation_folders", lambda *args: [first, second])
    monkeypatch.setattr(
        game_icons, "has_game_files", lambda game, path: mode != "split" or path == second
    )
    monkeypatch.setattr(game_icons, "read_member", lambda folder, *_: folder.name.encode())
    monkeypatch.setattr(game_icons, "unpack", lambda buf: b"\x00\xff" * 512**2)

    def read_text(game, folder, **kwargs):
        if folder != text_folder:
            raise FileNotFoundError
        rows = {i: (r.name, r.description) for i, r in resources.load_catalog(game).items()}
        return GameText(rows, "en")

    monkeypatch.setattr(resources, "read_game_text", read_text)
    assert self_test(app) == 0


def test_banner_tracks_chapter_and_language_without_reloading_on_paint(window, monkeypatch):
    from sky_editor import hud

    calls = []
    colors = {"fc": "#0084ad", "sc": "#efab52", "3rd": "#af4f39"}

    def artwork(game):
        calls.append(game)
        hero = QImage(960, 310, QImage.Format.Format_RGB32)
        hero.fill(QColor(colors[game]))
        return hero, hero

    monkeypatch.setattr(hud, "load_artwork", artwork)
    banner = window.banner
    for game in ("sc", "3rd", "fc"):
        window.games[game].click()
        assert banner.game == window.core.game == game
        for language, title in (("en", "Inventory Editor"), ("ru", "Редактор инвентаря")):
            banner.buttons[language].click()
            pixmap = banner.grab()
            assert title in banner.accessibleName()
            assert pixmap.toImage().pixelColor(pixmap.rect().center()) == QColor(colors[game])
            key = banner.background.cacheKey()
            banner.grab()
            assert banner.background.cacheKey() == key
    assert calls == ["sc", "3rd", "fc"]


def test_missing_bundled_artwork_preserves_the_open_slot(loaded, monkeypatch, answer):
    def broken(game):
        raise ValueError("Invalid bundled image")

    monkeypatch.setattr("sky_editor.hud.load_artwork", broken)
    original = loaded.core
    before = loaded.banner.grab().toImage()
    answer("close")
    loaded.games["sc"].click()
    assert loaded.core is original and loaded.core.source
    assert loaded.prefs.game == loaded.banner.game == "fc"
    assert loaded.games["fc"].isChecked() and not loaded.games["sc"].isChecked()
    assert before == loaded.banner.grab().toImage()


@pytest.mark.parametrize("filename", ["fc.jpg", "sc-logo.png", "3rd.jpg"])
def test_missing_banner_fails_unattended_self_test_without_dialog(app, monkeypatch, filename):
    from main import self_test
    from sky_editor import steam_art

    read = steam_art.read_limited

    def missing(path, size):
        if path.name == filename:
            raise FileNotFoundError(filename)
        return read(path, size)

    monkeypatch.setattr(steam_art, "read_limited", missing)
    monkeypatch.setattr(Dialog, "exec", lambda *_: pytest.fail("Interactive self-test error"))
    assert self_test(app) == 1


@pytest.mark.parametrize("game", ["fc", "sc", "3rd"])
@pytest.mark.parametrize("missing", [False, True])
def test_unusable_catalog_fails_self_test_without_opening_a_dialog(
    app, tmp_path, monkeypatch, game, missing
):
    from pathlib import Path

    from main import self_test
    from sky_editor.catalog import ASSETS, load_catalog

    source = ASSETS / "catalog" / f"{game}.json"
    bad = tmp_path / source.name
    if not missing:
        bad.write_bytes(b"[{}]")
    read = Path.read_text
    monkeypatch.setenv("SKY_STEAM_COMMON", "")
    monkeypatch.setattr(
        Path, "read_text", lambda path, *a, **kw: read(bad if path == source else path, *a, **kw)
    )
    monkeypatch.setattr(Dialog, "exec", lambda *_: pytest.fail("Interactive self-test error"))
    load_catalog.cache_clear()
    try:
        assert self_test(app) == 1
    finally:
        load_catalog.cache_clear()


@pytest.mark.parametrize("size", [(900, 464), (1500, 856), (1920, 1080), (2560, 600)])
def test_embedded_banner_and_controls_without_steam_at_window_limits(window, size):
    from sky_editor.banner import skyline

    window.resize(*size)
    banner = window.banner
    assert skyline().isValid()
    artwork = []
    for game in ("fc", "sc", "3rd"):
        window.games[game].click()
        QApplication.processEvents()
        assert banner.game == game
        assert not banner.hero.isNull() and not banner.logo.isNull()
        frame = banner.grab().toImage()
        assert not frame.isNull()
        panorama = frame.copy(frame.width() * 2 // 5, 0, frame.width() // 5, frame.height())
        assert all(panorama != previous for previous in artwork)
        artwork.append(panorama)
    assert banner.background.size() == banner.size() * banner.devicePixelRatioF()
    assert banner.background.devicePixelRatio() == banner.devicePixelRatioF()
    controls = (banner.languages, banner.settings, banner.about)
    assert all(banner.rect().contains(widget.geometry()) for widget in controls)
    assert all(a.geometry().right() < b.x() for a, b in pairwise(controls))
    for code, widget in banner.buttons.items():
        assert banner.languages.rect().contains(widget.geometry())
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
        assert window.t.language == code and widget.isChecked()


@pytest.mark.parametrize("game", ["fc", "sc", "3rd"])
def test_open_add_by_id_type_and_remove(window, game, tmp_path, monkeypatch):
    w = window
    w.games[game].click()
    assert w.core.game == game and w.core.source is None
    assert not w.save.isEnabled() and not w.apply_btn.isEnabled() and not w.backup.isEnabled()
    source = tmp_path / "SVDAT007.SAV"
    initial = sample(w.core.adapter, {})
    source.write_bytes(initial)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(source), ""))
    w.navigation["open"].click()
    assert w.filename.text() == source.name and w.core.source == source
    assert w.inventory.rows.rowCount() == 0
    w.search.setText("0501")
    assert w.catalog.rows.ids == [501]
    assert w.item_name.text() == "Бальзам «Тиар»" and not w.portrait.pixmap().isNull()
    w.banner.buttons["en"].click()
    assert w.item_name.text() == "Tear Balm"
    w.add.click()
    QTest.keyClicks(w.quantity, "17")
    assert w.pending and not w.core.dirty
    QTest.keyClick(w.quantity, Qt.Key.Key_Return)
    assert w.core.items == {501: 17} and w.inventory.rows.ids == [501]
    assert w.save.isEnabled() and not w.pending
    w.delete_btn.click()
    assert not w.core.items and not w.save.isEnabled()
    assert source.read_bytes() == initial


def test_search_categories_sort_and_favorites(loaded):
    w = loaded
    w.categories["weapon"].click()
    assert set(w.catalog.rows.ids) == {
        i for i, row in w.core.catalog.items() if row.category == "weapon"
    }
    w.search.setText("Tear Balm")
    assert not w.catalog.rows.ids and not w.apply_btn.isEnabled()
    w.categories["all"].click()
    w.search.setText("tEaR bAlM")
    assert w.catalog.selected_ids() == [501] == w.inventory.selected_ids()
    w.star.click()
    assert Preferences(w.prefs.root).favorites["fc"] == {501}
    w.search.clear()
    w.favorites.click()
    assert w.catalog.rows.ids == [501]
    w.star.click()
    assert not w.stars and not w.catalog.rows.ids and not w.star.isEnabled()
    w.favorites.click()
    w.inv_lens.click()
    w.inv_search.setText("0502")
    assert w.inventory.rows.ids == [502] == w.catalog.selected_ids()
    w.inv_lens.click()
    w.inventory.horizontalHeader().setSortIndicator(1, Qt.SortOrder.AscendingOrder)
    assert w.inventory.rows.ids == [502, 501]
    w.catalog.horizontalHeader().setSortIndicator(0, Qt.SortOrder.DescendingOrder)
    assert w.catalog.rows.ids == sorted(w.core.catalog, reverse=True)


def test_pending_quantity_stays_with_same_item_when_starring(loaded):
    w = loaded
    w.quantity.setValue(8)
    w.star.click()
    assert w.pending and w.quantity.value() == 8
    w.apply_btn.click()
    assert w.core.items == {501: 8, 502: 2}


def test_localized_category_search_does_not_redirect_pending_edit(loaded):
    w = loaded
    w.search.setText(w.t("consumable"))
    click_row(w.catalog, 1)
    assert w.catalog.selected_ids() == [502]
    w.quantity.setValue(8)
    w.banner.buttons["en"].click()
    assert w.t.language == "en" and w.save.text().strip() == "Save"
    assert w.catalog.selected_ids() == [502] and w.quantity.value() == 8
    assert w.pending and w.apply_btn.isEnabled()
    w.banner.buttons["ru"].click()
    w.apply_btn.click()
    assert w.core.items == {501: 3, 502: 8}


def test_ctrl_shift_batch_add_modify_remove_history(loaded):
    w = loaded
    w.categories["consumable"].click()
    click_row(w.catalog, 0)
    click_row(w.catalog, 2, SHIFT)
    assert w.catalog.selected_ids() == [501, 502, 503]
    click_row(w.catalog, 1, CTRL)
    assert w.catalog.selected_ids() == [501, 503]
    w.quantity.setValue(5)
    w.apply_btn.click()
    assert w.core.items == {501: 5, 502: 2, 503: 5}
    assert len(w.core.undo_stack) == 1
    click_row(w.inventory, 0)
    click_row(w.inventory, 1, CTRL)
    w.edit.click()
    w.quantity.setValue(11)
    w.apply_btn.click()
    assert w.core.items == {501: 11, 502: 11, 503: 5}
    w.remove.click()
    assert w.core.items == {503: 5}
    w.undo.click()
    assert w.core.items == {501: 11, 502: 11, 503: 5}
    w.redo.click()
    assert w.core.items == {503: 5}
    w.reset.click()
    assert w.core.items == {501: 3, 502: 2} and not w.core.dirty
    QTest.keyClick(w.inventory, Qt.Key.Key_A, CTRL)
    assert w.inventory.selected_ids() == [501, 502]
    QTest.keyClick(w.inventory, Qt.Key.Key_Delete)
    assert not w.core.items
    assert w.core.source.read_bytes() == sample(w.core.adapter)


def test_read_only_entries_are_excluded_from_batch(window, tmp_path):
    w = window
    w.games["3rd"].click()
    path = tmp_path / "Auto1.sav"
    path.write_bytes(sample(w.core.adapter, {680: 1, 501: 4, 525: 1}))
    assert w.open_path(path)
    click_row(w.inventory, 0)
    assert not w.quantity.isEnabled() and not w.delete_btn.isEnabled()
    click_row(w.inventory, 2, SHIFT)
    assert w.quantity.maximum() == 1 and w.quantity.isEnabled()
    w.apply_btn.click()
    assert w.core.items == {680: 1, 501: 1, 525: 1}
    w.delete_btn.click()
    assert w.core.items == {680: 1}


def test_switch_game_or_close_requires_discard(loaded, answer):
    w = loaded
    original = w.core.source
    w.star.click()
    w.quantity.setValue(6)
    answer("cancel")
    w.games["sc"].click()
    assert w.core.game == "fc" and w.games["fc"].isChecked() and not w.games["sc"].isChecked()
    assert w.banner.game == "fc"
    assert w.quantity.value() == 6 and w.pending
    w.apply_btn.click()
    answer("cancel")
    assert not w.close()
    assert w.isVisible() and w.core.items[501] == 6
    answer("discard")
    w.games["sc"].click()
    assert w.core.game == "sc" and w.core.source is None and not w.stars
    assert w.banner.game == "sc"
    assert Preferences(w.prefs.root).game == "sc"
    w.games["fc"].click()
    assert w.stars == {501} and original.read_bytes() == sample(w.core.adapter)


def test_settings_and_slot_picker(window, tmp_path, answer):
    w = window

    def enable_autoload(dlg):
        toggle = dlg.findChild(QCheckBox)
        assert not toggle.isChecked() and not dlg.findChild(QPushButton, "export").isEnabled()
        toggle.click()

    answer("close", enable_autoload)
    w.banner.settings.click()
    assert Preferences(w.prefs.root).autoload
    valid = tmp_path / "SVDAT001.SAV"
    broken = tmp_path / "SVDAT002.SAV"
    valid.write_bytes(sample(w.core.adapter))
    broken.write_bytes(bytes(w.core.adapter.size))

    def select_slot(dlg):
        slots = dlg.findChild(QTableWidget, "slots")
        assert slots.rowCount() == 2
        indices = {slots.item(row, 0).text(): row for row in range(slots.rowCount())}
        slots.selectRow(indices[broken.name])
        assert not dlg.findChild(QPushButton, "choose").isEnabled()
        slots.selectRow(indices[valid.name])
        assert dlg.findChild(QPushButton, "choose").isEnabled()

    answer("choose", select_slot)
    w.navigation["find"].click()
    assert w.core.source == valid and w.core.items == {501: 3, 502: 2}


def test_save_review_cancel_copy_overwrite_and_reopen_backup(loaded, answer, tmp_path, monkeypatch):
    w = loaded
    slot = w.core.source
    original = slot.read_bytes()
    copy = tmp_path / "Copy.SAV"
    modified = sample(w.core.adapter, {501: 10, 502: 2})
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(copy), ""))

    def inspect_changes(dialog):
        table = dialog.findChild(QTableWidget)
        assert table.rowCount() == 1
        assert [table.item(0, i).text() for i in range(4)] == ["0501", "Бальзам «Тиар»", "3", "10"]
        assert "Tear Balm" in table.item(0, 1).toolTip()

    w.quantity.setValue(10)
    answer("cancel")
    w.save.click()
    assert w.pending and not w.core.dirty
    answer("apply")
    answer("cancel", inspect_changes)
    w.save.click()
    assert not w.pending and w.core.dirty and slot.read_bytes() == original
    answer("save_as", inspect_changes)
    w.save.click()
    assert copy.read_bytes() == modified and slot.read_bytes() == original and w.core.dirty
    answer("overwrite", inspect_changes)
    w.save.click()
    assert slot.read_bytes() == modified and not w.core.dirty and not w.save.isEnabled()
    (backup,) = w.core.backup_dir.glob("*.bak")
    assert backup.read_bytes() == original
    assert w.open_path(backup)
    w.quantity.setValue(10)
    w.apply_btn.click()

    def check_copy_only(dialog):
        assert dialog.findChild(QPushButton, "overwrite") is None
        assert dialog.findChild(QPushButton, "save_as").isEnabled()

    answer("cancel", check_copy_only)
    w.save.click()
    assert backup.read_bytes() == original


def test_external_change_blocks_overwrite_and_keeps_staged_edits(loaded, answer):
    w = loaded
    w.quantity.setValue(6)
    w.apply_btn.click()
    external = sample(w.core.adapter, {502: 1})
    w.core.source.write_bytes(external)
    answer("overwrite")
    answer("close")
    w.save.click()
    assert w.status_text.text() == w.t("changed_file")
    assert w.core.source.read_bytes() == external and w.core.dirty and w.core.items[501] == 6
    assert not w.core.backup_dir.exists()


def test_save_copy_reserves_missing_source_number(loaded, monkeypatch):
    w = loaded
    expected = w.core.source
    expected.unlink()
    seen = []

    def suggest(game, last):
        seen.append((game, last))
        return expected.with_name("SVDAT002.SAV")

    monkeypatch.setattr(discovery, "free_slot", suggest)
    w.save_copy()
    assert seen == [("fc", expected)]
    assert not expected.exists()


@pytest.mark.parametrize(
    "failure", ["locked", "{", "[]", '{"autoload":0}', '{"autoload":"false"}', '{"autoload":null}']
)
def test_unreadable_preferences_never_enable_autoload(window, monkeypatch, app, failure):
    from sky_editor import storage

    root = window.prefs.root
    window.prefs.save()
    path = window.prefs.path
    if failure == "locked":

        def deny(*args):
            raise PermissionError("locked")

        monkeypatch.setattr(storage, "read_limited", deny)
    else:
        path.write_text(failure, encoding="utf-8")
    original = path.read_bytes()
    calls = []
    monkeypatch.setattr(discovery, "discover", lambda *args: calls.append(args) or [])
    other = MainWindow(Preferences(root))
    try:
        other.show()
        app.processEvents()
        assert not calls and not other.prefs.autoload and other.core.source is None
        assert other.t("prefs_unreadable") in other.status_text.text()
        assert path.read_bytes() == original
    finally:
        other.close()
        other.deleteLater()


def test_keyboard_on_startup_targets_the_item_card(loaded, app):
    w = loaded
    assert app.focusWidget() is w.active
    QTest.keyClick(app.focusWidget(), Qt.Key.Key_Return)
    assert w.quantity.hasFocus() and w.card_ids == {501}


def test_shortcuts_and_resize_keep_the_selected_item(loaded, app):
    w = loaded
    QTest.keyClick(w.inventory, Qt.Key.Key_F, CTRL)
    assert w.search.hasFocus()
    QTest.keyClicks(w.search, "0502")
    w.quantity.setValue(8)
    for language in ("en", "ru"):
        w.banner.buttons[language].click()
        for width, height in ((980, 570), (1280, 720), (1672, 909)):
            w.resize(width, height)
            app.processEvents()
            for control in (
                w.save,
                w.apply_btn,
                w.delete_btn,
                w.quantity,
                w.catalog,
                w.inventory,
                w.backup,
            ):
                assert control.isVisible() and not control.geometry().isEmpty()
                assert control.parentWidget().rect().contains(control.geometry())
            assert w.active.selected_ids() == [502]
            assert w.pending and w.quantity.value() == 8
    w.apply_btn.click()
    assert w.core.items[502] == 8
    QTest.keyClick(w.inventory, Qt.Key.Key_Z, CTRL)
    assert w.core.items[502] == 2
    QTest.keyClick(w.inventory, Qt.Key.Key_Y, CTRL)
    assert w.core.items[502] == 8
    QTest.keyClick(w.inventory, Qt.Key.Key_B, CTRL)
    (backup,) = w.core.backup_dir.glob("*.bak")
    assert backup.read_bytes() == w.core.source.read_bytes() == w.core.original


def test_settings_compare_and_export_use_staged_inventory(loaded, answer, tmp_path, monkeypatch):
    w = loaded
    w.quantity.setValue(12)
    w.apply_btn.click()
    source = w.core.source
    output = tmp_path / "items.csv"
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(source), ""))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(output), ""))

    def inspect_comparison(dlg):
        table = dlg.findChild(QTableWidget)
        assert table.rowCount() == 1
        assert table.item(0, 1).text() == "Бальзам «Тиар»"
        assert [table.item(0, i).text() for i in (0, 2, 3)] == ["0501", "12", "3"]

    answer("compare")
    answer("close", inspect_comparison)
    w.banner.settings.click()
    answer("export")
    w.banner.settings.click()
    assert "501,Бальзам «Тиар»,12" in output.read_text(encoding="utf-8-sig")
    assert w.core.dirty and w.core.source.read_bytes() == w.core.original


@pytest.mark.parametrize("query,language", [("we", "en"), ("qu", "en"), ("еда", "ru")])
def test_language_does_not_redirect_draft_by_category(loaded, query, language):
    w = loaded
    w.set_language(language)
    w.search.setText(query)
    before = w.active.selected_ids()
    assert len(before) == 1
    w.quantity.setValue(20)
    old = w.quantity.value()
    w.set_language("ru" if language == "en" else "en")
    assert w.active.selected_ids() == before and w.quantity.value() == old
    w.apply_btn.click()
    assert w.core.items[before[0]] == old
    assert {c.item_id for c in w.core.changes} <= set(before)


def test_delete_and_readd_stays_on_same_item(loaded):
    w = loaded
    click_row(w.inventory, 1)
    w.remove.click()
    assert w.inventory.selected_ids() == []
    assert w.catalog.selected_ids() == [502] and w.item_name.text() == "Бальзам «Тиара»"
    w.quantity.setValue(5)
    w.add.click()
    assert w.inventory.selected_ids() == [502] and w.core.items[502] == 5


@pytest.mark.parametrize("batch", [False, True])
@pytest.mark.parametrize("control", ["remove", "delete_btn"])
def test_second_remove_cannot_delete_an_unselected_stack(loaded, batch, control):
    w = loaded
    w.core.change({503: 5, 504: 9})
    w.reload_tables()
    if not batch:
        w.search.setText("0501")  # The deleted row cannot stay selected in this catalog.
    w.inventory.select_ids([501, 502] if batch else [502])
    initial = w.core.items.copy()
    expected = {i: q for i, q in initial.items() if i not in w.card_ids}
    action = getattr(w, control)
    assert action.isEnabled()
    action.click()
    assert not action.isEnabled() and not w.inventory.selected_ids()
    action.click()
    assert w.core.items == expected
    w.undo.click()
    assert w.core.items == initial


def test_over_limit_input_requires_a_deliberate_edit(window, tmp_path):
    w = window
    w.switch_game("sc")
    path = tmp_path / "SVDAT035.SAV"
    path.write_bytes(sample(w.core.adapter, {982: 999}))
    w.open_path(path)
    assert w.quantity.value() == 999
    w.apply_btn.click()
    w.quantity.setFocus()
    QTest.keyClick(w.quantity, Qt.Key.Key_Return)
    assert not w.pending and not w.core.dirty and w.core.items == {982: 999}
    w.quantity.setValue(99)
    w.apply_btn.click()
    assert w.core.items == {982: 99}
    w.undo.click()
    assert w.core.payload() == path.read_bytes()


def test_keyboard_undo_right_after_apply(loaded, app):
    w = loaded
    w.focus_quantity()
    QTest.keyClicks(w.quantity, "19")
    QTest.keyClick(w.quantity, Qt.Key.Key_Return)
    app.processEvents()
    assert w.core.items[501] == 19
    assert app.focusWidget() is w.active
    QTest.keyClick(app.focusWidget(), Qt.Key.Key_Z, CTRL)
    assert w.core.items[501] == 3


@pytest.mark.parametrize("text", ["", "0", "100", "1234", "-5"])
def test_invalid_batch_input_is_never_applied_or_truncated(loaded, text):
    w = loaded
    w.categories["consumable"].click()
    click_row(w.catalog, 0)
    click_row(w.catalog, 2, SHIFT)
    w.focus_quantity()
    if text:
        QTest.keyClicks(w.quantity, text)
    else:
        QTest.keyClick(w.quantity, Qt.Key.Key_Backspace)
    QTest.keyClick(w.quantity, Qt.Key.Key_Return)
    assert w.core.items == {501: 3, 502: 2} and not w.core.undo_stack
    assert w.pending and not w.quantity.hasAcceptableInput()
    assert w.quantity.text() == text and not w.apply_btn.isEnabled()
    w.search.setFocus()
    assert w.quantity.text() == text
    w.apply_btn.click()
    assert not w.confirm_quantity()
    assert not w.core.dirty and w.core.payload() == w.core.source.read_bytes()
    w.focus_quantity()
    QTest.keyClicks(w.quantity, "40")
    QTest.keyClick(w.quantity, Qt.Key.Key_Enter)
    assert w.core.items == {501: 40, 502: 40, 503: 40}
    assert not w.pending and len(w.core.undo_stack) == 1


def test_invalid_quantity_on_focus_loss_does_not_add_or_redirect(loaded, answer, app):
    w = loaded
    w.search.setText("0503")
    w.focus_quantity()
    QTest.keyClicks(w.quantity, "0")
    QTest.mouseClick(w.apply_btn, Qt.MouseButton.LeftButton)
    assert 503 not in w.core.items and w.pending
    w.banner.buttons["en"].click()
    w.resize(980, 570)
    app.processEvents()
    assert w.quantity.text() == "0" and not w.save.isEnabled()
    answer("cancel", assert_no_apply)
    w.search.setText("0501")
    assert w.card_ids == {503} and w.quantity.text() == "0"
    answer("discard")
    w.search.setText("0502")
    assert w.card_ids == {502} and w.quantity.value() == 2
    assert not w.pending and not w.core.dirty


def assert_no_apply(dialog):
    assert dialog.findChild(QPushButton, "apply") is None


@pytest.mark.parametrize("batch", [False, True])
def test_explicit_one_is_a_real_change_when_saving_a_copy(loaded, batch, tmp_path, answer, monkeypatch):
    w = loaded
    expected = {501: 3, 502: 2, 503: 1}
    if batch:
        w.categories["consumable"].click()
        click_row(w.catalog, 0)
        click_row(w.catalog, 2, SHIFT)
        expected.update({501: 1, 502: 1})
    else:
        w.search.setText("0503")
    assert w.quantity.value() == 1 and not w.pending
    w.focus_quantity()
    QTest.keyClicks(w.quantity, "1")
    assert w.pending and w.save.isEnabled()
    destination = tmp_path / "SVDAT006.SAV"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **kw: (str(destination), ""))
    answer("apply")
    QTest.keyClick(w.quantity, Qt.Key.Key_S, CTRL | SHIFT)
    assert w.core.adapter.read(destination.read_bytes()) == expected
    assert w.core.items == expected and not w.pending
    assert w.core.source.read_bytes() == sample(w.core.adapter)


def test_quantity_arrows_use_visible_typed_value(loaded):
    w = loaded
    w.search.setText("0503")
    w.focus_quantity()
    QTest.keyClicks(w.quantity, "15")
    QTest.keyClick(w.quantity, Qt.Key.Key_Down)
    assert w.quantity.value() == 14
    assert w.pending and not w.core.dirty


@pytest.mark.parametrize("event", ["minimize", "locale"])
@pytest.mark.parametrize("draft", ["100", "17"])
def test_window_events_do_not_substitute_the_default_batch_value(loaded, app, event, draft):
    from PySide6.QtCore import QLocale

    w = loaded
    w.categories["consumable"].click()
    click_row(w.catalog, 0)
    click_row(w.catalog, 2, SHIFT)
    w.focus_quantity()
    QTest.keyClicks(w.quantity, draft)
    if event == "minimize":
        w.showMinimized()
        app.processEvents()
        w.showNormal()
    else:
        w.quantity.setLocale(
            QLocale("de_DE") if w.quantity.locale().name() != "de_DE" else QLocale("en_US")
        )
    app.processEvents()
    w.set_language("en")
    w.resize(900, 600)
    app.processEvents()
    assert w.quantity.text() == draft and w.pending
    QTest.keyClick(w.quantity, Qt.Key.Key_Return)
    if draft == "100":
        assert not w.apply_btn.isEnabled() and not w.core.dirty
    else:
        assert w.core.items == {501: 17, 502: 17, 503: 17}


def test_old_sc_stack_steps_to_limit_and_rejects_intermediate_values(window, tmp_path):
    w = window
    w.switch_game("sc")
    path = tmp_path / "Auto0.sav"
    path.write_bytes(sample(w.core.adapter, {982: 999}))
    assert w.open_path(path)
    w.quantity.stepDown()
    assert w.quantity.value() == 99 and w.quantity.hasAcceptableInput()
    w.quantity.stepUp()
    assert w.quantity.value() == 99
    w.focus_quantity()
    QTest.keyClicks(w.quantity, "998")
    assert not w.quantity.hasAcceptableInput() and not w.apply_btn.isEnabled()
    QTest.keyClick(w.quantity, Qt.Key.Key_Return)
    assert w.core.items == {982: 999} and not w.core.dirty
    w.undo.click()
    assert w.quantity.value() == 999 and not w.pending and w.quantity.hasAcceptableInput()


@pytest.mark.parametrize("ext", [".SAV", ".bak"])
def test_dragged_file_never_requests_a_move(window, tmp_path, ext):
    from PySide6.QtCore import QMimeData, QPointF, QUrl
    from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent

    w = window
    slot = tmp_path / ("slot" + ext)
    slot.write_bytes(sample(w.core.adapter))
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(slot))])
    actions = Qt.DropAction.CopyAction | Qt.DropAction.MoveAction
    for event_type, handler in (
        (QDragEnterEvent, w.dragEnterEvent),
        (QDragMoveEvent, w.dragMoveEvent),
        (QDropEvent, w.dropEvent),
    ):
        event = event_type(QPointF(1, 1), actions, mime, Qt.MouseButton.LeftButton, SHIFT)
        assert event.proposedAction() == Qt.DropAction.MoveAction
        handler(event)
        assert event.isAccepted() and event.dropAction() == Qt.DropAction.CopyAction
    assert w.core.source == slot and w.core.original == slot.read_bytes()


@pytest.mark.parametrize("name, action", [("slot.sav", "MoveAction"), ("slot.txt", "CopyAction")])
def test_unacceptable_drop_cannot_change_active_file(loaded, tmp_path, name, action):
    from PySide6.QtCore import QMimeData, QPointF, QUrl
    from PySide6.QtGui import QDropEvent

    original = loaded.core.source
    slot = tmp_path / name
    slot.write_bytes(sample(loaded.core.adapter))
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(slot))])
    event = QDropEvent(QPointF(1, 1), Qt.DropAction[action], mime, Qt.MouseButton.LeftButton, SHIFT)
    loaded.dropEvent(event)
    assert not event.isAccepted() and loaded.core.source == original


def test_pending_on_filter_change(loaded, answer):
    w = loaded
    w.quantity.setValue(7)
    answer("cancel")
    w.search.setText("0502")
    assert w.pending and w.catalog.selected_ids() == [501] and w.quantity.value() == 7
    answer("apply")
    w.search.setText("0502")
    assert w.catalog.selected_ids() == [502] and w.quantity.value() == 2
    assert w.core.items == {501: 7, 502: 2}
    w.quantity.setValue(8)
    answer("discard")
    w.search.setText("0501")
    assert w.catalog.selected_ids() == [501] and w.core.items == {501: 7, 502: 2}
    assert not w.pending and w.quantity.value() == 7


def test_completed_dialogs_are_released(loaded, app, answer):
    w = loaded
    w.quantity.setValue(13)
    w.apply_btn.click()
    for _ in range(10):
        answer("close")
        w.show_changes()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    assert not w.findChildren(Dialog)
    assert not w.findChildren(QTableWidget)


def test_stylesheet_has_no_unresolved_parameters():
    from sky_editor.theme import stylesheet

    for scale in (0.84, 0.92, 1.0):
        assert "@" not in stylesheet(scale).replace(str(discovery.Path.home()).replace("\\", "/"), "")


def test_scale_change_keeps_selection_in_view(loaded, app):
    w = loaded
    for width, height in [(1672, 909), (1330, 694), (1000, 605)]:
        w.resize(width, height)
        app.processEvents()
        for table in (w.inventory, w.catalog):
            assert table.viewport().rect().intersects(table.visualRect(table.currentIndex()))


def test_delete_on_unselected_inventory_keeps_catalog_draft(loaded):
    w = loaded
    w.search.setText("0503")
    w.quantity.setValue(15)
    assert w.pending and not w.inventory.selected_ids()
    w.inventory.setFocus()
    QTest.keyClick(w.inventory, Qt.Key.Key_Delete)
    w.apply_btn.click()
    assert w.core.items == {501: 3, 502: 2, 503: 15}


def test_autoload_positions_first_item_and_preserves_input_file(window, tmp_path, app):
    source = tmp_path / "SVDAT003.SAV"
    original = sample(
        window.core.adapter, {**{i: 1 for i in range(1, 21)}, 501: 7, **{i: 1 for i in range(600, 640)}}
    )
    source.write_bytes(original)
    prefs = Preferences(tmp_path / "startup")
    w = MainWindow(prefs)
    w.show()
    app.processEvents()
    assert w.core.source == source
    for table in (w.inventory, w.catalog):
        assert table.selected_ids() == [501]
        assert table.visualRect(table.currentIndex()).top() == 0
    assert w.close()
    w.deleteLater()
    assert source.read_bytes() == original


def test_out_of_range_file_timestamp_keeps_slot_selectable(window, tmp_path, answer, monkeypatch):
    file = tmp_path / "SVDAT001.SAV"
    file.write_bytes(sample(window.core.adapter))
    monkeypatch.setattr(discovery, "discover", lambda *_: [discovery.Candidate(file, float("inf"))])

    def check_time(dlg):
        table = dlg.findChild(QTableWidget, "slots")
        assert table.item(0, 1).text() == "—"
        assert dlg.findChild(QPushButton, "choose").isEnabled()

    answer("choose", check_time)
    window.find_saves()
    assert window.core.source == file


@pytest.mark.parametrize("game", ["fc", "sc", "3rd"])
def test_sorted_selection_ranges_and_whole_catalog(window, tmp_path, game):
    w = window
    w.switch_game(game)
    slot = tmp_path / "SVDAT014.SAV"
    slot.write_bytes(sample(w.core.adapter, {}))
    w.open_path(slot)
    table = w.catalog
    rows = table.rows.ids
    wanted = rows[:3] + [rows[8]] + rows[-2:]
    table.select_ids(wanted)
    assert table.selected_ids() == wanted
    assert len(table.selectionModel().selection()) == 3
    table.horizontalHeader().setSortIndicator(0, Qt.SortOrder.DescendingOrder)
    assert table.selected_ids() == wanted[::-1]
    table.selectAll()
    w.apply_btn.click()
    assert w.core.items == {i: 1 for i in rows if w.core.limits[i]}
    assert table.selected_ids() == rows[::-1]
    assert len(table.selectionModel().selection()) == 1
    w.undo.click()
    assert not w.core.items and table.selected_ids() == rows[::-1]
    w.redo.click()
    assert w.core.adapter.read(w.core.payload()) == w.core.items


@pytest.mark.parametrize("language", ["en", "ru"])
def test_name_switch_changes_visible_labels_not_query_or_draft(loaded, language):
    w = loaded
    w.set_language(language)
    w.search.setText("бальзам тиар")
    assert w.catalog.rows.ids == [501, 502, 503]
    assert w.catalog.selected_ids() == [501]
    w.star.click()
    w.quantity.setValue(9)
    for code, text in (("ru", "Бальзам «Тиар»"), ("en", "Tear Balm"), ("ru", "Бальзам «Тиар»")):
        w.banner.buttons[code].click()
        assert w.item_name.text() == text
        assert "Tear Balm" in w.item_name.toolTip()
        for table, col in ((w.inventory, 0), (w.catalog, 1)):
            assert table.selected_ids() == [501]
            index = table.rows.index(table.rows.ids.index(501), col)
            assert index.data() == "★ " + text
            assert "Tear Balm" in index.data(Qt.ItemDataRole.ToolTipRole)
        assert w.search.text() == "бальзам тиар" and w.pending and w.quantity.value() == 9
    w.apply_btn.click()
    w.inv_lens.click()
    for query, matches in (("БАЛЬЗАМ «ТИАР»", [501, 502]), ("tear balm", [501])):
        w.inv_search.setText(query)
        assert w.inventory.rows.ids == matches
    assert w.core.items == {501: 9, 502: 2}
    assert w.core.source.read_bytes() == w.core.original


def test_localized_natural_sort_preserves_selection(loaded):
    from sky_editor.names import item_name, sort_key

    w = loaded
    w.catalog.horizontalHeader().setSortIndicator(1, Qt.SortOrder.AscendingOrder)
    w.quantity.setValue(5)
    for lang in ("en", "ru"):
        w.set_language(lang)
        assert w.catalog.selected_ids() == [501]
        keys = [sort_key(item_name(w.core.item(i), lang)) for i in w.catalog.rows.ids]
        assert keys == sorted(keys)
        assert w.quantity.value() == 5 and w.pending
    w.apply_btn.click()
    assert w.core.items == {501: 5, 502: 2}


def toggle_readonly(w, answer):
    def toggle(dlg):
        control = dlg.findChild(QCheckBox, "showReadonly")
        assert control.isChecked() == w.prefs.show_readonly
        assert control.text() == w.t("show_readonly")
        control.click()

    answer("close", toggle)
    w.banner.settings.click()


def test_readonly_preference_defaults_to_hidden_and_persists(window, answer):
    w = window
    assert len(w.catalog.rows.ids) == 366
    w.games["sc"].click()
    assert len(w.catalog.rows.ids) == 661
    w.games["3rd"].click()
    locked = set(w.core.catalog) - w.core.editable_ids
    assert len(locked) == 34 and {990, 997, 1003, 1054} <= locked
    assert set(w.catalog.rows.ids) == w.core.editable_ids and "(668)" in w.cat_title.text()
    assert "34" in w.cat_title.toolTip()
    w.search.setText("non_item")
    assert not w.catalog.rows.ids
    toggle_readonly(w, answer)
    assert Preferences(w.prefs.root).show_readonly
    assert len(w.catalog.rows.ids) == 7 and "(7 / 702)" in w.cat_title.text()
    w.search.clear()
    assert len(w.catalog.rows.ids) == 702
    assert set(w.catalog.rows.ids) == set(w.core.catalog)
    w.set_language("en")
    w.switch_game("sc")
    w.switch_game("3rd")
    assert len(w.catalog.rows.ids) == 702
    toggle_readonly(w, answer)
    assert not Preferences(w.prefs.root).show_readonly
    assert set(w.catalog.rows.ids) == w.core.editable_ids


def test_locked_slot_items_visible_even_when_hidden_from_catalog(window, answer, tmp_path):
    w = window
    w.switch_game("3rd")
    path = tmp_path / "Auto1.sav"
    original = sample(w.core.adapter, {990: 2, 1003: 1, 1054: 1})
    path.write_bytes(original)
    assert w.open_path(path)
    assert w.active is w.inventory and w.inventory.selected_ids() == [990]
    assert w.item_name.text() == "Сепит земли"
    assert w.description.toPlainText() == w.t("sepith")
    assert not w.catalog.selected_ids()
    assert w.inventory.rows.ids == [990, 1003, 1054]
    toggle_readonly(w, answer)
    assert w.catalog.selected_ids() == [990]
    for i, why in (
        (1003, "unused"),
        (1054, "unused"),
        (991, "sepith"),
        (650, "monster"),
        (680, "debug"),
        (520, "zero_limit"),
        (1466, "unverified"),
    ):
        w.search.setText(f"{i:04}")
        assert w.catalog.rows.ids == [i]
        assert w.item_category.text() == w.t("readonly")
        assert w.description.toPlainText() == w.t(why)
        for control in (w.apply_btn, w.delete_btn, w.quantity, w.remove, w.edit):
            assert not control.isEnabled()
    toggle_readonly(w, answer)
    assert not w.catalog.rows.ids and not w.apply_btn.isEnabled()
    click_row(w.inventory, 1)
    QTest.keyClick(w.inventory, Qt.Key.Key_Delete)
    assert w.core.payload() == path.read_bytes() == original and not w.core.dirty


def test_hide_mid_batch_keeps_only_the_original_editable_targets(window, answer, tmp_path):
    w = window
    w.switch_game("3rd")
    path = tmp_path / "Auto1.sav"
    path.write_bytes(sample(w.core.adapter, {990: 3, 515: 4}))
    w.open_path(path)
    toggle_readonly(w, answer)
    w.catalog.select_ids([501, 515, 990, 1003])
    w.quantity.setValue(14)
    assert w.pending
    toggle_readonly(w, answer)
    assert w.pending and w.quantity.value() == 14 and w.catalog.selected_ids() == [501, 515]
    w.apply_btn.click()
    assert w.core.items == {990: 3, 515: 14, 501: 14}
    assert w.core.adapter.read(w.core.payload()) == w.core.items
    w.undo.click()
    assert w.core.payload() == path.read_bytes()


def test_hidden_favorite_can_be_revealed_from_settings(window, answer):
    w = window
    w.switch_game("3rd")
    toggle_readonly(w, answer)
    w.search.setText("1003")
    w.star.click()
    w.favorites.click()
    toggle_readonly(w, answer)
    assert not w.catalog.rows.ids and w.catalog.hint.text() == w.t("hidden_stars")
    assert Preferences(w.prefs.root).favorites["3rd"] == {1003}
    toggle_readonly(w, answer)
    assert w.catalog.rows.ids == [1003]


@pytest.mark.parametrize("width,height", [(980, 570), (1330, 694), (1672, 909)])
def test_card_titles_fit_or_elide_with_full_tooltip(window, app, width, height):
    w = window
    w.resize(width, height)
    w.search.setText("Combustion Engine")
    app.processEvents()
    assert "Двигатель внутреннего сгорания" in w.item_name.toolTip()
    assert "Combustion Engine" in w.item_name.toolTip()
    font, rendered = w.item_name.fitted()
    assert rendered and (rendered == w.item_name.text() or rendered.endswith("…"))
    assert font.pixelSize() >= 11
    assert w.card.rect().contains(w.delete_btn.geometry())
    assert w.item_name.geometry().bottom() < w.item_category.geometry().top()
    assert w.item_name.geometry().right() < w.star.geometry().left()


@pytest.mark.parametrize("draft", [5, 8])
def test_one_writable_row_in_mixed_selection_uses_its_own_quantity(window, answer, tmp_path, draft):
    w = window
    w.switch_game("3rd")
    path = tmp_path / "Auto1.sav"
    path.write_bytes(sample(w.core.adapter, {501: 5, 990: 1}))
    w.open_path(path)
    toggle_readonly(w, answer)
    w.catalog.select_ids([501, 990])
    assert w.quantity.value() == 5
    w.quantity.setValue(8)
    w.quantity.setValue(draft)
    toggle_readonly(w, answer)
    assert w.catalog.selected_ids() == [501]
    assert w.quantity.value() == draft and w.initial_quantity == 5
    assert w.pending == (draft != 5)
    w.quantity.setValue(1)
    assert w.pending and w.save.isEnabled()
    w.banner.buttons["en"].click()
    assert w.quantity.value() == 1 and w.pending
    w.quantity.setValue(5)
    assert not w.pending and not w.save.isEnabled()
    assert w.core.payload() == path.read_bytes()


@pytest.mark.parametrize("table_name", ["inventory", "catalog"])
def test_empty_selection_survives_language_and_settings(loaded, answer, table_name):
    w = loaded
    table = getattr(w, table_name)
    table.clearSelection()
    assert w.active is table and not table.selected_ids()
    w.banner.buttons["en"].click()
    assert not table.selected_ids() and not w.apply_btn.isEnabled()
    toggle_readonly(w, answer)
    assert not w.inventory.selected_ids() and not w.catalog.selected_ids()
    assert not w.apply_btn.isEnabled() and not w.delete_btn.isEnabled()


def test_hiding_selected_locked_row_does_not_target_another_item(window, answer, tmp_path):
    w = window
    w.switch_game("3rd")
    path = tmp_path / "Auto1.sav"
    path.write_bytes(sample(w.core.adapter, {501: 3, 990: 1}))
    w.open_path(path)
    toggle_readonly(w, answer)
    w.catalog.select_ids([990])
    assert w.item_name.text() == "Сепит земли"
    toggle_readonly(w, answer)
    assert not w.catalog.selected_ids() and not w.inventory.selected_ids()
    assert w.item_name.text() == w.t("pick") and not w.apply_btn.isEnabled()
    w.apply_btn.click()
    assert w.core.payload() == path.read_bytes()


@pytest.mark.parametrize("game", ["fc", "sc", "3rd"])
def test_other_subcategory_survives_resize_and_reselect(window, app, game):
    w = window
    w.switch_game(game)
    w.set_category("food")
    original = w.catalog.rows.ids.copy()
    assert original
    for width, height in ((1672, 909), (980, 570), (1230, 670)):
        w.resize(width, height)
        app.processEvents()
        w.games[game].click()
        assert w.category == "food" and w.catalog.rows.ids == original
        assert w.categories["other"].isChecked()
        assert w.categories["other"].toolTip() == w.t("food")
        assert not w.categories["all"].isChecked()


@pytest.mark.parametrize("language", ["ru", "en"])
def test_layout_breakpoints_keep_slot_and_detail_card_readable(window, app, tmp_path, language):
    w = window
    w.switch_game("3rd")
    w.set_language(language)
    source = tmp_path / "Auto0.sav"
    source.write_bytes(sample(w.core.adapter))
    w.open_path(source)
    w.catalog.selectAll()
    assert w.item_category.text() == w.t("batch")
    for width, height in [
        (900, 464),
        (930, 486),
        (900, 570),
        (980, 464),
        (980, 570),
        (1230, 670),
        (1330, 760),
        (1529, 814),
        (1530, 815),
        (1600, 819),
        (1672, 909),
        (1920, 1050),
    ]:
        w.resize(width, height)
        app.processEvents()
        assert w.width() == width and w.height() == height
        assert w.item_toolbar.spacing() == (2 if width < 980 else 7)
        assert w.playtime.text() == f"{w.t('time')} {discovery.playtime(w.core.game, w.core.original)}"
        assert not w.description.geometry().intersects(w.portrait.geometry())
        assert w.slot_title.geometry().right() < w.date.geometry().left()
        if 1210 <= width < 1660:
            assert w.navigation["find"].text().strip() == w.t("find_short")
            assert w.navigation["open"].text().strip() == w.t("open_short")
        assert w.navigation["open"].toolTip() == w.t("open")
        assert w.card.rect().contains(w.apply_btn.geometry())
        assert len(w.catalog.selected_ids()) == 668
        assert not w.core.dirty


def test_monitor_dpi_change_repaints_portrait_without_touching_draft(loaded, monkeypatch):
    w = loaded
    w.catalog.select_ids([501])
    w.quantity.setValue(19)
    calls = []
    render = w.game_icons.portrait

    def trace(row, size, ratio):
        calls.append((row.id, ratio))
        return render(row, size, ratio)

    monkeypatch.setattr(w.game_icons, "portrait", trace)
    monkeypatch.setattr(w.portrait, "devicePixelRatioF", lambda: 1.5)
    # QLabel.pixmap() resamples for the actual offscreen display. Check its input instead.
    assigned = []
    set_pixmap = w.portrait.setPixmap

    def capture(pixmap):
        assigned.append(pixmap.devicePixelRatioF())
        set_pixmap(pixmap)

    monkeypatch.setattr(w.portrait, "setPixmap", capture)
    QApplication.sendEvent(w, QEvent(QEvent.Type.DevicePixelRatioChange))
    assert calls == [(501, 1.5)] and assigned == [1.5]
    assert w.pending and w.quantity.value() == 19
    assert w.catalog.selected_ids() == [501] and not w.core.dirty


def test_search_updates_only_its_own_model(loaded, app):
    w = loaded
    resets = []
    w.catalog.rows.modelReset.connect(lambda: resets.append("catalog"))
    w.inventory.rows.modelReset.connect(lambda: resets.append("inventory"))
    w.search.setText("ТИАР")
    assert resets == ["catalog"]
    assert w.catalog.selected_ids() == w.inventory.selected_ids() == [501]
    w.inv_lens.click()
    w.inv_search.setText("0502")
    app.processEvents()
    assert resets == ["catalog", "inventory"]
    assert w.catalog.selected_ids() == w.inventory.selected_ids() == [502]


def test_icon_source_in_settings_preserves_draft_and_rejects_bad_folder(
    loaded, answer, tmp_path, monkeypatch
):
    from PySide6.QtWidgets import QLabel

    from sky_editor import game_icons, resources

    w = loaded
    manual = tmp_path / "Моя копия FC"
    manual.mkdir()
    automatic = tmp_path / "Steam" / "FakeGame"
    installs = []
    assert not w.game_icons.folder
    w.quantity.setValue(17)
    monkeypatch.setattr(resources, "candidate_folders", lambda *_: installs)
    monkeypatch.setattr(
        game_icons, "has_game_files", lambda game, path: path == manual or path in installs
    )
    monkeypatch.setattr(game_icons, "read_member", lambda *_: b"mock game")
    monkeypatch.setattr(game_icons, "unpack", lambda *_: b"\x00\xff" * 512**2)

    def verify(dlg):
        assert dlg.objectName() == "iconSettings"
        assert not dlg.findChild(QPushButton, "icon_refresh").isEnabled()
        assert len(dlg.findChildren(QLabel, "portrait")) == 6
        choose = dlg.findChild(QPushButton, "icon_folder")
        auto = dlg.findChild(QPushButton, "icon_auto")
        note = dlg.findChild(QLabel, "iconNotice")
        monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(manual))
        choose.click()
        assert w.game_icons.folder == manual
        assert Preferences(w.prefs.root).game_folders == {"fc": str(manual)}
        assert dlg.findChild(QPushButton, "icon_refresh").isEnabled()
        monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(tmp_path))
        choose.click()
        assert note.text() == w.t("icon_error") and w.game_icons.folder == manual
        auto.click()
        assert note.text() == w.t("icon_not_found") and w.game_icons.folder == manual
        assert Preferences(w.prefs.root).game_folders == {"fc": str(manual)}
        installs.append(automatic)
        auto.click()
        assert note.isHidden() and w.game_icons.folder == automatic
        assert not Preferences(w.prefs.root).game_folders

    answer("itemIcons")
    answer("close", verify)
    w.banner.settings.click()
    assert w.pending and w.quantity.value() == 17 and w.catalog.selected_ids() == [501]
    assert w.core.payload() == w.core.source.read_bytes()
    w.apply_btn.click()
    assert w.core.items[501] == 17


def test_about_opens_the_builtin_manual(window, answer):
    from PySide6.QtWidgets import QComboBox

    def inspect(dlg):
        assert dlg.objectName() == "documents"
        assert dlg.findChild(QComboBox).currentData() == "README_RU.md"

    answer("help")
    answer("close", inspect)
    window.banner.about.click()


@pytest.mark.parametrize("table_name", ["inventory", "catalog"])
def test_game_resource_reload_keeps_pending_edit_on_translated_row(
    loaded, answer, table_name, tmp_path, monkeypatch
):
    from PySide6.QtWidgets import QLabel

    from tests.test_game_text import _tables, _write

    w = loaded
    location = tmp_path / "Локализация"
    location.mkdir()
    target = ("Зелье луны".encode("cp1251"), "Восстанавливает 777 HP.".encode("cp1251"))
    dat = _write(location, "fc", _tables("fc", target))
    path = w.core.source
    original = path.read_bytes()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(location))

    def open_game(dlg):
        dlg.findChild(QPushButton, "icon_folder").click()
        msg = dlg.findChild(QLabel, "textSource").text()
        assert "RU" in msg and "366" in msg
        assert dlg.findChild(QLabel, "iconSource").text() == w.t("base_icons")
        assert dlg.findChild(QPushButton, "icon_refresh").isEnabled()

    answer("itemIcons")
    answer("close", open_game)
    w.banner.settings.click()
    assert w.item_name.text() == "Зелье луны"
    assert w.description.toPlainText() == "Восстанавливает 777 HP."
    assert Preferences(w.prefs.root).game_folders == {"fc": str(location)}
    assert w.core.source == path and not w.core.dirty
    w.set_language("en")
    assert w.item_name.text() == "Tear Balm" and "777" not in w.description.toPlainText()
    w.set_language("ru")
    table = getattr(w, table_name)
    if table is w.inventory:
        w.inv_lens.click()
    edit = w.inv_search if table is w.inventory else w.search
    for alias in ("тиар", "TEAR BALM", "луны"):
        edit.setText(alias)
        assert 501 in table.rows.ids
    table.select_ids([501])
    w.quantity.setValue(17)
    assert w.pending

    def refresh(dlg):
        update = dlg.findChild(QPushButton, "icon_refresh")
        dat.write_bytes(b"bad")
        update.click()
        assert dlg.findChild(QLabel, "iconNotice").text() == w.t("icon_error")
        assert w.item_name.text() == "Зелье луны" and w.quantity.value() == 17
        _write(location, "fc", _tables("fc", (b"Solar Tonic", b"Restore 350 HP.")))
        update.click()
        assert "EN" in dlg.findChild(QLabel, "textSource").text()

    answer("close", refresh)
    w.icon_settings()
    assert w.item_name.text() == "Solar Tonic"
    assert w.description.toPlainText() == "Restore 350 HP."
    assert w.active is table and table.selected_ids() == [501] and not edit.text()
    assert w.pending and w.quantity.value() == 17 and not w.core.dirty
    w.apply_btn.click()
    assert w.core.items[501] == 17
    w.undo.click()
    assert w.core.payload() == original == path.read_bytes()


@pytest.mark.parametrize("language", ["ru", "en"])
def test_settings_paths_are_elided_with_the_full_path_available(
    loaded, answer, tmp_path, language, monkeypatch
):
    from PySide6.QtWidgets import QLabel

    from tests.test_game_text import _tables, _write

    w = loaded
    w.resize(900, 464)
    w.set_language(language)
    long_path = tmp_path / ("W" * 100)
    long_path.mkdir()
    _write(long_path, "fc", _tables("fc", (b"Moon Balm", b"Heals 90 HP")))
    w.core.backup_dir = long_path / "Backups" / "fc"
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_: str(long_path))

    def verify(dlg, name, path):
        widget = dlg.findChild(QLabel, name)
        assert widget.toolTip() == str(path) == widget.accessibleName()
        assert "…" in widget.text()
        assert widget.fontMetrics().horizontalAdvance(widget.text()) <= widget.width() + 1

    def choose(dlg):
        dlg.findChild(QPushButton, "icon_folder").click()
        QApplication.processEvents()
        verify(dlg, "iconPath", long_path)
        dlg.findChild(QPushButton, "icon_refresh").click()
        QApplication.processEvents()
        verify(dlg, "iconPath", long_path)

    answer("itemIcons", lambda dlg: verify(dlg, "backupPath", w.core.backup_dir))
    answer("close", choose)
    w.banner.settings.click()
