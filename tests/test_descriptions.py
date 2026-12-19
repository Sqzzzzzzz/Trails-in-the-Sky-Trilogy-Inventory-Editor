import re
from collections import Counter
from dataclasses import replace

import pytest

from sky_editor import descriptions
from sky_editor.catalog import load_catalog
from sky_editor.descriptions import description


@pytest.mark.parametrize(("game", "amount"), [("fc", 200), ("sc", 800), ("3rd", 2000)])
def test_tear_balm_uses_same_game_and_id(game, amount):
    balm = load_catalog(game)[501]
    assert balm.name == "Tear Balm"
    assert description(game, balm, "ru") == f"Восстанавливает {amount} HP."
    assert description(game, balm, "en") == balm.description


@pytest.mark.parametrize("game", ["fc", "sc", "3rd"])
def test_russian_coverage_and_original_numeric_effects(game):
    for row in load_catalog(game).values():
        en = row.description
        ru = description(game, row, "ru")
        assert description(game, row, "en") == en
        if not en:
            assert ru == ""
            continue
        assert ru != en and re.search("[А-Яа-яЁё]", ru), (game, row)
        assert all(line.strip() == line for line in ru.splitlines())
        assert "\ufffd" not in ru
        # Ground the effect in the native stat line. Flavor text may spell out
        # numbers and the elemental values can follow the effect in Russian.
        if row.category in {"food", "consumable", "weapon", "armor", "accessory", "material"}:
            match = re.match(r"\[([^\]\n]+)", en)
            if match:
                effects = Counter(re.findall(r"\d+%?", match[1]))
                assert effects <= Counter(re.findall(r"\d+%?", ru)), (game, row)
        if row.category == "quartz":
            assert sorted(re.findall(r"\d+%?", en)) == sorted(re.findall(r"\d+%?", ru)), (game, row)
        if row.category in {"weapon", "armor", "accessory", "quartz"}:
            stats = r"[A-Z]{2,3}[+-]\d+%?"
            assert re.findall(stats, en) == re.findall(stats, ru.replace("−", "-")), (game, row)


def test_another_version_or_unknown_item_preserves_source(monkeypatch):
    item = load_catalog("fc")[501]
    updated = replace(item, description="[Heals 999HP]")
    assert description("fc", updated, "ru") == updated.description
    assert description("other", item, "ru") == item.description
    assert description("fc", replace(item, id=9000), "ru") == item.description
    monkeypatch.setattr(descriptions, "_russian", lambda: {"fc": {"501": [False]}})
    assert description("fc", item, "ru") == item.description


def test_empty_or_broken_translation_file_keeps_english(tmp_path, monkeypatch):
    item = load_catalog("sc")[501]
    monkeypatch.setattr(descriptions, "ASSETS", tmp_path)
    for payload in (None, b"{", b"[]"):
        if payload is not None:
            (tmp_path / "descriptions_ru.json").write_bytes(payload)
        descriptions._russian.cache_clear()
        try:
            assert description("sc", item, "ru") == item.description
        finally:
            descriptions._russian.cache_clear()


@pytest.mark.parametrize("text", ["\ud800", "A\x00B", "A\ufffd", "A" * 2049])
def test_invalid_translated_card_falls_back_to_original_text(text, monkeypatch):
    row = load_catalog("fc")[501]
    monkeypatch.setattr(descriptions, "_russian", lambda: {"fc": {"501": [row.source_hash, text]}})
    assert description("fc", row, "ru") == row.description
