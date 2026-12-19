"""Load display data from one installation without changing any inventory rules."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType

from .catalog import InstalledText, Item, load_catalog
from .game_icons import GameIcons
from .game_text import GameText, read_game_text
from .installations import candidate_folders


@dataclass(frozen=True, slots=True)
class GameResources:
    icons: GameIcons
    text: GameText | None
    folder: Path | None

    def catalog(self) -> Mapping[int, Item]:
        """Bind names and descriptions by ID. Keep policy, ordering and limits immutable."""
        base = load_catalog(self.icons.game)
        if self.text is None:
            return base
        text = self.text
        if text.language not in ("en", "ru") or text.rows.keys() != base.keys():
            raise ValueError("Invalid text catalog")
        return MappingProxyType(
            {key: replace(row, installed=InstalledText(*text.rows[key])) for key, row in base.items()}
        )


def _from_folder(
    game: str, profile: Path, folder: Path, refresh: bool, *, require_complete: bool = False
) -> GameResources | None:
    try:
        text = read_game_text(game, folder, refresh=refresh)
    except (OSError, ValueError):
        # A second partial installation cannot replace the first. Decoding its
        # icons would evict the chosen folder's cache without using its images.
        if require_complete:
            return None
        text = None
    try:
        icons = GameIcons.load(game, profile, folder, refresh=refresh, strict=True)
    except (OSError, ValueError):
        icons = GameIcons(game)
    return GameResources(icons, text, folder) if icons.folder or text is not None else None


def load_resources(
    game: str,
    profile: Path,
    manual: Path | None = None,
    *,
    refresh: bool = False,
    strict: bool = False,
) -> GameResources:
    """A partial install can still provide icons or text. Never mix two installs."""
    if manual is not None:
        selected = _from_folder(game, profile, manual, refresh)
        if selected:
            return selected
    if strict:
        raise ValueError("Missing or incompatible game resources")

    # A moved installation may leave only one working archive in a former library.
    partial = None
    for folder in candidate_folders(game):
        if folder == manual:
            continue
        selected = _from_folder(game, profile, folder, refresh, require_complete=partial is not None)
        if selected and selected.text and selected.icons.folder:
            return selected
        partial = partial or selected
    if partial:
        return partial
    icons = GameIcons(game)
    icons.invalid = manual is not None
    return GameResources(icons, None, None)
