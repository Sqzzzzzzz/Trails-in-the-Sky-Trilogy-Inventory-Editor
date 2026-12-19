"""Read the item data and original icon sheets from local XSEED PC editions."""

import argparse
import json
import struct
import sys
from pathlib import Path

from PIL import Image

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.catalog_fallback import offline_catalog
from sky_editor import GAMES
from sky_editor.catalog import verify_offline_cards
from sky_editor.game_archives import decode_icons, get_member

# Stable categories for the UI, indexed by the game's numeric item kind.
CATEGORIES = {
    **dict.fromkeys((*range(1, 10), 11, 26, 28, 30, 31), "weapon"),
    10: "armor",
    12: "armor",
    13: "accessory",
    14: "consumable",
    15: "key",
    16: "key",
    18: "quartz",
    19: "food",
    20: "material",
    21: "book",
    22: "food",
    23: "material",
    24: "material",
    25: "other",
}
ELEMENTS = ("Earth", "Water", "Fire", "Wind", "Time", "Space", "Mirage")
EXPECTED = {"fc": (366, 366), "sc": (661, 661), "3rd": (702, 668)}
FC_INTERNAL = {
    526,
    528,
    529,
    650,
    651,
    654,
    655,
    *range(789, 800),
    808,
    811,
    *range(849, 854),
    865,
    867,
    *range(887, 900),
}


def _offsets(table: bytes, record_size: int | None = None) -> tuple[int, ...]:
    if not 2 <= len(table) <= 65536:
        raise ValueError("Invalid table size")
    start = struct.unpack_from("<H", table)[0]
    if start % 2 or not (0 < start < len(table)):
        raise ValueError("Invalid pointer table")
    pointers = struct.unpack_from(f"<{start // 2}H", table)
    if len(set(pointers)) != len(pointers) or min(pointers) < start or max(pointers) >= len(table):
        raise ValueError("Invalid table record offsets")
    if record_size is not None and (
        len(table) != start + record_size * len(pointers)
        or sorted(pointers) != list(range(start, len(table), record_size))
    ):
        raise ValueError("Unexpected fixed-size record layout")
    return pointers


def _description(text: str) -> str:
    # ED6 renders inline sprite codes in descriptions. Preserve element values.
    text = text.replace("\\n", "\n").replace("\u3000", " · ")
    for i, element in enumerate(ELEMENTS):
        text = text.replace(f"#{89 + i}I", "")
        text = text.replace(f"#{185 + i}I", f"{element} ")
    return text.removeprefix("＃")


def _item_info(
    game: str, item: int, kind: int, quartz: bytes, quartz_offsets: tuple[int, ...]
) -> tuple[str, int]:
    if kind == 18:
        index = item - 600
        if not 0 <= index < len(quartz_offsets):
            raise ValueError(f"Unknown quartz ID {item}")
        key, element = struct.unpack_from("<HB", quartz, quartz_offsets[index])
        if key != index or element >= len(ELEMENTS):
            raise ValueError(f"Invalid quartz record for ID {item}")
        return "quartz", 89 + element
    if game == "3rd" and item == 1466:
        # The Recluse has no icon field. Its description identifies a templar sword.
        return "weapon", 28
    if game == "3rd" and 990 <= item <= 997:
        # Read-only resource labels. Use original sepith sprites for display only.
        return "other", 185 + item - 990 if item != 997 else 22
    if kind not in CATEGORIES:
        raise ValueError(f"Unknown kind {kind} for ID {item}")
    return CATEGORIES[kind], kind


