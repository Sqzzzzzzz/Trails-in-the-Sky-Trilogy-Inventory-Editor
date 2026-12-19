"""Slot identification, layout changes, dialogs and keyboard navigation."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QPlainTextEdit, QPushButton, QTableWidget

from sky_editor.dialogs import review, slot_picker
from sky_editor.discovery import Candidate
from tests import test_ui
from tests.test_adapters import sample

app, answer, window = test_ui.app, test_ui.answer, test_ui.window


@pytest.mark.parametrize("language", ["ru", "en"])
def test_slot_number_playtime_and_filename_fit_at_breakpoints(window, tmp_path, language):
    w = window
    w.switch_game("3rd")
    w.set_language(language)
    for name in ("Auto999.sav", "SVDAT9999.SAV"):
        slot = tmp_path / name
        slot.write_bytes(sample(w.core.adapter))
        assert w.open_path(slot)
        for size in ((900, 464), (900, 750), (980, 750), (1330, 680), (1530, 815)):
            w.resize(*size)
            QApplication.processEvents()
            # Windows' offscreen plugin has no fonts. These are minimum logical
            # dimensions measured with Segoe UI in the native Windows backend.
            assert w.slot_title.width() >= (268 if w.scale == 1 and language == "ru" else 143)
            assert w.slot_title.height() >= 20
            assert w.playtime.width() >= 123 and w.playtime.height() >= 16
            assert w.filename.width() >= 100 and w.date.width() >= 91
            for label in (w.slot_title, w.playtime, w.filename, w.date):
                assert w.slot_box.rect().contains(label.geometry())


@pytest.mark.parametrize("language", ["ru", "en"])
def test_slot_path_can_be_read_and_copied_in_review_and_picker(window, tmp_path, answer, language):
    w = window
    w.resize(900, 464)
    w.set_language(language)
    folder = tmp_path / ("W" * 100)
    folder.mkdir()
    paths = [folder / f"SVDAT{n:03}.SAV" for n in (1, 2)]
    for path in paths:
        path.write_bytes(sample(w.core.adapter))
    assert w.open_path(paths[0])
    assert w._change({501: 7})

    def check(dlg, expected):
        field = dlg.findChild(QLineEdit, "slotPath")
        assert field and field.isReadOnly()
        assert field.text() == field.toolTip() == str(expected)
        assert field.cursorPosition() == len(field.text())
        assert field.width() >= field.fontMetrics().horizontalAdvance(expected.name)
        assert dlg.width() <= w.width() and dlg.height() <= w.height()
        field.selectAll()
        assert field.selectedText() == str(expected)

    def inspect_picker(dlg):
        table = dlg.findChild(QTableWidget, "slots")
        for row, path in enumerate(paths):
            table.selectRow(row)
            check(dlg, path)
        table.setCurrentCell(-1, -1)
        assert not dlg.findChild(QLineEdit, "slotPath").text()
        assert not dlg.findChild(QPushButton, "choose").isEnabled()

    answer("cancel", lambda dlg: check(dlg, paths[0]))
    review(w, w.core.changes, save=True)
    answer("close", lambda dlg: check(dlg, paths[1]))
    review(w, w.core.changes, compare_to=paths[1])
    answer("cancel", inspect_picker)
    slot_picker(w, [Candidate(path, 0) for path in paths])


@pytest.mark.parametrize(
    "message",
    [
        "Access denied " + "W" * 220 + "/SVDAT003.SAV",
        "Access denied " + "Windows folder/" * 300 + "SVDAT003.SAV",
        "Error details\n" * 80 + "SVDAT003.SAV",
    ],
)
def test_long_error_fits_and_preserves_complete_message(window, answer, message):
    window.resize(900, 464)

    def inspect(dlg):
        field = dlg.findChild(QPlainTextEdit)
        assert field and field.isReadOnly()
        assert field.toPlainText() == message
        assert field.horizontalScrollBar().maximum() == 0
        assert dlg.width() <= window.width() and dlg.height() <= window.height()
        assert dlg.rect().contains(dlg.findChild(QPushButton, "close").geometry())

    answer("close", inspect)
    window.show_error(OSError(message))


@pytest.mark.parametrize("language", ["ru", "en"])
def test_unloaded_hint_gets_full_width_until_a_save_opens(window, tmp_path, language):
    w = window
    w.set_language(language)
    for width, height in ((900, 464), (1672, 909), (980, 570)):
        w.resize(width, height)
        QApplication.processEvents()
        assert w.playtime.text() == w.t("hint_open")
        assert w.playtime.width() >= w.slot_box.width() - 50
    for filename in ("SVDAT001.SAV", "SVDAT002.SAV"):
        slot = tmp_path / filename
        slot.write_bytes(sample(w.core.adapter))
        assert w.open_path(slot)
        QApplication.processEvents()
        assert w.filename.isVisible() and w.filename.text() == filename
        assert w.filename.width() >= 100
        assert w.playtime.geometry().right() < w.filename.geometry().left()


def test_status_and_backup_elide_middle_without_replacing_full_text(window, tmp_path):
    w = window
    w.resize(900, 464)
    filename = "SVDAT001." + "9" * 60 + ".bak"
    slot = tmp_path / filename
    slot.write_bytes(sample(w.core.adapter))
    assert w.open_path(slot)
    message = "Saved to " + "long/directory/" * 30 + "SVDAT005.SAV"
    w.status_message(message)
    QApplication.processEvents()
    assert w.status_text.text() == w.status_text.toolTip() == message
    assert w.filename.text() == filename
    for label, prefix, suffix in ((w.filename, "SV", ".bak"), (w.status_text, "Saved", "SVDAT005.SAV")):
        visible = label.display_text()
        assert visible.startswith(prefix) and visible.endswith(suffix)
        assert len(visible) < len(label.text())
    # Offscreen may use a fallback font. Recreate a field wide enough to
    # show the entire slot and extension while shortening only the timestamp.
    w.filename.setFixedWidth(w.filename.fontMetrics().horizontalAdvance("SVDAT001.2….bak"))
    assert w.filename.display_text().startswith("SVDAT001")


def test_resizing_preserves_scrolled_rows_without_changing_selection(window, tmp_path):
    w = window
    slot = tmp_path / "SVDAT001.SAV"
    slot.write_bytes(sample(w.core.adapter, dict.fromkeys(sorted(w.core.editable_ids), 1)))
    assert w.open_path(slot)
    w.resize(900, 464)
    QApplication.processEvents()
    tables = (w.inventory, w.catalog)
    for table in tables:
        table.verticalScrollBar().setValue(120)
    rows = [table.rowAt(0) for table in tables]
    assert all(0 < row < table.currentIndex().row() for row, table in zip(rows, tables, strict=True))
    for size in ((1360, 740), (1672, 909), (1450, 720), (900, 464)):
        w.resize(*size)
        QApplication.processEvents()
        assert [table.rowAt(0) for table in tables] == rows
        assert all(table.selected_ids() == [501] for table in tables)


def test_shrinking_window_keeps_a_visible_selection_in_view(window, tmp_path):
    w = window
    slot = tmp_path / "SVDAT001.SAV"
    slot.write_bytes(sample(w.core.adapter, dict.fromkeys(sorted(w.core.editable_ids), 1)))
    assert w.open_path(slot)
    w.resize(1672, 909)
    QApplication.processEvents()
    for table in (w.inventory, w.catalog):
        table.scrollTo(table.currentIndex(), table.ScrollHint.PositionAtBottom)
        assert table.viewport().rect().intersects(table.visualRect(table.currentIndex()))
    w.resize(900, 464)
    QApplication.processEvents()
    for table in (w.inventory, w.catalog):
        assert table.viewport().rect().intersects(table.visualRect(table.currentIndex()))
        assert table.selected_ids() == [501]


def test_shrink_keeps_the_second_row_in_place_if_it_fits(window, tmp_path):
    w = window
    slot = tmp_path / "SVDAT001.SAV"
    slot.write_bytes(sample(w.core.adapter, dict.fromkeys(sorted(w.core.editable_ids), 1)))
    assert w.open_path(slot)
    w.resize(1672, 909)
    QApplication.processEvents()
    tables = w.inventory, w.catalog
    for table in tables:
        row = table.currentIndex().row()
        table.verticalScrollBar().setValue((row - 1) * table.rowHeight(row))
    w.resize(900, 464)
    QApplication.processEvents()
    for table in tables:
        assert table.rowAt(0) == table.currentIndex().row() - 1
        assert table.viewport().rect().contains(table.visualRect(table.currentIndex()))


def test_shrink_ignores_a_stale_current_index_after_batch_selection(window, tmp_path):
    w = window
    slot = tmp_path / "SVDAT001.SAV"
    slot.write_bytes(sample(w.core.adapter, dict.fromkeys(sorted(w.core.editable_ids), 1)))
    assert w.open_path(slot)
    w.resize(1672, 909)
    QApplication.processEvents()
    table = w.inventory
    table.scrollTo(table.currentIndex(), table.ScrollHint.PositionAtBottom)
    w.catalog.select_ids([501, 502])
    assert not table.selected_ids()
    first = table.rowAt(0)
    w.resize(900, 464)
    QApplication.processEvents()
    assert table.rowAt(0) == first
    assert not table.selected_ids() and w.card_ids == {501, 502}


def test_tab_leaves_read_only_tables_without_changing_the_edit_target(window, tmp_path, answer):
    w = window
    slot = tmp_path / "SVDAT001.SAV"
    slot.write_bytes(sample(w.core.adapter))
    assert w.open_path(slot)
    w.activateWindow()
    QApplication.processEvents()
    for table in (w.inventory, w.catalog):
        table.setFocus()
        QTest.keyClick(table, Qt.Key.Key_Tab)
        assert not table.hasFocus()
        assert table.selected_ids() == [501] and w.card_ids == {501}

    def check(dlg):
        table = dlg.findChild(QTableWidget)
        assert not table.tabKeyNavigation()

    answer("cancel", check)
    slot_picker(w, [Candidate(slot, 0)])


def test_keyboard_focus_is_visible_even_on_checked_controls(window, tmp_path):
    w = window
    slot = tmp_path / "SVDAT001.SAV"
    slot.write_bytes(sample(w.core.adapter))
    assert w.open_path(slot)
    assert w._change({501: 8})
    w.activateWindow()
    QApplication.processEvents()
    for control in (
        w.navigation["inventory"],
        *w.banner.buttons.values(),
        w.changes,
        w.description,
        w.inventory,
        w.catalog,
        w.categories["all"],
    ):
        w.search.setFocus()
        QApplication.processEvents()
        normal = control.grab().toImage()
        control.setFocus(Qt.FocusReason.TabFocusReason)
        QApplication.processEvents()
        assert control.hasFocus()
        assert normal != control.grab().toImage(), control.objectName()
