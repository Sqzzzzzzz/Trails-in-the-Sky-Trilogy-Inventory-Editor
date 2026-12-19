"""The chosen game may supply display strings but never inventory rules."""

import csv
import hashlib
import json
import os
from pathlib import Path

import pytest

from sky_editor import GAMES, catalog
from sky_editor.backend import EditorCore
from sky_editor.catalog import load_catalog
from sky_editor.descriptions import description
from sky_editor.game_icons import GameIcons
from sky_editor.game_text import GameText
from sky_editor.names import item_name, name_tip, searchable_names
from sky_editor.resources import GameResources, load_resources
from tests.test_adapters import sample
from tests.test_game_text import _tables, _write


@pytest.mark.parametrize(
    "fault",
    [
        "wrong-game",
        "missing-row",
        "bad-limit",
        "non-object",
        "missing-key",
        "name",
        "description",
        "root",
    ],
)
def test_damaged_bundled_catalog_never_supplies_editing_rules(tmp_path, monkeypatch, fault):
    source = "fc" if fault == "wrong-game" else "sc"
    rows = json.loads((catalog.ASSETS / "catalog" / f"{source}.json").read_text(encoding="utf-8"))
    if fault == "missing-row":
        rows.pop()
    elif fault == "bad-limit":
        next(row for row in rows if row["id"] == 337)["limit"] = 99
    elif fault == "non-object":
        rows[0] = None
    elif fault == "missing-key":
        del rows[0]["id"]
    elif fault in ("name", "description"):
        rows[0][fault] = None
    elif fault == "root":
        rows = None
    path = tmp_path / "catalog" / "sc.json"
    path.parent.mkdir()
    path.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setattr(catalog, "ASSETS", tmp_path)
    load_catalog.cache_clear()
    try:
        # Both the startup and game-switch UI have a ValueError recovery path.
        with pytest.raises(ValueError):
            EditorCore("sc", tmp_path)
    finally:
        load_catalog.cache_clear()


@pytest.mark.parametrize("game", GAMES)
def test_text_without_graphics_and_recovery_from_invalid_archive(game, monkeypatch, tmp_path):
    common = tmp_path / "steamapps" / "common"
    folder = common / f"Trails in the Sky {GAMES[game]}"
    folder.mkdir(parents=True)
    monkeypatch.setenv("SKY_STEAM_COMMON", str(common))
    profile = tmp_path / "profile"
    assert not load_resources(game, profile).folder
    path = _write(folder, game, _tables(game, (b"Moon Balm", b"Heals 90 HP")))
    source = path.read_bytes()
    resources = load_resources(game, profile)
    assert resources.folder == folder and not resources.icons.folder
    assert resources.text.language == "en"
    base = load_catalog(game)
    mapped = resources.catalog()
    assert item_name(mapped[501], "en") == "Moon Balm"
    assert item_name(mapped[501], "ru") == "Moon Balm"
    assert name_tip(mapped[501], "en") == "Moon Balm\nTear Balm"
    assert set(searchable_names(mapped[501])) == {"Moon Balm", "Tear Balm", "Бальзам «Тиар»"}
    assert description(game, mapped[501], "ru") == "Heals 90 HP"
    assert description(game, mapped[501], "en") == "Heals 90 HP"
    assert base[501].installed is None
    assert list(base) == list(mapped)
    for k, item in mapped.items():
        assert (item.id, item.icon, item.category, item.limit) == (
            k,
            base[k].icon,
            base[k].category,
            base[k].limit,
        )
    with pytest.raises(TypeError):
        mapped[501] = base[501]
    assert source == path.read_bytes()
    path.write_bytes(source[:10])
    offline = load_resources(game, profile)
    assert not offline.folder and offline.catalog() is base
    with pytest.raises(ValueError):
        load_resources(game, profile, folder, strict=True)
    path.write_bytes(source)
    chosen = load_resources(game, profile, folder, strict=True)
    assert chosen.text.rows == resources.text.rows