def extract(game: str, folder: Path, verify: bool = False) -> tuple[list[dict], Image.Image]:
    prefix = "0" if game == "fc" else "2"

    def read_table(name):
        return get_member(folder, prefix + "2", name + "._DT")

    quartz = read_table("T_QUARTZ")
    quartz_offsets = _offsets(quartz, 32)
    pairs = [("T_ITEM", "T_ITEM2")]
    if game == "3rd":
        pairs = [("T_ITEM", "T_ITTXT"), ("T_ITEM2", "T_ITTXT2")]
    items = {}
    for data_name, strings_name in pairs:
        records, strings = read_table(data_name), read_table(strings_name)
        offsets = _offsets(records, 36)
        pointers = _offsets(strings)
        order = sorted(pointers)
        ends = dict(zip(order, [*order[1:], len(strings)], strict=True))
        for index, (pos, ptr) in enumerate(zip(offsets, pointers, strict=True)):
            item, flags, kind, limit = struct.unpack_from("<HBxB25xH", records, pos)
            end = ends[ptr]
            if end - ptr < (10 if game == "3rd" else 6):
                raise ValueError("Invalid text record bounds")
            if game == "3rd":
                text_id = struct.unpack_from("<I", strings, ptr)[0]
                ptr += 4
            else:
                text_id = index
            if item != text_id:
                raise ValueError(f"Mismatched record and text IDs {item}, {text_id}")
            name_ptr, desc_ptr = struct.unpack_from("<HH", strings, ptr)
            if (
                name_ptr != ptr + 4
                or not name_ptr < desc_ptr < end
                or strings.find(0, name_ptr, end) != desc_ptr - 1
                or strings.find(0, desc_ptr, end) != end - 1
            ):
                raise ValueError("Invalid text record offsets")
            name = strings[name_ptr : desc_ptr - 1].decode("cp932").strip()
            if item in (0, 9999) or not name.strip("-－−― "):
                continue
            if game == "fc" and item in FC_INTERNAL:
                # Untranslated prototype records and monster-only effects.
                continue
            if game == "3rd" and name.startswith(("▼", "■")):
                # Removed dishes and stubs, including explicit "Moved Number" records.
                continue
            if item in items or limit > 99:
                raise ValueError(f"Unexpected ID or stack size for {game} #{item}")
            description = _description(strings[desc_ptr : end - 1].decode("cp932").strip())
            if game == "3rd" and (
                flags & 0x80 or not kind or name == "NON_ITEM" or description.startswith("Monster Only:")
            ):
                limit = 0
            category, icon = _item_info(game, item, kind, quartz, quartz_offsets)
            items[item] = {
                "id": item,
                "name": name,
                "category": category,
                "icon": icon,
                "limit": limit,
                "description": description,
            }
    catalog = [items[key] for key in sorted(items)]
    counts = len(catalog), sum(row["limit"] > 0 for row in catalog)
    if counts != EXPECTED[game] or items.get(501, {}).get("name") != "Tear Balm":
        raise ValueError(f"Unsupported English PC tables for {game} ({counts})")
    if verify:
        # Check all requested games before replacing any bundled JSON file.
        # Explicit private exports stay available for inspecting new editions.
        verify_offline_cards(game, offline_catalog(catalog))
    raw = get_member(folder, prefix + "0", "H_ICON1._CH")
    width, height, rgba = decode_icons(raw, {row["icon"] for row in catalog})
    return catalog, Image.frombytes("RGBA", (width, height), rgba)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("common", type=Path, help="Steam steamapps/common directory")
    parser.add_argument("--out", type=Path, help="Private export of full original JSON and PNG previews")
    parser.add_argument("--game", choices=GAMES, help="Only import the specified game")
    args = parser.parse_args()
    extracted = {
        game: extract(game, args.common / f"Trails in the Sky {suffix}", args.out is None)
        for game, suffix in GAMES.items()
        if not args.game or game == args.game
    }
    destination = args.out or Path(__file__).resolve().parents[1] / "assets" / "catalog"
    destination.mkdir(exist_ok=True, parents=True)
    for game, (rows, atlas) in extracted.items():
        export = rows if args.out else offline_catalog(rows)
        data = json.dumps(export, ensure_ascii=False, indent=2) + "\n"
        (destination / f"{game}.json").write_text(data, encoding="utf-8", newline="\n")
        if args.out:
            atlas.save(destination / f"{game}.png")
        print(f"{game}: {len(rows)} entries, {len({r['icon'] for r in rows})} icons")


if __name__ == "__main__":
    main()
