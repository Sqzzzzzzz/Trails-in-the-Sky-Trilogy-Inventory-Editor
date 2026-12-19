"""Typed game catalogs. Game text and IDs are separate from translated UI labels."""

from __future__ import annotations

import hashlib
import json
import re
import struct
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

# Only the bundled catalog controls which IDs and quantities may be written.
# Pin the reviewed (uint16 ID, uint8 limit) pairs, sorted by ID. JSON layout,
# localizations and changes to display text are independent of these rules.
_RULES_SHA256 = {
    "fc": "a2fc771a0e381e45046851c1b86666b7942b46852814064282fed6f18cb0560e",
    "sc": "ad93399c776d7e2fcaa99559e6d229b6e268241475a25c889a68b5bd9fdd19f3",
    "3rd": "e3e742dd320284115f1d3191e8ca10015ce17aef81fa9113a7c0c5fb4747fe28",
}

# Two different items often have the same limit. Verify the reviewed offline
# cards separately so swapped labels cannot silently target the wrong ID.
_CARDS_SHA256 = {
    "fc": "830a4b7b4ad47d39255f328d918e57d06049e98d1f98e186512d18b9ff5bb1cc",
    "sc": "985addff63f5dc57160e96011229af04e9352791b750a628ba240e2f81ccede1",
    "3rd": "e3fc168454f5047ec0c37fdb113ee029ed1c6ac15bad423bc29a87ee7a918d2e",
}


def verify_offline_cards(game: str, rows: list[dict]) -> None:
    """Canonical JSON excludes formatting and ordering differences after reimport."""
    data = json.dumps(
        sorted(rows, key=lambda row: row["id"]),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    if hashlib.sha256(data.encode("utf-8")).hexdigest() != _CARDS_SHA256[game]:
        raise ValueError(f"Invalid offline item cards for {game}")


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
    try:
        data = json.loads((ASSETS / "catalog" / f"{game}.json").read_text(encoding="utf-8"))
    except RecursionError as exc:
        raise ValueError(f"Invalid catalog for {game}") from exc
    if not isinstance(data, list) or not data:
        raise ValueError(f"Invalid catalog for {game}")
    catalog = {}
    for row in data:
        try:
            item = Item(**row)
        except TypeError as exc:
            raise ValueError(f"Invalid catalog entry for {game}") from exc
        if (
            type(item.id) is not int
            or not 1 <= item.id <= 65535
            or item.id in catalog
            or type(item.limit) is not int
            or not 0 <= item.limit <= 99
            or item.category not in CATEGORIES
            or not isinstance(item.name, str)
            or not item.name.isprintable()
            or len(item.name) > 192
            or not item.name.strip()
            or not isinstance(item.description, str)
            or (item.limit and not item.description.strip())
            or type(item.icon) is not int
            or not 0 <= item.icon <= 255
            or item.installed is not None
            or not isinstance(item.source_hash, str)
            or not re.fullmatch(r"[a-f0-9]{16}", item.source_hash)
        ):
            raise ValueError(f"Invalid catalog entry for {game}")
        catalog[item.id] = item
    rules = b"".join(struct.pack("<HB", i, catalog[i].limit) for i in sorted(catalog))
    if hashlib.sha256(rules).hexdigest() != _RULES_SHA256[game]:
        raise ValueError(f"Invalid inventory rules for {game}")
    verify_offline_cards(game, data)
    return MappingProxyType(catalog)
