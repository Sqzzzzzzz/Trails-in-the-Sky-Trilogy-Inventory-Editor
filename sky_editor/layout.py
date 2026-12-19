"""Main window composition. Sizes in the concept are logical pixels at 1672×909."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QFrame,
    QLineEdit,
    QPlainTextEdit,
    QWidget,
)

from . import GAMES
from .hud import (
    CENTER,
    FIXED,
    GOLD,
    GREEN,
    IGNORE,
    RIGHT,
    WHITE,
    Banner,
    CardLabel,
    CategoryButton,
    GameButton,
    Panel,
    PathLabel,
    box,
    button,
    icon,
    label,
)
from .quantity import QuantityInput
from .tables import ItemTable
from .theme import stylesheet

FILTERS = ("all", "consumable", "weapon", "armor", "accessory", "quartz", "book", "other")


def divider(vertical=False):
    line = QFrame()
    line.setObjectName("line")
    if vertical:
        line.setFixedWidth(1)
    else:
        line.setFixedHeight(1)
    return line


def search_field(name):
    edit = QLineEdit()
    edit.setObjectName(name)
    edit.setClearButtonEnabled(True)
    edit.setSizePolicy(IGNORE, FIXED)
    edit.addAction(icon("find"), QLineEdit.ActionPosition.LeadingPosition)
    palette = edit.palette()
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#a4b9d1"))
    edit.setPalette(palette)
    return edit


def heading(row, symbol):
    pic = label()
    pic.setPixmap(icon(symbol, GOLD, True).pixmap(26, 26))
    row.addWidget(pic)
    title = label("", "heading", shrink=True)
    row.addWidget(title, 1)
    return title


class MainLayout:
    def make_ui(self):
        canvas = QWidget()
        self.setCentralWidget(canvas)
        root = box(canvas, vertical=True)
        self.banner = Banner()
        root.addWidget(self.banner)
        body = box(spacing=1)
        root.addLayout(body, 1)
        self.nav = Panel("nav")
        body.addWidget(self.nav)
        nav = box(self.nav, vertical=True, margins=(2, 28, 2, 0), spacing=1)
        actions = {
            "inventory": self.go_inventory,
            "open": self.open_dialog,
            "find": self.find_saves,
            "about": self.about,
        }
        self.navigation = {}
        for key, action in actions.items():
            w = button(key, action, key, WHITE if key == "about" else GOLD, "nav")
            self.navigation[key] = w
            nav.addWidget(w)
        nav.addStretch(1)
        self.navigation["inventory"].setCheckable(True)
        self.navigation["inventory"].setChecked(True)
        self.banner.settings.clicked.connect(self.settings)
        self.banner.about.clicked.connect(self.about)
        for key, w in self.banner.buttons.items():
            w.clicked.connect(lambda _, k=key: self.set_language(k))

        area = box(vertical=True, spacing=4)
        body.addLayout(area, 1)
        self.top = Panel()
        area.addWidget(self.top)
        self._top_layout()
        middle = box(margins=(3, 0, 3, 0), spacing=5)
        area.addLayout(middle, 1)
        self.inv_panel = Panel()
        self.cat_panel = Panel()
        self.card = Panel("detail")
        for w, stretch in ((self.inv_panel, 372), (self.cat_panel, 379), (self.card, 244)):
            w.setSizePolicy(IGNORE, IGNORE)
            middle.addWidget(w, stretch)
        self._inventory_layout()
        self._catalog_layout()
        self._detail_layout()
        self.bottom = Panel()
        area.addWidget(self.bottom)
        self._bottom_layout()
        self.status = QFrame()
        self.status.setObjectName("status")
        root.addWidget(self.status)
        status = box(self.status, margins=(16, 1, 16, 1), spacing=12)
        self.status_icon = label()
        self.status_icon.setPixmap(icon("ok", GREEN).pixmap(21, 21))
        self.status_text = PathLabel()
        self.status_context = label("", "mini", RIGHT)
        status.addWidget(self.status_icon)
        status.addWidget(self.status_text, 1)
        status.addWidget(self.status_context)

    def _top_layout(self):
        self.top_row = box(self.top, margins=(24, 8, 20, 13), spacing=17)
        left = box(vertical=True, spacing=6)
        self.top_row.addLayout(left, 49)
        self.game_caption = label("", "subheading")
        left.addWidget(self.game_caption)
        cards = box(spacing=12)
        left.addLayout(cards, 1)
        self.games = {}
        for game in GAMES:
            btn = GameButton(game)
            btn.clicked.connect(lambda _, g=game: self.switch_game(g))
            self.games[game] = btn
            cards.addWidget(btn, 1)
        self.top_row.addWidget(divider(True))
        right = box(vertical=True, spacing=3)
        self.top_row.addLayout(right, 51)
        self.slot_caption = label("", "subheading")
        right.addWidget(self.slot_caption)
        slot = QFrame()
        slot.setObjectName("slotBox")
        slot.setSizePolicy(IGNORE, IGNORE)
        right.addWidget(slot, 1)
        self.slot_box = slot
        row = box(slot, margins=(9, 4, 12, 4), spacing=12)
        self.slot_row = row
        self.thumbnail = label("", "preview", CENTER)
        self.thumbnail.setSizePolicy(FIXED, IGNORE)
        row.addWidget(self.thumbnail)
        info = box(vertical=True)
        row.addLayout(info, 1)
        self.slot_title = label("", "heading", shrink=True)
        self.playtime = label("", "muted", shrink=True)
        info.addWidget(self.slot_title)
        info.addWidget(self.playtime)
        names = box(vertical=True)
        row.addLayout(names, 1)
        self.date = label("", "muted", RIGHT, shrink=True)
        self.filename = PathLabel(RIGHT, filename=True)
        names.addWidget(self.date)
        names.addWidget(self.filename)
        self.slot_tick = label()
        row.addWidget(self.slot_tick)

    def _inventory_layout(self):
        self.inv_col = box(self.inv_panel, vertical=True, margins=(14, 10, 12, 11), spacing=8)
        row = box(spacing=10)
        self.inv_col.addLayout(row)
        self.inv_title = heading(row, "inventory")
        self.inv_lens = button("filterInventory", self.toggle_inventory_search, "find", role="flat")
        self.inv_lens.setCheckable(True)
        row.addWidget(self.inv_lens)
        self.inv_search = search_field("inventorySearch")
        self.inv_search.textChanged.connect(self.filter_inventory)
        self.inv_search.hide()
        self.inv_col.addWidget(self.inv_search)
        toolbar = box(spacing=7)
        self.item_toolbar = toolbar
        self.inv_col.addLayout(toolbar)
        toolbar.addStretch()
        self.add = button("add", self.add_from_catalog, "add")
        self.edit = button("edit", self.edit_selection, "edit")
        self.remove = button("remove", self.remove_inventory, "remove")
        for w in (self.add, self.edit, self.remove):
            toolbar.addWidget(w)
        self.inventory = ItemTable(self, True)
        self.inventory.setTabKeyNavigation(False)
        self.inventory.activated_rows.connect(lambda: self.activate_table(self.inventory))
        self.inventory.doubleClicked.connect(self.edit_selection)
        self.inventory.remove_requested.connect(self.remove_inventory)
        self.inv_col.addWidget(self.inventory, 1)

    def _catalog_layout(self):
        self.cat_col = box(self.cat_panel, vertical=True, margins=(14, 10, 12, 11), spacing=8)
        row = box(spacing=9)
        self.cat_col.addLayout(row)
        self.cat_title = heading(row, "catalog")
        self.favorites = button("favorites", self.filter_catalog, "star", GOLD, "flat")
        self.favorites.setCheckable(True)
        row.addWidget(self.favorites)
        self.search = search_field("search")
        self.search.textChanged.connect(self.filter_catalog)
        self.cat_col.addWidget(self.search)
        self.category_box = QWidget()
        buttons = box(self.category_box, spacing=1)
        self.cat_col.addWidget(self.category_box)
        self.categories = {}
        for key in FILTERS:
            w = CategoryButton(key)
            w.clicked.connect(lambda _, k=key: self.set_category(k))
            self.categories[key] = w
            buttons.addWidget(w, 12 if key in ("consumable", "accessory") else 10)
        self.catalog = ItemTable(self, False)
        self.catalog.setTabKeyNavigation(False)
        self.catalog.activated_rows.connect(lambda: self.activate_table(self.catalog))
        self.catalog.doubleClicked.connect(self.focus_quantity)
        self.cat_col.addWidget(self.catalog, 1)

    def _detail_layout(self):
        self.detail_col = box(self.card, vertical=True, margins=16, spacing=9)
        row = box(spacing=12)
        self.detail_col.addLayout(row)
        self.detail_head = row
        self.portrait = label("", "portrait", CENTER)
        row.addWidget(self.portrait)
        texts = box(vertical=True, spacing=2)
        row.addLayout(texts, 1)
        self.item_name = CardLabel("itemName", wrap=True)
        texts.addWidget(self.item_name, 1)
        self.item_category = CardLabel("muted")
        texts.addWidget(self.item_category)
        self.star = button("favoriteItem", self.toggle_star, "star", GOLD, "flat")
        row.addWidget(self.star, 0, Qt.AlignmentFlag.AlignTop)
        self.description = QPlainTextEdit()
        self.description.setReadOnly(True)
        self.description.setTabChangesFocus(True)
        self.description.setObjectName("description")
        self.description.setSizePolicy(IGNORE, IGNORE)
        self.detail_col.addWidget(self.description, 6)
        self.fields = {}
        for key in ("ID", "limit", "inbag", "qty"):
            if key != "ID":
                self.detail_col.addWidget(divider())
            row = box(margins=(4, 0, 4, 0))
            self.detail_col.addLayout(row)
            field = label(key, shrink=True)
            row.addWidget(field, 1)
            if key == "qty":
                self.quantity = QuantityInput()
                self.quantity.setRange(1, 99)
                self.quantity.setObjectName("quantity")
                self.quantity.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.quantity.setKeyboardTracking(False)
                self.quantity.lineEdit().returnPressed.connect(self.apply_selection)
                self.quantity.valueChanged.connect(self.quantity_changed)
                self.quantity.lineEdit().textEdited.connect(self.quantity_typed)
                value = self.quantity
            else:
                value = label("", "subheading", RIGHT)
            row.addWidget(value)
            self.fields[key] = (field, value)
        self.detail_col.addStretch(1)
        self.apply_btn = button("apply", self.apply_selection, "add", role="primary")
        self.delete_btn = button("deleteSelected", self.remove_active, "remove")
        self.detail_col.addWidget(self.apply_btn)
        self.detail_col.addWidget(self.delete_btn)

    def _bottom_layout(self):
        self.bottom_row = box(self.bottom, margins=(16, 0, 16, 0), spacing=12)
        self.undo = button("undo", self.undo_edit, "undo", role="square")
        self.redo = button("redo", self.redo_edit, "redo", role="square")
        self.changes = button("changes", self.show_changes, role="changes")
        self.reset = button("reset", self.reset_edits, "reset")
        self.backup = button("backup", self.backup_file, "backup")
        self.save = button("save", self.save_dialog, "save", "#152338", "save")
        for w in (self.undo, self.redo, self.changes, None, self.reset, self.backup, self.save):
            if w is None:
                self.bottom_row.addStretch(1)
            else:
                self.bottom_row.addWidget(w)

    def fit_window(self):
        w, h = self.width(), self.height()
        compact = w < 1210
        self.slim = w < 980
        tiny = h < 570
        scale = 0.84 if w < 1330 or h < 680 else 0.92 if w < 1530 or h < 815 else 1.0
        self.narrow_nav = w < 1660
        tight = h < (870 if scale == 1 else 800)
        key = compact, scale, h < 750, self.narrow_nav, tight, self.slim, tiny
        self.banner.setFixedHeight(round(min(w * 0.099, h * (0.14 if tiny else 0.186), 205)))
        self.nav.setFixedWidth(52 if self.slim else 60 if compact else min(272, round(w * 0.147)))
        if getattr(self, "_size_key", None) == key:
            return
        self._size_key = key
        self.compact = compact
        self.scale = scale
        small = h < 750
        self.setStyleSheet(stylesheet(scale))
        self.top.setFixedHeight(68 if tiny else 81 if small else round(117 * scale))
        if tiny:
            self.top_row.setContentsMargins(15, 3, 14, 3)
        else:
            self.top_row.setContentsMargins(
                15 if small else 24, 5 if small else 8, 14, 6 if small else 14
            )
        self.top_row.setSpacing(10 if compact else 16)
        self.slot_row.setContentsMargins(9, 2 if small else 4, 12, 2 if small else 4)
        self.slot_row.setSpacing(6 if self.slim else 12)
        # Reserve enough room for both "the 3rd" and a three-digit autosave number.
        info_share = 61 if scale == 1 else 57 if compact else 50
        self.slot_row.setStretch(1, info_share)
        self.slot_row.setStretch(2, 100 - info_share)
        self.bottom.setFixedHeight(45 if tiny else 53 if small else round(72 * scale))
        self.bottom_row.setSpacing(6 if small or compact else 12)
        self.status.setFixedHeight(25 if tiny else 30 if small else round(42 * scale))
        self.thumbnail.setFixedWidth(61 if small else int(98 * scale))
        self.category_box.setFixedHeight(40 if small else round(54 * scale))
        self.detail_head.setSpacing(5 if compact else 9)
        self.item_name.setMinimumHeight(32 if tiny else 48 if small else 0)
        portrait = 43 if tiny else 61 if small else round(91 * scale)
        self.portrait.setFixedSize(portrait, portrait)
        self.quantity.setFixedSize(round(114 * scale), round(38 * scale))
        self.description.setMinimumHeight(36 if small else 56)
        self.description.setMaximumHeight(150)
        for col in (self.inv_col, self.cat_col):
            col.setContentsMargins(*((8, 6, 8, 7) if small or compact else (14, 10, 12, 11)))
            col.setSpacing(5 if small else 8)
        self.detail_col.setContentsMargins(
            *([8 if tiny or self.slim else 10 if tight or compact else 16] * 4)
        )
        self.detail_col.setSpacing(1 if tiny else 2 if small else 4 if tight else 7)
        self.item_toolbar.setSpacing(2 if self.slim else 7)
        for b in self.navigation.values():
            b.setFixedHeight(round(60 * scale))
            b.setIconSize(QSize(round(25 * scale), round(25 * scale)))
        for b in (self.inv_lens, self.favorites, self.star):
            b.setFixedSize(round(31 * scale), round(30 * scale))
        for b in (self.add, self.edit, self.remove, self.search, self.inv_search):
            b.setFixedHeight(round(34 * scale))
            if hasattr(b, "setIconSize"):
                b.setIconSize(QSize(round(18 * scale), round(18 * scale)))
        for b in (
            self.undo,
            self.redo,
            self.changes,
            self.reset,
            self.backup,
            self.save,
            self.apply_btn,
            self.delete_btn,
        ):
            b.setFixedHeight(30 if tiny else round(41 * scale))
            side = round(22 * scale)
            b.setIconSize(QSize(side, side))
        self.undo.setFixedWidth(round(45 * scale))
        self.redo.setFixedWidth(round(45 * scale))
        self.save.setMinimumWidth(round(175 * scale))
        for table in (self.inventory, self.catalog):
            # ScrollPerPixel uses a uniform row height. Preserve the viewport
            # even if the selected item has been scrolled out of view.
            bar = table.verticalScrollBar()
            old_height = table.verticalHeader().defaultSectionSize()
            position = bar.value()
            table.set_scale(scale)
            height = table.verticalHeader().defaultSectionSize()
            if old_height > 0 and old_height != height:
                bar.setValue(round(position * height / old_height))
        self.retranslate()
        self.refresh_slot()
        self.refresh_card(preserve=True)