@pytest.mark.parametrize("game", GAMES)
def test_translated_install_preserves_bilingual_search_and_regular_csv(game, monkeypatch, tmp_path):
    monkeypatch.setenv("SKY_STEAM_COMMON", "")
    _write(tmp_path, game, _tables(game, ("Зелье луны".encode(), "Лечит 80 HP.".encode())))
    native = load_resources(game, tmp_path, tmp_path, strict=True)
    editor = EditorCore(game, tmp_path)
    editor.catalog = native.catalog()
    row = editor.item(501)
    assert item_name(row, "en") == "Tear Balm"
    assert item_name(row, "ru") == "Зелье луны"
    assert "Бальзам «Тиар»" in searchable_names(row)
    assert description(game, row, "ru") == "Лечит 80 HP."
    assert description(game, row, "en") == load_catalog(game)[501].description
    assert "Зелье луны" in name_tip(row, "en")
    path = tmp_path / "Auto0.sav"
    original = sample(editor.adapter, {501: 2})
    path.write_bytes(original)
    editor.open_file(path)
    for lang in ("en", "ru"):
        result = editor.export_csv(tmp_path / f"{lang}.csv", language=lang)
        with result.open(encoding="utf-8-sig", newline="") as stream:
            assert list(csv.reader(stream))[1] == ["501", item_name(row, lang), "2"]
    assert editor.payload() == original and not editor.dirty
    if game == "3rd":
        assert sum(not row.limit for row in editor.catalog.values()) == 34
        with pytest.raises(ValueError):
            editor.change({990: 1})


def test_validated_folder_is_unique_and_manual_wins_over_steam(monkeypatch, tmp_path):
    automatic = tmp_path / "Trails in the Sky FC"
    manual = tmp_path / "Другой каталог"
    for folder in (automatic, manual):
        folder.mkdir()
    monkeypatch.setenv("SKY_STEAM_COMMON", str(tmp_path))
    _write(automatic, "fc", _tables("fc", (b"Steam", b"Automatic")))
    _write(manual, "fc", _tables("fc", (b"Other", b"Manual")))
    chosen = load_resources("fc", tmp_path, manual)
    assert chosen.text.rows[501] == ("Other", "Manual")
    assert chosen.folder == manual
    (manual / "ED6_DT02.dir").unlink()
    with pytest.raises(ValueError):
        load_resources("fc", tmp_path, manual, strict=True)
    auto = load_resources("fc", tmp_path, manual)
    assert auto.text.rows[501] == ("Steam", "Automatic") and auto.folder == automatic


def test_incomplete_mapping_cannot_modify_catalog():
    with pytest.raises(ValueError):
        GameResources(GameIcons("fc"), GameText({501: ("X", "Y")}, "en"), None).catalog()


@pytest.mark.skipif(not os.getenv("SKY_STEAM_COMMON"), reason="Optional installed game check")
@pytest.mark.parametrize("game", GAMES)
def test_steam_overlay_is_read_only_and_keeps_russian_cards(tmp_path, game):
    resource = load_resources(game, tmp_path)
    assert resource.folder == Path(os.environ["SKY_STEAM_COMMON"]) / f"Trails in the Sky {GAMES[game]}"
    assert resource.icons.folder == resource.folder
    assert resource.text.language == "en"
    for item_id, item in resource.catalog().items():
        reference = load_catalog(game)[item_id]
        name, english = resource.text.rows[item_id]
        assert item_name(item, "en") == name
        assert description(game, item, "en") == english
        assert hashlib.sha256(english.encode()).hexdigest()[:16] == reference.source_hash
        assert item_name(item, "ru") == item_name(reference, "ru")
        assert description(game, item, "ru") == description(game, reference, "ru")
        if english:
            assert reference.description != english


