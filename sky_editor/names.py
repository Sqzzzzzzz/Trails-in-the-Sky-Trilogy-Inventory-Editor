"""Display and search by either name without changing the game's numeric identities."""

from __future__ import annotations

import json
import re
from functools import lru_cache

from .catalog import ASSETS, Item


@lru_cache(maxsize=1)
def _russian_names() -> dict[str, str]:
    try:
        table = json.loads((ASSETS / "names_ru.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return {}
    if not isinstance(table, dict):
        return {}
    return {
        name: text
        for name, text in table.items()
        if isinstance(text, str)
        and 0 < len(text) <= 192
        and text.strip()
        and text.isprintable()
        and "<" not in text
        and "\ufffd" not in text
    }


def item_name(row: Item, language: str) -> str:
    """The same English title can occur at several IDs, even within a game."""
    # Partial translation patches can mix both languages within one record.
    if row.installed and row.installed.russian_name:
        return row.installed.name if language == "ru" else row.name
    original = row.installed.name if row.installed else row.name
    if language == "ru":
        return _russian_names().get(original, original)
    return original


def searchable_names(row: Item) -> tuple[str, ...]:
    """Keep both built-in aliases searchable with a translation patch installed."""
    return tuple(
        dict.fromkeys(
            (
                row.name,
                _russian_names().get(row.name, row.name),
                item_name(row, "en"),
                item_name(row, "ru"),
            )
        )
    )


def name_tip(row: Item, language: str) -> str:
    local = item_name(row, language)
    names = [local]
    if row.installed:
        names.append(row.installed.name)
    names.append(row.name)
    return "\n".join(dict.fromkeys(names))


_PUNCTUATION = str.maketrans({"ё": "е", **dict.fromkeys("«»“”‘’\"'"), **dict.fromkeys("‐‑–—-", " ")})


def normalize(text: str) -> str:
    return " ".join(text.casefold().translate(_PUNCTUATION).split())


@lru_cache(maxsize=4096)
def search_label(text: str) -> str:
    return normalize(text)


@lru_cache(maxsize=4096)
def sort_key(text: str) -> tuple:
    """Keep chapter 2 before chapter 10 and ё with е in Russian."""
    return tuple(
        int(part) if pos % 2 else part for pos, part in enumerate(re.split(r"([0-9]+)", normalize(text)))
    )
