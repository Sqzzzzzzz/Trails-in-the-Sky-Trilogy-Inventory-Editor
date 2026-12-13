"""Typed game catalogs. Game text and IDs are separate from translated UI labels."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType

from . import GAMES

ASSETS = Path(__file__).resolve().parent.parent / "assets"
CATEGORIES = (
    "consumable",
    "weapon",
    "armor",
    "accessory",
    "quartz",
    "book",
    "other",
    "food",
    "material",
    "key",
)


_CYRILLIC = re.compile("[А-Яа-яЁё]")


@dataclass(frozen=True, slots=True)
class InstalledText:
    name: str
    description: str

    @property
    def russian_name(self) -> bool:
        return bool(_CYRILLIC.search(self.name))

    @property
    def russian_description(self) -> bool:
        return bool(_CYRILLIC.search(self.description))


@dataclass(frozen=True, slots=True)
class Item:
    id: int
    name: str
    description: str
    category: str
    icon: int
    limit: int
    source_hash: str = ""
    installed: InstalledText | None = None


@lru_cache(maxsize=3)
def load_catalog(game: str) -> Mapping[int, Item]:
    if game not in GAMES:
        raise ValueError(game)
    data = json.loads((ASSETS / "catalog" / f"{game}.json").read_text(encoding="utf-8"))
    catalog = {}
    for row in data:
        item = Item(**row)
        if (
            item.id in catalog
            or type(item.id) is not int
            or item.id <= 0
            or type(item.limit) is not int
            or not 0 <= item.limit <= 99
            or item.category not in CATEGORIES
            or not item.name.strip()
            or type(item.icon) is not int
            or item.icon < 0
            or item.installed is not None
            or not re.fullmatch(r"[a-f0-9]{16}", item.source_hash)
        ):
            raise ValueError(f"{game} / {item.id}")
        catalog[item.id] = item
    if not catalog:
        raise ValueError(game)
    return MappingProxyType(catalog)