@pytest.mark.parametrize(
    ("title", "body", "english_title", "english_body", "russian_title", "russian_body"),
    [
        (
            "Solar Tonic",
            "Restore 777 HP.",
            "Solar Tonic",
            "Restore 777 HP.",
            "Solar Tonic",
            "Restore 777 HP.",
        ),
        ("Свет", "Restore 777 HP.", "Tear Balm", "Restore 777 HP.", "Свет", "Restore 777 HP."),
        (
            "Solar Tonic",
            "Даёт 777 HP.",
            "Solar Tonic",
            "[Restore 200 HP]",
            "Solar Tonic",
            "Даёт 777 HP.",
        ),
    ],
)
def test_mixed_translation_resolves_each_field_independently(
    tmp_path, title, body, english_title, english_body, russian_title, russian_body
):
    tables = _tables("fc", (title.encode(), body.encode()))
    tables["T_ITEM2"] = tables["T_ITEM2"].replace(b"ID 502", "Лёд".encode())
    _write(tmp_path, "fc", tables)
    chosen = load_resources("fc", tmp_path, tmp_path, strict=True)
    assert chosen.text.language == "ru"
    row = chosen.catalog()[501]
    assert (item_name(row, "en"), description("fc", row, "en")) == (english_title, english_body)
    assert (item_name(row, "ru"), description("fc", row, "ru")) == (russian_title, russian_body)


@pytest.mark.parametrize("first_missing", ["icons", "text"])
def test_auto_prefers_complete_library_but_manual_stays_in_chosen_folder(
    tmp_path, monkeypatch, first_missing
):
    from sky_editor import game_icons, resources

    partial = tmp_path / "Old library"
    complete = tmp_path / "Current game"
    for folder in (partial, complete):
        folder.mkdir()
        if folder == complete or first_missing != "text":
            _write(folder, "fc", _tables("fc", (b"Moon Balm", b"Heals 90 HP")))
    candidates = [partial, complete]
    monkeypatch.setattr(resources, "candidate_folders", lambda *_: candidates)
    monkeypatch.setattr(
        game_icons, "has_game_files", lambda _, path: path == complete or first_missing != "icons"
    )
    monkeypatch.setattr(game_icons, "read_member", lambda *_: b"mock game")
    monkeypatch.setattr(game_icons, "unpack", lambda *_: b"\x00\xff" * 512**2)
    auto = load_resources("fc", tmp_path)
    assert auto.folder == auto.icons.folder == complete and auto.text is not None
    explicit = load_resources("fc", tmp_path, partial, strict=True)
    assert explicit.folder == partial
    assert bool(explicit.text) == (first_missing == "icons")
    assert bool(explicit.icons.folder) == (first_missing == "text")
    candidates.pop()
    assert load_resources("fc", tmp_path).folder == partial


@pytest.fixture
def inventory_window(tmp_path, monkeypatch):
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication

    from sky_editor.storage import Preferences
    from sky_editor.window import MainWindow

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("SKY_STEAM_COMMON", str(tmp_path / "empty"))
    app = QApplication.instance() or QApplication(["inventory-input-tests"])
    app.setStyle("Fusion")
    window = MainWindow(Preferences(tmp_path / "profile"), autoload=False)
    window.show()
    path = tmp_path / "SVDAT001.SAV"
    path.write_bytes(sample(window.core.adapter, dict.fromkeys(range(501, 506), 2)))
    assert window.open_path(path)
    app.processEvents()
    yield window
    window.hide()
    window.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_delete_key_repeat_never_removes_the_next_stack(inventory_window):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtTest import QSignalSpy
    from PySide6.QtWidgets import QApplication

    window = inventory_window
    table = window.inventory
    removals = QSignalSpy(table.remove_requested)
    table.select_ids([501, 502])
    table.setFocus()
    for repeated in (False, True, True):
        key = QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier, "", repeated
        )
        QApplication.sendEvent(table, key)
        assert removals.count() == 1
        assert window.core.items == {503: 2, 504: 2, 505: 2}
    assert len(window.core.undo_stack) == 1
    window.undo_edit()
    assert window.core.items == window.core.before


def test_each_mouse_click_activates_one_card_even_when_already_selected(inventory_window):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QSignalSpy, QTest

    window = inventory_window
    for table in (window.catalog, window.inventory):
        calls = QSignalSpy(table.activated_rows)
        # A synchronized selection in the inactive table still needs activation.
        for count, item_id in enumerate((501, 502, 502, 501), 1):
            index = table.rows.index(table.rows.ids.index(item_id), 0)
            table.scrollTo(index)
            point = table.visualRect(index).center()
            QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=point)
            assert calls.count() == count
            assert window.active is table
            assert window.card_ids == {item_id}
