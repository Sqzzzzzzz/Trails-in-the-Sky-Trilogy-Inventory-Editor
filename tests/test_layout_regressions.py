"""Regressions for identifying the save being edited in compact windows."""

import pytest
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


def test_error_with_unbroken_directory_fits_and_preserves_complete_message(window, answer):
    window.resize(900, 464)
    message = "Access denied " + "W" * 220 + "/SVDAT003.SAV"

    def inspect(dlg):
        field = dlg.findChild(QPlainTextEdit)
        assert field and field.isReadOnly()
        assert field.toPlainText() == message
        assert field.horizontalScrollBar().maximum() == 0
        assert dlg.width() <= window.width() and dlg.height() <= window.height()
        assert dlg.rect().contains(dlg.findChild(QPushButton, "close").geometry())

    answer("close", inspect)
    window.show_error(OSError(message))
