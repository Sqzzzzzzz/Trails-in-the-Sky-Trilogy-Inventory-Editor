"""Concise Russian item cards, matched to the exact English game description."""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache

from . import GAMES
from .catalog import ASSETS, Item, load_catalog


@lru_cache(maxsize=1)
def _russian() -> dict[str, dict[str, list[str]]]:
    try:
        table = json.loads((ASSETS / "descriptions_ru.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return {}
    return table if isinstance(table, dict) else {}


def description(game: str, row: Item, language: str) -> str:
    """A matching installation wins. Never overlay an obsolete translation on a changed effect."""
    original = row.installed.description if row.installed else row.description
    if row.installed and row.installed.russian_description:
        return original if language == "ru" else row.description
    if language != "ru":
        return original
    if not original:
        return ""
    if row.installed and not row.installed.russian_name and row.installed.name != row.name:
        return original
    catalog = _russian().get(game)
    card = catalog.get(str(row.id)) if isinstance(catalog, dict) else None
    if isinstance(card, list) and len(card) == 2:
        checksum, text = card
        # Offline summaries have a separate digest of the original English game text.
        offline = not row.installed and game in GAMES and load_catalog(game).get(row.id) == row
        key = row.source_hash if offline else hashlib.sha256(original.encode()).hexdigest()[:16]
        if (
            checksum == key
            and isinstance(text, str)
            and 0 < len(text) <= 2048
            and text.strip()
            and text.replace("\n", " ").isprintable()
            and "\ufffd" not in text
        ):
            return text
    return original


def card_text(game, row, t) -> str:
    if not row.limit:
        return t.readonly_reason(game, row)
    return description(game, row, t.language) or t("description")
