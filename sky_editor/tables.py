"""Virtualized inventory and catalog views with stable ID selection."""

from __future__ import annotations

from textwrap import fill

from PySide6.QtCore import (
    QAbstractTableModel,
    QItemSelection,
    QItemSelectionModel,
    QModelIndex,
    QPersistentModelIndex,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableView

from .descriptions import card_text
from .hud import CENTER, GOLD, IGNORE, LEFT, label
from .names import item_name, name_tip, sort_key

ROLE = Qt.ItemDataRole
FLAGS = QItemSelectionModel.SelectionFlag
ASC = Qt.SortOrder.AscendingOrder
DESC = Qt.SortOrder.DescendingOrder
ROOT = QModelIndex()


class ItemModel(QAbstractTableModel):
    def __init__(self, owner, inventory):
        super().__init__(owner)
        self.owner = owner
        self.inventory = inventory
        self.ids = []
        self.keys = ("name", "qty") if inventory else ("ID", "name", "category")

    def rowCount(self, parent=ROOT):
        return 0 if parent.isValid() else len(self.ids)

    def columnCount(self, parent=ROOT):
        return 0 if parent.isValid() else len(self.keys)

    def headerData(self, section, orientation, role=ROLE.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(self.keys):
            key = self.keys[section]
            if role == ROLE.DisplayRole:
                return "ID" if key == "ID" else self.owner.t(key)
            if role == ROLE.TextAlignmentRole:
                return LEFT if key == "name" else CENTER

    def data(self, index, role=ROLE.DisplayRole):
        if not index.isValid() or index.row() >= len(self.ids):
            return None
        i = self.ids[index.row()]
        core = self.owner.core
        key = self.keys[index.column()]
        if role == ROLE.UserRole:
            return i
        if role == ROLE.DisplayRole:
            if key == "ID":
                return f"{i:04}"
            if key == "qty":
                return f"×  {core.items.get(i, 0)}"
            if key == "category":
                return self.owner.t(core.item(i).category)
            return ("★ " if i in self.owner.stars else "") + item_name(
                core.item(i), self.owner.t.language
            )
        if role == ROLE.DecorationRole and key == "name":
            return self.owner.game_icons.icon(core.item(i))
        if role == ROLE.TextAlignmentRole:
            return LEFT if key == "name" else CENTER
        if role == ROLE.ForegroundRole:
            if not core.limits.get(i):
                return QColor("#96a9bc")
            if key == "qty" and core.before.get(i) != core.items.get(i):
                return QColor(GOLD)
            if key == "name" and i in self.owner.stars:
                return QColor("#ffda8b")
        if role == ROLE.ToolTipRole:
            item = core.item(i)
            t = self.owner.t
            body = "\n".join(fill(line, width=52) for line in card_text(core.game, item, t).splitlines())
            mode = "" if item.limit else f"  ·  {t('readonly')}"
            return f"{name_tip(item, t.language)}  ·  ID {i:04}{mode}\n{body}"
        return None


class ItemTable(QTableView):
    activated_rows = Signal()
    remove_requested = Signal()

    def __init__(self, owner, inventory):
        super().__init__()
        self.owner = owner
        self.inventory = inventory
        self.rows = ItemModel(owner, inventory)
        self.setModel(self.rows)
        self.setObjectName("inventoryTable" if inventory else "catalogTable")
        self.setSizePolicy(IGNORE, IGNORE)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setWordWrap(False)
        self.verticalHeader().hide()
        self.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        head = self.horizontalHeader()
        head.setSectionsClickable(True)
        head.setHighlightSections(False)
        head.setMinimumSectionSize(30)
        head.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        head.setSectionResizeMode(0 if inventory else 1, QHeaderView.ResizeMode.Stretch)
        self.column = -1 if inventory else 0
        self.order = ASC
        head.setSortIndicatorShown(True)
        head.setSortIndicator(self.column, self.order)
        head.sortIndicatorChanged.connect(self._sort)
        self.selectionModel().selectionChanged.connect(self._selected)
        self._selection_activated = False
        self.clicked.connect(self._clicked)
        self.hint = label("", "muted", CENTER)
        self.hint.setParent(self.viewport())
        self.hint.setWordWrap(True)
        self.hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hint.hide()
        self.locked = False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # A shrinking viewport can hide a selection that used to be visible.
        # Do not jump back to it if the user had already scrolled away.
        current = self.currentIndex()
        row = current.row()
        height = event.size().height()
        if row >= 0 and height < event.oldSize().height() and self.selectionModel().isSelected(current):
            top = self.rowViewportPosition(row)
            if 0 <= top < event.oldSize().height() and top + self.rowHeight(row) > height:
                # Qt can briefly collapse the viewport to zero during relayout.
                # Wait for the final size. A model reset invalidates this index.
                target = QPersistentModelIndex(current)
                QTimer.singleShot(0, self, lambda: self._keep_visible(target))
        self.hint.setGeometry(self.viewport().rect().adjusted(12, 3, -12, -3))
        available = self.width()
        if self.inventory:
            self.setColumnWidth(1, max(88, min(140, round(available * 0.29))))
        else:
            self.setColumnWidth(0, max(51, min(76, round(available * 0.15))))
            self.setColumnWidth(2, max(92, min(153, round(available * 0.315))))

    def _keep_visible(self, target):
        current = self.currentIndex()
        if not target.isValid() or target != current or not self.selectionModel().isSelected(current):
            return
        row = current.row()
        height = self.viewport().height()
        top = self.rowViewportPosition(row)
        if height > 0 and top >= 0 and top + self.rowHeight(row) > height:
            bar = self.verticalScrollBar()
            bar.setValue(bar.value() + top - max(0, height - self.rowHeight(row)))

    def _selected(self, *_):
        if not self.locked:
            self._selection_activated = True
            self.activated_rows.emit()

    def mousePressEvent(self, event):
        self._selection_activated = False
        super().mousePressEvent(event)

    def _clicked(self, _):
        # A click on a synchronized row can switch tables without changing
        # selection. A click that changed selection already activated the card.
        if not self._selection_activated:
            self.activated_rows.emit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Delete and self.inventory:
            # Deleting a batch can automatically select a different stack.
            if not event.isAutoRepeat():
                self.remove_requested.emit()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.activated_rows.emit()
            self.owner.focus_quantity()
            return
        super().keyPressEvent(event)

    def set_scale(self, scale):
        side = round(24 * scale)
        self.setIconSize(QSize(side, side))
        self.verticalHeader().setMinimumSectionSize(20)
        self.verticalHeader().setDefaultSectionSize(round((32 if self.inventory else 27) * scale))
        self.horizontalHeader().setFixedHeight(round((36 if self.inventory else 31) * scale))

    def _sort(self, section, order):
        self.column, self.order = section, order
        self.reload(self.rows.ids, self.selected_ids(), reveal=True)

    def selected_ids(self):
        # A select-all operation represents hundreds of stacks in one Qt range.
        rows = {
            i
            for span in self.selectionModel().selection()
            for i in range(span.top(), span.bottom() + 1)
            if 0 <= i < len(self.rows.ids)
        }
        return [self.rows.ids[i] for i in sorted(rows)]

    def _key(self, i):
        core = self.owner.core
        key = self.rows.keys[self.column]
        if key == "ID":
            return i
        if key == "name":
            return sort_key(item_name(core.item(i), self.owner.t.language))
        if key == "qty":
            return core.items.get(i, 0)
        return self.owner.t(core.item(i).category).casefold()

    def select_ids(self, ids, *, reveal=False):
        wanted = set(ids)
        selection = QItemSelection()
        first = None
        start = None
        # Rebuild runs of adjacent rows, including the final one, in display order.
        for row in range(len(self.rows.ids) + 1):
            if row < len(self.rows.ids) and self.rows.ids[row] in wanted:
                if start is None:
                    start = self.rows.index(row, 0)
                    if first is None:
                        first = start
            elif start is not None:
                selection.select(start, self.rows.index(row - 1, len(self.rows.keys) - 1))
                start = None
        sm = self.selectionModel()
        sm.select(selection, FLAGS.ClearAndSelect)
        if first is not None:
            sm.setCurrentIndex(first, FLAGS.NoUpdate)
            if reveal:
                self.scrollTo(first, QAbstractItemView.ScrollHint.PositionAtTop)

    def reload(self, ids, selected, *, reveal=False, fallback=False, message=None):
        self.locked = True
        pos = self.verticalScrollBar().value()
        rows = list(ids)
        if self.column >= 0:
            rows.sort(key=self._key, reverse=self.order == DESC)
        self.rows.beginResetModel()
        self.rows.ids = rows
        self.rows.endResetModel()
        self.hint.setVisible(not rows)
        if message is not None:
            self.hint.setText(message)
        if fallback and rows and set(rows).isdisjoint(selected):
            selected = rows[:1]
            reveal = True
        if not reveal:
            self.verticalScrollBar().setValue(pos)
        self.select_ids(selected, reveal=reveal)
        self.locked = False
