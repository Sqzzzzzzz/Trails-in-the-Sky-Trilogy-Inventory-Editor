"""Localized dialogs for selecting files and reviewing inventory-only changes."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHeaderView,
    QLineEdit,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from . import GAMES
from .discovery import playtime, preview
from .hud import CENTER, GOLD, LEFT, box, button, label
from .names import item_name, name_tip
from .storage import read_limited


class Dialog(QDialog):
    def __init__(self, owner, title, *, width=510):
        super().__init__(owner)
        self.owner = owner
        self.t = owner.t
        self.setWindowTitle(title)
        self.setMinimumWidth(min(owner.width() - 48, width))
        self.content = box(self, vertical=True, margins=20, spacing=15)
        self.content.addWidget(label(title, "heading"))
        self.content.addStretch(0)
        self.actions = box(spacing=10)
        self.actions.addStretch(1)
        self.content.addLayout(self.actions)
        self.choice = None

    def exec(self):
        try:
            return super().exec()
        finally:
            self.deleteLater()

    def append(self, widget, stretch=0):
        self.content.insertWidget(self.content.count() - 2, widget, stretch)
        return widget

    def message(self, text, style=""):
        w = label(text, style)
        w.setWordWrap(True)
        w.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.append(w)
        return w

    def action(self, key, role="normal", symbol=None):
        def choose():
            self.choice = key
            if key in ("cancel", "close"):
                self.reject()
            else:
                self.accept()

        w = button(key, choose, symbol, role=role, text=self.t(key))
        w.setMinimumHeight(36)
        self.actions.addWidget(w)
        if key in ("cancel", "close"):
            w.setDefault(True)
        return w

    def table(self, headers, count):
        table = QTableWidget(count, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setTabKeyNavigation(False)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setShowGrid(False)
        table.setAlternatingRowColors(True)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(32)
        table.horizontalHeader().setFixedHeight(34)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setMinimumHeight(124)
        return self.append(table, 1)


def ask(owner, title, text, *keys):
    dialog = Dialog(owner, title)
    dialog.ensurePolished()
    metrics = dialog.fontMetrics()
    # Account for both unbroken names and deeply nested paths with spaces.
    # Reserve room for the title, margins and buttons on short displays.
    width = dialog.minimumWidth() - 40
    bounds = metrics.boundingRect(QRect(0, 0, width, 0), Qt.TextFlag.TextWordWrap, text)
    if bounds.width() > width or bounds.height() > owner.height() - 180:
        details = dialog.append(QPlainTextEdit())
        details.setReadOnly(True)
        details.setAccessibleName(title)
        details.setTabChangesFocus(True)
        details.setPlainText(text)
        details.setFixedHeight(metrics.lineSpacing() * 5 + 20)
    else:
        dialog.message(text)
    for k in keys:
        dialog.action(k, "normal" if k in ("close", "cancel", "discard") else "primary")
    dialog.exec()
    return dialog.choice


def _slot_path(dialog):
    """Keep long filenames visible at the end and the full path available for copying."""
    field = QLineEdit()
    field.setObjectName("slotPath")
    field.setAccessibleName(dialog.t("file"))
    field.setReadOnly(True)
    field.textChanged.connect(field.setToolTip)
    return field


def slot_picker(owner, candidates):
    t = owner.t
    game = owner.core.game
    dlg = Dialog(owner, f"{t('find')}   ·   {GAMES[game]}", width=830)
    dlg.setObjectName("slotPicker")
    dlg.resize(870, min(630, owner.height() - 50))
    table = dlg.table([t("file"), t("date"), t("folder")], len(candidates))
    table.setObjectName("slots")
    table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
    for n in (0, 1):
        table.horizontalHeader().setSectionResizeMode(n, QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(n, 176)
    for n, match in enumerate(candidates):
        try:
            stamp = datetime.fromtimestamp(match.modified).strftime("%Y-%m-%d  %H:%M")
        except (ValueError, OverflowError, OSError):
            stamp = "—"
        for col, value in enumerate(
            (
                match.path.name,
                stamp,
                str(match.path.parent),
            )
        ):
            cell = QTableWidgetItem(value)
            cell.setToolTip(str(match.path))
            table.setItem(n, col, cell)
    summary = dlg.append(QWidget())
    row = box(summary, spacing=16)
    thumb = label("", "preview", CENTER)
    thumb.setFixedSize(116, 87)
    row.addWidget(thumb)
    info = box(vertical=True, spacing=4)
    row.addLayout(info, 1)
    text = label("", shrink=True)
    info.addWidget(text)
    path_field = _slot_path(dlg)
    info.addWidget(path_field)
    dlg.action("cancel")
    choose = dlg.action("choose", "primary", "open")
    choose.setDefault(True)

    def update_preview():
        index = table.currentRow()
        if index < 0:
            path_field.clear()
            thumb.clear()
            text.clear()
            choose.setEnabled(False)
            return
        path = candidates[index].path
        path_field.setText(str(path))
        thumb.clear()
        try:
            data = read_limited(path, owner.core.adapter.size)
            items = owner.core.adapter.read(data)
            image = preview(game, data)
            if image is not None:
                thumb.setPixmap(
                    QPixmap.fromImage(image).scaled(
                        thumb.size(),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            else:
                thumb.setText(GAMES[game])
            text.setText(
                f"{t('time')}   {playtime(game, data)}      ·      {t('inventory')}   {len(items)}"
            )
            choose.setEnabled(True)
        except (OSError, ValueError):
            text.setText(t("save_format"))
            choose.setEnabled(False)

    table.currentCellChanged.connect(update_preview)
    table.cellDoubleClicked.connect(lambda *_: choose.click())
    table.selectRow(0)
    update_preview()
    if dlg.exec() and dlg.choice == "choose" and table.currentRow() >= 0:
        return candidates[table.currentRow()].path
    return None


def review(owner, changes, *, compare_to=None, save=False):
    t = owner.t
    core = owner.core
    title = t("compare").rstrip("…") if compare_to else t("changes")
    dlg = Dialog(owner, f"{title}   ·   {GAMES[core.game]}   ·   {len(changes)}", width=700)
    dlg.setObjectName("review")
    dlg.resize(740, min(owner.height() - 40, 560))
    path_field = dlg.append(_slot_path(dlg))
    path_field.setText(str(compare_to or core.source))
    headers = [
        "ID",
        t("name"),
        t("current" if compare_to else "before"),
        t("other_save" if compare_to else "after"),
    ]
    table = dlg.table(headers, len(changes))
    for col in (0, 2, 3):
        table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(col, 94)
    risky = False
    for n, change in enumerate(changes):
        item = core.item(change.item_id)
        risky |= item.category == "key"
        name = item_name(item, t.language)
        for col, value in enumerate((f"{item.id:04}", name, str(change.before), str(change.after))):
            cell = QTableWidgetItem(value)
            cell.setTextAlignment(LEFT if col == 1 else CENTER)
            if col == 1:
                cell.setIcon(owner.game_icons.icon(item))
                cell.setToolTip(name_tip(item, t.language))
            if col == 3:
                from PySide6.QtGui import QColor

                cell.setForeground(QColor(GOLD))
            table.setItem(n, col, cell)
    if risky and not compare_to:
        dlg.message(t("key_warn"), "warning")
    if save:
        dlg.message(t("save_info" if core.can_overwrite else "copy_only"))
        dlg.action("cancel")
        dlg.action("save_as", "primary")
        if core.can_overwrite:
            dlg.action("overwrite", "normal", "save")
    else:
        dlg.action("close")
    dlg.exec()
    return dlg.choice
