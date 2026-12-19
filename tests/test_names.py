"""Text can change without altering which game item is selected or written."""

import csv
import json
import re
from dataclasses import replace

import pytest

from sky_editor import GAMES, names
from sky_editor.backend import EditorCore
from sky_editor.catalog import ASSETS, load_catalog
from sky_editor.names import item_name, name_tip, normalize, sort_key
from tests.test_adapters import sample


def test_all_original_names_have_russian_equivalents():
    raw = json.loads((ASSETS / "names_ru.json").read_text(encoding="utf-8"), object_pairs_hook=list)
    rows = [r for g in GAMES for r in load_catalog(g).values()]
    assert len(raw) == len(dict(raw)) == 1119
    assert len(rows) == 1729
    assert set(dict(raw)) == {row.name for row in rows}
    for row in rows:
        local = item_name(row, "ru")
        assert item_name(row, "en") == row.name
        assert local == local.strip() and "\ufffd" not in local
        assert re.search("[А-Яа-яЁё]", local), row
        assert name_tip(row, "ru") == f"{local}\n{row.name}"
        assert name_tip(row, "en") == row.name


def test_names_do_not_merge_same_title_at_different_ids():
    catalog = load_catalog("3rd")
    assert item_name(catalog[501], "ru") == item_name(catalog[515], "ru") == "Бальзам «Тиар»"
    assert catalog[501].description != catalog[515].description
    assert item_name(catalog[1003], "ru") == "Служебная запись"
    assert item_name(catalog[990], "ru") == "Сепит земли"
    custom = replace(catalog[501], name="SDK Test Item")
    assert item_name(custom, "ru") == name_tip(custom, "ru") == custom.name


@pytest.mark.parametrize("data", [None, "{", "[]", '{"Tear Balm": 5}', '{"Tear Balm": "  "}'])
def test_bad_translation_leaves_the_original_name_available(monkeypatch, tmp_path, data):
    monkeypatch.setattr(names, "ASSETS", tmp_path)
    if data:
        (tmp_path / "names_ru.json").write_text(data, encoding="utf-8")
    names._russian_names.cache_clear()
    try:
        assert item_name(load_catalog("sc")[501], "ru") == "Tear Balm"
    finally:
        names._russian_names.cache_clear()


@pytest.mark.parametrize("title", ["9" * 4301, "<b>Тиар</b>", "Тиа\ufffd"])
def test_corrupt_name_cannot_break_sorting_or_tooltips(tmp_path, monkeypatch, title):
    monkeypatch.setattr(names, "ASSETS", tmp_path)
    data = {"Tear Balm": title, "Teara Balm": "Бальзам «Тиара»"}
    (tmp_path / "names_ru.json").write_text(json.dumps(data), encoding="utf-8")
    names._russian_names.cache_clear()
    try:
        rows = load_catalog("fc")
        assert sort_key(item_name(rows[501], "ru")) == sort_key("Tear Balm")
        assert item_name(rows[502], "ru") == data["Teara Balm"]
    finally:
        names._russian_names.cache_clear()


def test_search_ignores_russian_quotes_dashes_and_diacritics():
    assert normalize("  Бальзам  «ТИАР» ") == "бальзам тиар"
    assert normalize("Берёзовый посох") == normalize("березовый посох")
    assert normalize("Strega-R") == normalize("strega r")
    assert normalize("Heaven’s Eye") == normalize("Heavens Eye")
    assert sorted(["Том 10", "Том 2", "Том 1"], key=sort_key) == ["Том 1", "Том 2", "Том 10"]
    assert sorted(["Жезл", "Ёж", "Дуб"], key=sort_key) == ["Дуб", "Ёж", "Жезл"]


@pytest.mark.parametrize("language", ["ru", "en"])
def test_csv_uses_chosen_language_and_preserves_duplicate_rows(tmp_path, language):
    editor = EditorCore("3rd", tmp_path)
    source = tmp_path / "sample.sav"
    original = sample(editor.adapter, {501: 4, 515: 3, 990: 1})
    source.write_bytes(original)
    editor.open_file(source)
    result = editor.export_csv(tmp_path / "out.csv", language=language)
    with result.open(encoding="utf-8-sig", newline="") as stream:
        header, *rows = csv.reader(stream)
    assert header == (
        ["ID", "Название", "Количество"] if language == "ru" else ["ID", "Name", "Quantity"]
    )
    assert rows == [
        [str(i), item_name(editor.item(i), language), str(q)] for i, q in editor.items.items()
    ]
    assert len(rows) == 3 and editor.payload() == source.read_bytes() == original
