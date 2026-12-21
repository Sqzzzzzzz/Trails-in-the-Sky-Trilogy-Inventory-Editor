"""Main window and editor interactions. No raw file offsets in the Qt layer."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QSignalBlocker, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import QCheckBox, QFileDialog, QMainWindow, QMenu, QWidget

from . import GAMES, TITLE, VERSION, discovery
from .backend import EditorCore
from .catalog import ASSETS
from .descriptions import card_text
from .dialogs import Dialog, ask, review, slot_picker
from .documents import show_documents
from .hud import BLUE, CENTER, GOLD, GREEN, box, button, icon, label
from .i18n import TEXT, Text
from .layout import MainLayout
from .names import item_name, name_tip, normalize, search_label, searchable_names
from .resources import load_resources
from .storage import Preferences, check_profile_path
from .updates import UpdateController


class MainWindow(QMainWindow, MainLayout):
    def __init__(self, prefs: Preferences | None = None, *, autoload=True):
        super().__init__()
        self.prefs = prefs or Preferences()
        self.updates = UpdateController(self)
        self.t = Text(self.prefs.language)
        self.core = EditorCore(self.prefs.game, self.prefs.root)
        self._detect_resources()
        self.setWindowTitle(TITLE)
        self.setWindowIcon(QIcon(str(ASSETS / "app.ico")))
        self.setAcceptDrops(True)
        self.category = "all"
        self.pending = False
        self.card_ids = frozenset()
        self._switching_selection = False
        self.modified = None
        self.frame_image = None
        self._building = True
        self.make_ui()
        # A dropped slot belongs to the window even over an editable text field.
        for field in (self.search, self.inv_search, self.description, self.description.viewport()):
            field.setAcceptDrops(False)
        self.active = self.catalog
        self.shortcuts = []
        for shortcut, callback in (
            ("Ctrl+O", self.open_dialog),
            ("Ctrl+F", self.go_search),
            ("Ctrl+Z", self.undo_edit),
            ("Ctrl+Y", self.redo_edit),
            ("Ctrl+Shift+Z", self.redo_edit),
            ("Ctrl+S", self.save_dialog),
            ("Ctrl+Shift+S", self.save_copy),
            ("F1", self.about),
            ("Ctrl+B", self.backup_file),
            ("Ctrl+L", self.find_saves),
        ):
            self.shortcuts.append(QShortcut(QKeySequence(shortcut), self, callback))
        available = self.screen().availableGeometry()
        self.setMinimumSize(900, 464)
        self.resize(min(1672, available.width() - 30), min(909, available.height() - 57))
        self.fit_window()
        self._building = False
        self._init_game(autoload)
        # Arrow keys and Enter should address the item shown in the card on startup.
        self.active.setFocus()
        if self.prefs.warning:
            self.status_message(self.t("prefs_unreadable") + "  ·  " + self.prefs.warning, GOLD)
        QTimer.singleShot(0, self, self._show_first_selection)

    def _show_first_selection(self):
        # Qt initializes the viewport's scroll range after the first show.
        for table in (self.inventory, self.catalog):
            if table.currentIndex().isValid():
                table.scrollTo(table.currentIndex(), table.ScrollHint.PositionAtTop)

    @property
    def stars(self):
        return self.prefs.favorites[self.core.game]

    @property
    def folder(self):
        path = self.prefs.folders.get(self.core.game)
        return Path(path) if path else None

    @property
    def game_icons(self):
        return self.resources.icons

    def _detect_resources(self):
        manual = self.prefs.game_folders.get(self.core.game)
        self._bind_resources(
            load_resources(self.core.game, self.prefs.root, Path(manual) if manual else None)
        )

    def _bind_resources(self, resources):
        self.core.catalog = resources.catalog()
        self.resources = resources
        self._search_keys = {i: self.search_key(row) for i, row in self.core.catalog.items()}

    def _refresh_resources(self, resources):
        self._bind_resources(resources)
        # A query for a patched name may stop matching when switching installations.
        # Keep a pending quantity attached to exactly the selected IDs.
        in_bag = self.active is self.inventory
        if self.pending and not self.card_ids.issubset(self.matching(in_bag)):
            field = self.inv_search if in_bag else self.search
            with QSignalBlocker(field):
                field.clear()
        self.reload_tables(reveal=True, allow_fallback=False)
        self.sync_selection()
        self.refresh_card(preserve=True)
        self.status_default()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_building") and not self._building:
            self.fit_window()

    def event(self, event):
        handled = super().event(event)
        if (
            event.type() == QEvent.Type.DevicePixelRatioChange
            and not getattr(self, "_building", True)
            and len(self.card_ids) == 1
        ):
            self._show_portrait(self.core.item(next(iter(self.card_ids))))
        return handled

    def _show_portrait(self, row):
        size = max(36, self.portrait.width() - 17)
        self.portrait.setPixmap(self.game_icons.portrait(row, size, self.portrait.devicePixelRatioF()))

    def status_message(self, message, color=GREEN):
        self.status_text.setText(message)
        self.status_text.setToolTip(message)
        self.status_icon.setPixmap(icon("ok" if color == GREEN else "about", color).pixmap(21, 21))

    def status_default(self):
        if self._invalid_quantity():
            self.status_message(self.t("quantity_range", limit=self.quantity.limit), GOLD)
        elif self.pending:
            self.status_message(self.t("pending"), GOLD)
        elif self.core.dirty:
            self.status_message(self.t("edited"), GOLD)
        elif self.core.source:
            self.status_message(f"{self.t('ready')}   ·   Trails in the Sky {GAMES[self.core.game]}")
        else:
            self.status_message(self.t("hint_open"), BLUE)

    def preferences_changed(self):
        self.prefs.save()
        if self.prefs.warning:
            self.status_message(self.t("prefs_error") + "  ·  " + self.prefs.warning, GOLD)

    def show_error(self, exc):
        if isinstance(exc, FileExistsError):
            text = self.t("exists")
        elif hasattr(exc, "code"):
            text = self.t(exc.code)
        else:
            text = str(exc)
        self.status_message(text, GOLD)
        ask(self, self.t("error"), text, "close")

    def retranslate(self):
        t = self.t
        self.banner.set_title(self.core.game, t("inventory_editor"))
        for key, w in self.navigation.items():
            short = self.narrow_nav and key in ("open", "find")
            w.setText("" if self.compact else "  " + t(key + "_short" if short else key))
            w.setToolTip(t(key))
            w.setAccessibleName(t(key))
        for key, w in self.banner.buttons.items():
            w.setChecked(key == t.language)
        for key, w in self.games.items():
            w.setChecked(key == self.core.game)
        self.game_caption.setText(t("game"))
        self.slot_caption.setText(t("loaded"))
        self.search.setPlaceholderText(t("search"))
        self.inv_search.setPlaceholderText(t("search_inv"))
        self.search.setAccessibleName(t("search"))
        self.inv_search.setAccessibleName(t("search_inv"))
        for key, w in self.categories.items():
            w.setText(t(key))
            if key != "other":
                w.setToolTip(t(key))
        self._filters()
        for key, (w, _) in self.fields.items():
            w.setText(t(key) if key != "ID" else "ID")
        for w, key in (
            (self.add, "add"),
            (self.edit, "edit"),
            (self.remove, "remove"),
            (self.save, "save"),
            (self.reset, "reset_short" if self.scale < 0.9 else "reset"),
            (self.backup, "backup_short" if self.scale < 0.9 else "backup"),
        ):
            w.setText(" " + t(key))
        for w, key in (
            (self.banner.settings, "settings"),
            (self.banner.about, "about"),
            (self.undo, "undo"),
            (self.redo, "redo"),
            (self.inv_lens, "search_inv"),
            (self.backup, "backup_tip"),
            (self.favorites, "stars"),
            (self.quantity, "qty"),
            (self.add, "add_hint"),
            (self.inventory, "multi_hint"),
            (self.catalog, "multi_hint"),
        ):
            w.setToolTip(t(key))
            w.setAccessibleName(t(key))
        self.refresh_actions()
        self.status_default()

    def set_language(self, code):
        self.prefs.language = self.t.language = code
        self.retranslate()
        self.reload_tables(reveal=True, allow_fallback=False)
        self.refresh_slot()
        self.refresh_card(preserve=True)
        self.preferences_changed()

    def _init_game(self, autoload=True):
        self.category = "all"
        self.favorites.setChecked(False)
        for edit in (self.inv_search, self.search):
            with QSignalBlocker(edit):
                edit.clear()
        if autoload and self.prefs.autoload:
            for candidate in discovery.discover(self.core.game, self.folder):
                try:
                    self.core.open_file(candidate.path)
                except (OSError, ValueError):
                    continue
                break
        self._loaded()

    def _loaded(self):
        self.pending = False
        core = self.core
        self.modified = None
        self.frame_image = None
        if core.source:
            try:
                self.modified = datetime.fromtimestamp(core.source.stat().st_mtime)
            except (OSError, OverflowError, ValueError):
                pass
            self.frame_image = discovery.preview(core.game, core.original)
        self.active = self.catalog
        self.retranslate()
        self.refresh_slot()
        # Prefer the game's first healing item in the detail card.
        first = (
            501
            if 501 in core.items or not core.items
            else next((i for i in core.items if i in self.core.editable_ids), next(iter(core.items)))
        )
        if first not in self.core.editable_ids:
            self.active = self.inventory
        self.reload_tables([first], [first], reveal=True)
        self.refresh_card()
        self.status_default()

    def switch_game(self, game):
        if game == self.core.game or not self.confirm_discard():
            self.retranslate()
            return
        try:
            core = EditorCore(game, self.prefs.root)
            # Keep the current slot open if a required resource is missing in a source checkout.
            self.banner.set_title(game, self.t("inventory_editor"))
        except (OSError, ValueError) as exc:
            self.retranslate()
            self.show_error(exc)
            return
        self.core = core
        self._detect_resources()
        self.prefs.game = game
        self._init_game()
        self.preferences_changed()

    def refresh_slot(self):
        t, core = self.t, self.core
        path = core.source
        self.thumbnail.clear()
        self.slot_tick.clear()
        self.slot_box.setToolTip(str(path) if path else t("hint_open"))
        self.date.setVisible(bool(path))
        self.filename.setVisible(bool(path))
        self.thumbnail.setVisible(bool(path))
        self.slot_tick.setVisible(bool(path))
        self.slot_row.setStretch(2, 100 - self.slot_row.stretch(1) if path else 0)
        if not path:
            self.slot_title.setText(t("empty"))
            self.playtime.setText(t("hint_open"))
            return
        match = re.fullmatch(r"(SVDAT|Auto)(\d+)", path.stem, re.IGNORECASE)
        game = GAMES[core.game]
        slot = game
        if match:
            name = t("slot" if match.group(1).lower() == "svdat" else "auto")
            if self.scale < 1 and match.group(1).lower() == "auto":
                name = t("auto_short")
            slot += f"  –  {name} {int(match.group(2)):02d}"
        self.slot_title.setText(slot)
        self.playtime.setText(f"{t('time')} {discovery.playtime(core.game, core.original)}")
        self.date.setText(self.modified.strftime("%Y-%m-%d  %H:%M") if self.modified else "")
        self.filename.setText(path.name)
        self.slot_tick.setPixmap(icon("check", GREEN).pixmap(25, 25))
        if self.frame_image is not None:
            pix = QPixmap.fromImage(self.frame_image)
            self.thumbnail.setPixmap(
                pix.scaledToHeight(
                    40 if self.height() < 750 else round(60 * self.scale),
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self.thumbnail.setPixmap(icon("clock", GOLD).pixmap(30, 30))

    def go_search(self):
        self.search.setFocus()
        self.search.selectAll()

    def go_inventory(self):
        self.navigation["inventory"].setChecked(True)
        self.inventory.setFocus()
        self.activate_table(self.inventory)

    def toggle_inventory_search(self):
        show = self.inv_lens.isChecked()
        self.inv_search.setVisible(show)
        if show:
            self.inv_search.setFocus()
        else:
            self.inv_search.clear()

    def set_category(self, key):
        if key == "other":
            menu = QMenu(self)
            keys = ("food", "material", "key", "other")
            options = {}
            for k in keys:
                if any(
                    row.category == k and (row.limit or self.prefs.show_readonly)
                    for row in self.core.catalog.values()
                ):
                    options[menu.addAction(self.t(k))] = k
            w = self.categories[key]
            choice = menu.exec(w.mapToGlobal(w.rect().bottomLeft()))
            menu.deleteLater()
            if choice is None:
                self._filters()
                return
            key = options[choice]
        self.category = key
        self.filter_catalog()

    def _filters(self):
        for k, w in self.categories.items():
            on = k == self.category or (k == "other" and self.category in ("key", "material", "food"))
            w.setChecked(on)
            if k == "other":
                w.setToolTip(
                    self.t(self.category)
                    if on
                    else " · ".join(self.t(v) for v in ("food", "material", "key", "other"))
                )
        self.favorites.setIcon(icon("star", GOLD, self.favorites.isChecked()))

    @staticmethod
    def search_key(row):
        # A separator prevents false matches across ID, title and category.
        return "\0".join(
            (
                f"{row.id:04}",
                *map(search_label, searchable_names(row)),
                *map(search_label, TEXT[row.category]),
            )
        )

    def matching(self, inventory):
        core = self.core
        ids = core.items if inventory else core.catalog
        text = (self.inv_search if inventory else self.search).text().strip()
        query = normalize(text) or text.casefold()
        stars = self.stars if not inventory and self.favorites.isChecked() else None
        category = self.category
        hide_locked = not self.prefs.show_readonly
        for i in ids:
            if not inventory:
                if hide_locked and i not in core.editable_ids:
                    continue
                if category != "all" and core.catalog[i].category != category:
                    continue
                if stars is not None and i not in stars:
                    continue
            if not query or query in (self._search_keys.get(i) or self.search_key(core.item(i))):
                yield i

    def reload_tables(self, inv_ids=None, cat_ids=None, *, reveal=False, allow_fallback=True):
        self._reload_inventory(inv_ids, reveal, allow_fallback)
        self._reload_catalog(cat_ids, reveal, allow_fallback)
        self.refresh_actions()

    def _reload_inventory(self, inv_ids, reveal, allow_fallback=True):
        if inv_ids is None:
            inv_ids = self.inventory.selected_ids()
        empty = "empty_items" if self.core.source else "hint_open"
        self.inventory.reload(
            self.matching(True),
            inv_ids,
            reveal=reveal,
            fallback=allow_fallback and self.active is self.inventory,
            message=self.t("no_items" if self.core.items else empty),
        )

    def _reload_catalog(self, cat_ids, reveal, allow_fallback=True):
        self._filters()
        if cat_ids is None:
            cat_ids = self.catalog.selected_ids()
        empty = "no_stars" if self.favorites.isChecked() and not self.stars else "no_items"
        if (
            self.favorites.isChecked()
            and not self.prefs.show_readonly
            and self.stars.intersection(self.core.catalog)
            and self.stars.isdisjoint(self.core.editable_ids)
        ):
            empty = "hidden_stars"
        self.catalog.reload(
            self.matching(False),
            cat_ids,
            reveal=reveal,
            fallback=allow_fallback and self.active is self.catalog,
            message=self.t(empty),
        )

    def filter_catalog(self, *_):
        self.active = self.catalog
        self._reload_catalog(list(self.card_ids) if self.pending else [], reveal=True)
        self.activate_table(self.catalog)

    def filter_inventory(self, *_):
        self.active = self.inventory
        self._reload_inventory(list(self.card_ids) if self.pending else [], reveal=True)
        self.activate_table(self.inventory)

    def activate_table(self, table):
        if table.locked or self._switching_selection:
            return
        self.active = table
        if self.pending and self.card_ids != set(table.selected_ids()):
            self._switching_selection = True
            try:
                self._resolve_selection()
            finally:
                self._switching_selection = False
        self.sync_selection()
        self.refresh_card(preserve=True)
        self.status_default()

    def _resolve_selection(self):
        # A draft always belongs to the exact original selection, even if a filter
        # or a click has already moved the current index before this signal.
        if self._invalid_quantity():
            choice = ask(self, self.t("qty"), self.t("discard_invalid"), "cancel", "discard")
            if choice == "discard":
                self.pending = False
            else:
                self._restore_selection()
            return
        self.quantity.interpretText()
        if not self.pending:
            return
        value = self.quantity.value()
        choice = ask(
            self,
            self.t("qty"),
            self.t("draft_prompt", n=value, name=self.item_name.text()),
            "cancel",
            "discard",
            "apply",
        )
        if choice == "apply":
            try:
                self.core.change({i: value for i in self.card_order if self.core.limits.get(i)})
                self.pending = False
                self.reload_tables()
                return
            except (OSError, ValueError) as exc:
                self.show_error(exc)
        if choice == "discard":
            self.pending = False
            return
        self._restore_selection()

    def _restore_selection(self):
        self.active = self.card_table
        if not self.card_ids.issubset(self.active.rows.ids):
            if self.active is self.catalog:
                self.category = "all"
                self.favorites.setChecked(False)
            edit = self.search if self.active is self.catalog else self.inv_search
            with QSignalBlocker(edit):
                edit.clear()
        self.reload_tables(self.card_order, self.card_order, reveal=True)

    def sync_selection(self):
        table = self.active
        ids = table.selected_ids()
        other = self.catalog if table is self.inventory else self.inventory
        other.locked = True
        other.select_ids(ids if len(ids) == 1 else [], reveal=True)
        other.locked = False

    def refresh_actions(self):
        core, t = self.core, self.t
        loaded = core.source is not None
        dirty = core.dirty
        self.setWindowTitle(("* " if dirty or self.pending else "") + TITLE)
        count = len(core.items)
        inv_title = t("inventory" if self.slim else "inv_title")
        self.inv_title.setText(
            f"{inv_title} ({count} / {core.adapter.capacity})" if loaded else inv_title
        )
        n = len(self.catalog.rows.ids)
        total = len(core.catalog) if self.prefs.show_readonly else len(self.core.editable_ids)
        hidden = len(core.catalog) - total
        self.cat_title.setText(f"{t('cat_title')}  ({n if n == total else f'{n} / {total}'})")
        self.cat_title.setToolTip(t("catalog_tip", n=hidden) if hidden else "")
        self.changes.setText(f"{t('changes')}   {len(core.changes)}")
        self.changes.setEnabled(dirty)
        self.undo.setEnabled(bool(core.undo_stack) or self.pending)
        self.redo.setEnabled(bool(core.redo_stack) and not self.pending)
        self.reset.setEnabled(dirty or self.pending)
        self.backup.setEnabled(loaded)
        invalid = self._invalid_quantity()
        self.save.setEnabled(loaded and (dirty or self.pending) and not invalid)
        self.apply_btn.setEnabled(self.quantity.isEnabled() and not invalid)
        self.add.setEnabled(loaded)
        selected = any(core.limits.get(i) for i in self.inventory.selected_ids())
        self.edit.setEnabled(selected)
        self.remove.setEnabled(selected)
        self.status_context.setText(
            "Ctrl + Shift + S    ·    " + t("save_as").rstrip("…") if loaded else ""
        )

    def editable(self):
        return [i for i in self.active.selected_ids() if self.core.limits.get(i)]

    def refresh_card(self, *, preserve=False):
        ids = self.active.selected_ids()
        # Hiding read-only rows may shorten a batch, but must never redirect a draft.
        preserve = (
            preserve
            and self.card_ids & self.core.editable_ids == self.core.editable_ids.intersection(ids)
        )
        self.card_table = self.active
        self.card_ids = frozenset(ids)
        self.card_order = tuple(ids)
        t, core = self.t, self.core
        editable = self.editable()
        many = len(ids) > 1
        limit = min((core.limits[i] for i in editable), default=0)
        in_bag = [i for i in editable if i in core.items]
        self.star.setEnabled(bool(ids))
        starred = bool(ids) and self.stars.issuperset(ids)
        self.star.setIcon(icon("star", GOLD, starred))
        self.star.setAccessibleName(t("unstar" if starred else "star"))
        self.star.setToolTip(self.star.accessibleName())
        self.description.setToolTip("")
        self.portrait.clear()
        self.portrait.setToolTip("")
        if many:
            self.item_name.setText(t("selected", n=len(ids)))
            count = len(ids) - len(editable)
            self.item_category.setText(t("skipped", n=count) if count else t("batch"))
            self.description.setPlainText(t("set_all") if limit else t("blocked"))
            self.portrait.setPixmap(icon("catalog", GOLD, True).pixmap(40, 40))
            ident = "—"
            have = f"{len(in_bag)} / {len(editable)}"
            # With one writable row, showing/hiding its locked neighbours must
            # keep both the draft and the quantity against which it is compared.
            value = core.items.get(editable[0], 1) if len(editable) == 1 else 1
            self.apply_btn.setText("  " + t("apply_n", n=len(editable)))
            self.delete_btn.setText("  " + t("remove_n", n=len(in_bag)))
        elif ids:
            row = core.item(ids[0])
            self.item_name.setText(item_name(row, t.language))
            self.item_category.setText(t(row.category) if row.limit else t("readonly"))
            self.description.setPlainText(card_text(core.game, row, t))
            self.description.setToolTip(row.installed.description if row.installed else row.description)
            self._show_portrait(row)
            self.portrait.setToolTip(
                t("original_icons" if self.game_icons.folder and row.icon >= 0 else "base_icons")
            )
            ident = f"{row.id:04}"
            owned = core.items.get(row.id, 0)
            have = f"×  {owned}" if core.source else "—"
            value = owned or 1
            action = ("edit" if owned else "add") if self.slim else ("set_item" if owned else "add_item")
            self.apply_btn.setText("  " + t(action))
            self.delete_btn.setText("  " + t("remove" if self.slim else "remove_item"))
        else:
            self.item_name.setText(t("pick"))
            self.item_category.clear()
            self.description.setPlainText(t("multi_hint"))
            self.portrait.setPixmap(icon("inventory", GOLD).pixmap(32, 32))
            ident = have = "—"
            value = 1
            self.apply_btn.setText("  " + t("add" if self.slim else "add_item"))
            self.delete_btn.setText("  " + t("remove" if self.slim else "remove_item"))
        self.item_name.setToolTip(
            name_tip(core.item(ids[0]), t.language) if len(ids) == 1 else self.item_name.text()
        )
        self.item_category.setToolTip(self.item_category.text())
        self.fields["ID"][1].setText(ident)
        self.fields["limit"][1].setText(str(limit) if limit else "—")
        self.fields["inbag"][1].setText(have)
        self.apply_btn.setIcon(icon("edit" if in_bag else "add"))
        self.delete_btn.setEnabled(bool(in_bag))
        self.quantity.setEnabled(bool(limit and core.source))
        if not preserve or not self.pending:
            # The displayed default of 1 is not the previous count for a new
            # item or a mixed batch. Explicitly typing 1 is an edit in both.
            counts = {core.items.get(i, 0) for i in editable}
            self.initial_quantity = counts.pop() if len(counts) == 1 else None
            if many and self.initial_quantity and self.initial_quantity <= limit:
                value = self.initial_quantity
            with QSignalBlocker(self.quantity):
                self.quantity.configure(value, limit)
            self.pending = False
        self.refresh_actions()

    def _invalid_quantity(self):
        return self.quantity.isEnabled() and not self.quantity.hasAcceptableInput()

    def quantity_changed(self, value):
        self.pending = value != getattr(self, "initial_quantity", value)
        self.refresh_actions()
        self.status_default()

    def quantity_typed(self, text):
        self.pending = (
            self._invalid_quantity() or self.quantity.valueFromText(text) != self.initial_quantity
        )
        self.refresh_actions()
        self.status_default()

    def focus_quantity(self, *_):
        if self.quantity.isEnabled():
            self.quantity.setFocus()
            self.quantity.selectAll()

    def edit_selection(self, *_):
        self.activate_table(self.inventory)
        self.focus_quantity()

    def add_from_catalog(self):
        if self.active is self.catalog and self.editable():
            if self.pending:
                self.apply_selection()
                return
            self.focus_quantity()
        else:
            self.go_search()

    def _after_edit(self):
        self.pending = False
        if (
            self.active is self.inventory
            and len(self.card_order) == 1
            and self.card_order[0] not in self.core.items
            and self.card_order[0] in self.catalog.rows.ids
        ):
            self.active = self.catalog
            self.catalog.locked = True
            self.catalog.select_ids(self.card_order, reveal=True)
            self.catalog.locked = False
        # A deleted batch or a filtered-out item has no natural successor.
        # A second click must never act on an unrelated stack.
        self.reload_tables(allow_fallback=False)
        self.sync_selection()
        self.refresh_card()
        self.status_default()

    def _change(self, updates):
        if not updates or not self.core.source:
            return False
        try:
            self.core.change(updates)
        except (OSError, ValueError) as exc:
            self.show_error(exc)
            return False
        self._after_edit()
        return True

    def apply_selection(self):
        if not self.apply_btn.isEnabled() or self._invalid_quantity():
            return False
        if self.card_ids != set(self.active.selected_ids()):
            return False
        self.quantity.interpretText()
        ids = self.editable()
        qty = self.quantity.value()
        if len(ids) == 1 and self.core.items.get(ids[0]) == qty:
            self.refresh_card()
            self.status_default()
            self.active.setFocus()
            return True
        applied = self._change({i: qty for i in ids})
        if applied:
            self.active.setFocus()
        return applied

    def remove_active(self):
        self._change({i: 0 for i in self.editable() if i in self.core.items})

    def remove_inventory(self):
        if not self.remove.isEnabled():
            return
        self.active = self.inventory
        self.remove_active()

    def undo_edit(self):
        if not self.pending:
            self.core.undo()
        self._after_edit()

    def redo_edit(self):
        if self.pending:
            return
        self.core.redo()
        self._after_edit()

    def reset_edits(self):
        self.core.reset()
        self._after_edit()

    def toggle_star(self):
        selected = self.active.selected_ids()
        if self.stars.issuperset(selected):
            self.stars.difference_update(selected)
        else:
            self.stars.update(selected)
        self.reload_tables()
        self.activate_table(self.active)
        self.preferences_changed()

    def confirm_discard(self):
        if self.core.dirty or self.pending:
            return ask(self, self.t("dirty"), self.t("discard_prompt"), "cancel", "discard") == "discard"
        return True

    def confirm_quantity(self):
        if self._invalid_quantity():
            self.status_default()
            self.focus_quantity()
            return False
        if self.pending:
            response = ask(self, self.t("qty"), self.t("pending"), "cancel", "apply")
            if response != "apply" or not self.apply_selection():
                return False
        return True

    def open_path(self, path: Path):
        if not self.confirm_discard():
            return False
        try:
            self.core.open_file(Path(path))
        except (OSError, ValueError) as exc:
            self.show_error(exc)
            return False
        self.prefs.folders[self.core.game] = str(self.core.source.parent)
        with QSignalBlocker(self.inv_search), QSignalBlocker(self.search):
            self.inv_search.clear()
            self.search.clear()
        self.category = "all"
        self.favorites.setChecked(False)
        self._loaded()
        self.preferences_changed()
        return True

    def choose_file(self, title):
        folder = self.core.source.parent if self.core.source else self.folder
        return QFileDialog.getOpenFileName(self, self.t(title), str(folder or ""), self.t("sav_filter"))[
            0
        ]

    def open_dialog(self):
        if path := self.choose_file("open"):
            self.open_path(Path(path))

    def find_saves(self):
        candidates = discovery.discover(self.core.game, self.folder)
        if not candidates:
            if ask(self, self.t("find"), self.t("no_saves"), "cancel", "open") == "open":
                self.open_dialog()
        elif path := slot_picker(self, candidates):
            self.open_path(path)

    def save_dialog(self):
        if not self.core.source or not self.confirm_quantity() or not self.core.dirty:
            return
        action = review(self, self.core.changes, save=True)
        if action == "save_as":
            self.save_copy()
        elif action == "overwrite":
            try:
                backup = self.core.overwrite_with_backup()
            except (OSError, ValueError) as exc:
                self.show_error(exc)
                return
            self._after_edit()
            try:
                self.modified = datetime.fromtimestamp(self.core.source.stat().st_mtime)
            except (OSError, ValueError, OverflowError):
                self.modified = None
            self.refresh_slot()
            self.status_message(f"{self.t('saved')}   ·   {backup}")

    def save_copy(self):
        if not self.core.source or not self.confirm_quantity():
            return
        suggested = discovery.free_slot(self.core.game, self.core.source)
        try:
            suggested.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            suggested = self.core.source.parent / suggested.name
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.t("save_as"),
            str(suggested),
            "SAV (*.SAV)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if path:
            try:
                dest = self.core.save_copy(Path(path))
                self.status_message(f"{self.t('copy_saved')}  {dest}")
            except (OSError, ValueError) as exc:
                self.show_error(exc)

    def backup_file(self):
        if self.core.source:
            try:
                self.status_message(f"{self.t('backed')}  ·  {self.core.backup()}")
            except (OSError, ValueError) as exc:
                self.show_error(exc)

    def show_changes(self):
        if self.core.changes:
            review(self, self.core.changes)

    def compare(self):
        if path := self.choose_file("compare"):
            try:
                changes = self.core.compare(Path(path))
                if changes:
                    review(self, changes, compare_to=path)
                else:
                    self.status_message(self.t("same"))
            except (OSError, ValueError) as exc:
                self.show_error(exc)

    def export(self):
        dest, _ = QFileDialog.getSaveFileName(
            self,
            self.t("export"),
            self.core.source.stem + ".csv",
            "CSV (*.csv)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if dest:
            try:
                result = self.core.export_csv(Path(dest), language=self.t.language)
                self.status_message(f"{self.t('exported')}  ·  {result}")
            except (OSError, ValueError) as exc:
                self.show_error(exc)

    @staticmethod
    def _show_directory(widget, path, width, prefix=""):
        widget.ensurePolished()
        widget.setWordWrap(False)
        widget.setToolTip(str(path))
        widget.setAccessibleName(str(path))
        widget.setText(
            widget.fontMetrics().elidedText(prefix + str(path), Qt.TextElideMode.ElideMiddle, width)
        )

    def settings(self):
        dlg = Dialog(self, self.t("settings"), width=560)
        dlg.content.setSpacing(7 if self.height() < 570 else 11)
        auto = dlg.append(QCheckBox(self.t("autoload")))
        auto.setObjectName("autoload")
        auto.setChecked(self.prefs.autoload)
        readonly = dlg.append(QCheckBox(self.t("show_readonly")))
        readonly.setObjectName("showReadonly")
        readonly.setChecked(self.prefs.show_readonly)
        readonly.setToolTip(self.t("readonly_tip"))
        readonly.setAccessibleDescription(self.t("readonly_tip"))
        source = self.t("local_data" if self.resources.folder else "editor_data")
        graphics = button(
            "itemIcons",
            kind="catalog",
            color=GOLD,
            text=f"  {self.t('item_icons')}   ·   {GAMES[self.core.game]}   ·   {source}",
        )
        graphics.setMinimumHeight(36)
        graphics.clicked.connect(lambda: dlg.done(6))
        dlg.append(graphics)
        dlg.message(self.t("tools"), "subheading")
        for key in ("save_as", "compare", "export", "backups"):
            w = button(key, text=self.t(key))
            w.setMinimumHeight(36)
            w.setEnabled(key == "backups" or self.core.source is not None)
            w.clicked.connect(
                lambda _, k=key: dlg.done(("save_as", "compare", "export", "backups").index(k) + 2)
            )
            dlg.append(w)
        destination = dlg.message("", "muted")
        destination.setObjectName("backupPath")
        self._show_directory(destination, self.core.backup_dir, 510)
        updates = button(
            "updates", lambda: dlg.done(7), role="primary", text=f"{self.t('updates')}   ·   {VERSION}"
        )
        updates.setMinimumHeight(36)
        dlg.actions.insertWidget(0, updates)
        dlg.action("close")
        result = dlg.exec()
        self.prefs.autoload = auto.isChecked()
        if self.prefs.show_readonly != readonly.isChecked():
            self.prefs.show_readonly = readonly.isChecked()
            # Revealing the first match of an empty search is useful. Hiding
            # the selected row must never turn another item into the target.
            reveal_first = self.active is self.catalog and not self.catalog.rows.ids
            self.reload_tables(reveal=True, allow_fallback=reveal_first)
            self.sync_selection()
            self.refresh_card(preserve=True)
            self.status_default()
        self.preferences_changed()
        if result == 5:
            try:
                check_profile_path(self.prefs.root, self.core.backup_dir)
                self.core.backup_dir.mkdir(parents=True, exist_ok=True)
                if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.core.backup_dir))):
                    raise OSError(str(self.core.backup_dir))
            except (OSError, ValueError) as exc:
                self.show_error(exc)
        elif result in (2, 3, 4):
            (self.save_copy, self.compare, self.export)[result - 2]()
        elif result == 6:
            self.icon_settings()
        elif result == 7:
            self.updates.check()

    def icon_settings(self):
        t, game = self.t, self.core.game
        dlg = Dialog(self, f"{t('item_icons')}   ·   {GAMES[game]}", width=590)
        dlg.setObjectName("iconSettings")
        dlg.content.setSpacing(10)
        dlg.message(t("icon_hint"), "muted")
        samples = dlg.append(QWidget())
        strip = box(samples, spacing=12)
        strip.addStretch()
        previews = []
        for category in ("consumable", "weapon", "armor", "accessory", "quartz", "book"):
            row = next(
                (r for r in self.core.catalog.values() if r.category == category and r.limit), None
            )
            if row:
                preview = label("", "portrait", CENTER)
                preview.setFixedSize(66, 66)
                strip.addWidget(preview)
                previews.append((row.id, preview))
        strip.addStretch()
        texts = dlg.message("", "subheading")
        texts.setObjectName("textSource")
        source = dlg.message("", "subheading")
        source.setObjectName("iconSource")
        folder = dlg.message("", "muted")
        folder.setMaximumWidth(540)
        folder.setObjectName("iconPath")
        notice = dlg.message("", "warning")
        notice.setObjectName("iconNotice")

        def display(updated=False):
            images = self.game_icons
            data = self.resources.text
            for item_id, sample in previews:
                row = self.core.item(item_id)
                sample.setToolTip(name_tip(row, t.language))
                sample.setPixmap(images.portrait(row, 53, sample.devicePixelRatioF()))
            if data:
                texts.setText(t("texts_found", n=len(data.rows), lang=data.language.upper()))
            else:
                texts.setText(t("texts_base"))
            if images.folder:
                count = len({r.icon for r in self.core.catalog.values()})
                source.setText(t("icon_found", n=count))
            else:
                source.setText(t("base_icons"))
            if self.resources.folder:
                prefix = f"{t('icon_updated')}   ·   " if updated else ""
                self._show_directory(folder, self.resources.folder, 530, prefix)
            else:
                folder.setToolTip("")
                folder.setAccessibleName("")
                folder.setText(t("icon_error" if images.invalid else "icon_missing"))
            refresh.setEnabled(self.resources.folder is not None)
            notice.hide()
            dlg.adjustSize()

        def load(action):
            manual = self.resources.folder
            if action == "icon_folder":
                selected = QFileDialog.getExistingDirectory(dlg, t("icon_folder"), str(manual or ""))
                if not selected:
                    return
                manual = Path(selected)
            try:
                new = load_resources(
                    game,
                    self.prefs.root,
                    None if action == "icon_auto" else manual,
                    refresh=True,
                    strict=action != "icon_auto",
                )
            except (OSError, ValueError):
                notice.setText(t("icon_error"))
                notice.show()
                dlg.adjustSize()
                return
            if action == "icon_auto" and not new.folder and self.resources.folder:
                notice.setText(t("icon_not_found"))
                notice.show()
                dlg.adjustSize()
                return
            if action == "icon_folder":
                self.prefs.game_folders[game] = str(new.folder)
            elif action == "icon_auto":
                self.prefs.game_folders.pop(game, None)
            self._refresh_resources(new)
            self.preferences_changed()
            display(updated=True)

        for action in ("icon_folder", "icon_auto", "icon_refresh"):
            btn = button(
                action,
                lambda _, key=action: load(key),
                text=t(action),
                role="primary" if action == "icon_folder" else "normal",
            )
            btn.setMinimumHeight(36)
            dlg.actions.addWidget(btn)
            if action == "icon_refresh":
                refresh = btn
        dlg.action("close")
        display()
        dlg.exec()

    def about(self):
        if ask(self, TITLE + "   ·   " + VERSION, self.t("about_body"), "close", "help") == "help":
            show_documents(self)

    def _accept_slot_drop(self, event, *, opening=False):
        # A MoveAction tells a drag source it can remove the original file.
        # This editor only opens the file in place, even when Shift is held.
        event.ignore()
        if not event.possibleActions() & Qt.DropAction.CopyAction:
            return
        urls = event.mimeData().urls()
        if len(urls) != 1 or not urls[0].isLocalFile():
            return
        path = Path(urls[0].toLocalFile())
        if path.suffix.lower() not in (".sav", ".bak"):
            return
        if not opening or self.open_path(path):
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()

    def dragEnterEvent(self, event):
        self._accept_slot_drop(event)

    def dragMoveEvent(self, event):
        self._accept_slot_drop(event)

    def dropEvent(self, event):
        self._accept_slot_drop(event, opening=True)

    def closeEvent(self, event):
        if self.confirm_discard() and self.updates.allow_close():
            event.accept()
        else:
            event.ignore()
