# Trails in the Sky Trilogy Inventory Editor

[Русский](README_RU.md) · [Overview](docs/OVERVIEW.md) · [Licenses and sources](NOTICES.md)

## Start here

1. Download the Windows x64 `.exe` under **Assets** in [Releases](https://github.com/Sqzzzzzzz/Trails-in-the-Sky-Trilogy-Inventory-Editor/releases/tag/v1.1.0). Run the file directly. Python and Qt are included. No account is needed to use the editor. Press **F1 → Help and licenses** for the embedded manuals and notices.
2. Select **FC**, **SC** or **the 3rd**. The most recent compatible file is opened in memory. Confirm its name, date and play time in the top panel. Hover over the panel to see the full path. A clock replaces a blank saved screenshot.
3. For a different slot, click **Find saves** or **Open save**. You can also drop one `.SAV` or `.bak` file onto the window. Select the corresponding game first. Use the gear to turn off automatic opening on startup and game switch.
4. Before writing, close the game and let Steam finish syncing. For your first try, press **Ctrl+Shift+S** and use a new numbered slot.

The EXE includes the original illustration and logo for each game. Switching between FC, SC and the 3rd changes the banner immediately, even without Steam, a game installation or an internet connection.

## Updates

The standalone EXE checks the latest stable GitHub release once per launch. It does this in the background. If GitHub is unavailable, you can still edit saves. To see the current version, retry a failed check or disable startup checks, open **Settings → Updates**.

1. Read the changes and check the version and download size. **Later** closes the offer without downloading. **Update** downloads the EXE and shows progress. You can cancel the transfer.
2. Finish any pending quantity edits and save or undo inventory changes first. Close other copies of the editor. Keep the EXE in a folder where your account can write.
3. Leave the editor to finish verification. It closes, tests the new build and starts it under the original filename. **The filename may still include the old number.** Check the installed version in Settings. You can rename the closed EXE before the first update.
4. If installation fails, follow the message and retry. If Windows blocks recovery, keep the indicated recovery copy. Settings, favorites and save backups live separately from the executable.

The updater contacts GitHub over HTTPS. No inventory, paths or save files are sent. It checks the signed version, size, SHA-256 and release notes against a built-in public key, then checks the downloaded EXE. The release signature is separate from Windows Authenticode. Manual checks from Python are supported, but automatic installation is limited to the packaged Windows EXE.

## Original item names, descriptions and icons

On startup and when switching games, the editor looks in your primary and additional Steam libraries. Open **Settings → Item text and icons** to check the folder, language, number of entries and icon preview. The editor reads game archives locally without modifying them.

- **Select folder…** lets you choose a different installation. For FC choose the directory containing the `ED6_DT02` text archive and `ED6_DT00` icons. For SC and the 3rd look for `ED6_DT22` and `ED6_DT20`. Each requires its `.dir` and `.dat` pair. Choose a local directory without symlinks, junctions or network drives. The editor remembers each game separately.
- **Detect automatically** prefers an installation with both text and graphics. **Refresh** rereads the current folder. A compatible pair can supply text or icons even if the other pair is missing. The editor never combines resources from different installations.
- For stock English games, EN shows the original text. RU uses editor translations matched to the English entries. Hover over the card to check the source. Compatible Russian text patches take precedence in RU. Cyrillic support was tested with synthetic Windows-1251 and UTF-8 data. Custom fonts, repacked tables and specific community patches are unverified.
- When the game is absent or incompatible, built-in English summaries, Russian translations and category icons keep the editor usable. Names from an installation cannot change which IDs are editable or the allowed quantities. The games reuse 32×32 pixel icons across groups of items.

The EXE unpacks its libraries into a temporary directory on launch. Preferences, backups and the icon cache live in your user profile. To rebuild the cache, close the editor and delete `%LOCALAPPDATA%\Trails in the Sky Trilogy Inventory Editor\IconCache`. No supporting files are needed beside the EXE.

## Edit items

The left table shows the opened inventory. The central table contains the game catalog. The right card shows the description, ID, stack limit, owned quantity and input field. Values are **absolute**. Entering 10 when you have 3 sets the stack to 10.

Enter a whole number from 1 to the limit shown on the card. If the field is empty or outside that range, the editor keeps your input visible and asks you to correct it. To remove an item, use **Delete**. When you select several items, typing **1** explicitly sets each editable stack to one.

- **Add** an absent item by selecting it in the catalog, entering the quantity and clicking **Add to inventory** or pressing Enter.
- **Edit** a row in either table. Double-click to focus the quantity. Click **Set quantity** or press Enter.
- **Remove** inventory rows by selecting them and pressing Delete. The lower card button removes selected items you already have. Holding Delete does not repeat the action. After a batch removal, select the next item yourself.
- **Batch operations** use Ctrl+click for individual rows, Shift for ranges and Ctrl+A for all visible rows in the focused table. Set one quantity and click **Apply**. The lowest editable stack limit applies. Read-only entries are skipped. A batch forms one undo step.
- **Search** by name or category in either language, or by ID. Try `Tear Balm`, `тиар` or `0501`. The magnifier above the inventory toggles its own search. Click a column header to sort. Numbered chapters sort in reading order. The **Other** menu includes food, materials and key items.
- **Favorites** are stored separately per game. The star on the item card toggles favorites for selected rows. The catalog star filters them.
- **RU / EN** switches item names and descriptions, both tables, change reviews, comparisons and CSV export. The Russian translation was written for this editor. Hover over a Russian title or description to see the English original. The games reuse icons, and some names refer to multiple IDs with different effects.

### Gray rows in the 3rd

The catalog shows 668 editable items by default. To inspect the 34 additional entries, open the gear menu and enable **Show read-only items in the catalog**. The setting persists across sessions. The item card explains why an entry is locked. For example, sepith markers do not store balances and `NON_ITEM` marks an unused entry.

Existing inventory entries stay visible. The editor will not add or remove protected items, including in batches. Hiding a catalog row preserves its favorite status.

**Changes** lists the net differences from the opened file. Up to 100 operations can be undone or redone before saving, including a reset. Settings also provides inventory comparison, CSV export and access to the backup directory.

## Write and restore

**Save a copy** suggests an unused local `SVDATnnn.SAV` number and refuses to replace an existing file. Your open source file and the staged changes stay in place. Open the copy to continue editing it. After successfully writing a copy, you can discard the staged changes to the original when closing. The editor reserves the number of the open slot even if its file disappears. If all numbers from 001 to 999 are in use, it suggests a separate file such as `inventory-copy.sav`. To use that file in the game later, open it in the editor and save a copy to a free numbered slot.

**Save** opens a review with the path and the item changes. You can copy the full path, even when it is shortened on screen. The editor checks the original file, writes and verifies a backup, then rechecks the file identity and contents before replacing it atomically. If the slot was changed, replaced or deleted, use **Ctrl+Shift+S** to keep your edits in a separate copy. The editor locks the slot against simultaneous writes from other editor windows. The game and Steam can still write to it. If the editor cannot safely create a backup, it cancels the overwrite. Choose **Save a copy** and select a different location to keep your changes.

A manual backup contains the original bytes as opened. Backups are in `%LOCALAPPDATA%\Trails in the Sky Trilogy Inventory Editor\Backups\<game>`. To restore one, select the game, open the `.bak` file and press Ctrl+Shift+S. Try the restored copy in a new slot. Archives cannot be overwritten in place.

| Game | Local folder under `%USERPROFILE%\Saved Games\FALCOM` | Steam under `userdata\<profile>\251150\remote` |
|---|---|---|
| FC | ED6 | FC |
| SC | ED_SORA2 | SC |
| the 3rd | ED_SORA3 | TC |

Discovery also checks redirected Saved Games folders, FALCOM in AppData, game-specific Steam IDs and the last selected directory. The game rotates `AutoN.sav` files. Use a manual slot for a lasting copy. A new file placed directly in Steam's `remote` directory may be invisible to the game. A free local slot above all occupied numbers worked in the tested Steam versions. The [developer describes this workflow](https://steamcommunity.com/app/251150/discussions/0/490123938434328828/). The editor never manages Cloud or changes sync settings.

## Scope and compatibility

The supported layouts belong to the three original PC games. Remakes, console editions and files of other sizes are unsupported. Only inventory records are changed. Characters, equipped items, levels, story state, money and sepith balances remain unchanged. Changing key items out of sequence can still affect progression.

The editor reserves one terminator in a verified range of 1,024 entries. The actual engine capacity is unconfirmed. Stack limits come from game tables. Existing over-limit amounts are preserved when other stacks change. Unknown IDs and 34 reserved or uncertain entries in the 3rd are read-only.

Tested on Windows 11 x64 with the three original English Steam games (DX9). GOG builds, Windows 10 and Steam Cloud transfers between computers remain untested.

### New Game+ (NG+)

**FC, SC and the 3rd support inventory editing in New Game+.** Start NG+ in the game using its own Clear Data, then save to a regular slot. Open that slot in the editor. Use **Ctrl+Shift+S** to try your changes in a separate copy and keep the original.

Each game loaded the edited copy, wrote a new save and loaded it again after a restart. All 354 inventory entries matched the expected item IDs and quantities.

- **FC** — All 148 entries matched. We also checked the changes in the inventory menu.
- **SC** — All four entries matched, including three items added before the scripted handover. We did not test what happens to those items at the later handover.
- **The 3rd** — The game locks the Items tab early on the Lusitania. We verified all 202 entries in the save written by the game.

## Shortcuts

| Keys | Action |
|---|---|
| Ctrl+O / Ctrl+L | Open file / find saves |
| Ctrl+F | Search catalog |
| Enter / Delete | Focus or apply quantity / remove from inventory |
| Tab / Shift+Tab | Leave a table without changing the selected items |
| Ctrl+Z / Ctrl+Y | Undo / redo |
| Ctrl+B | Back up original |
| Ctrl+S / Ctrl+Shift+S | Review and save / create separate copy |
| F1 | About |

## Build from source

On Windows x64, install CPython 3.12 x64 with the `py` launcher. Run `build.bat` from the source project. It creates a local virtual environment, installs dependencies, runs tests, builds the executable using PyInstaller and checks the binary in a temporary profile. The build places a single EXE in `dist`. The source ZIP and `SHA256SUMS.txt` go to `artifacts`, with paths relative to the project root. Setting `SKY_STEAM_COMMON` for a build requires all three games in that library. With the variable unset, the build tests operation without local game data.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe main.py --game fc
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe main.py --self-test
.\.venv\Scripts\python.exe scripts\validate_saves.py "D:\Copies\Sky"
```

The last command expects folders named `FC`, `SC`, `TC` containing save copies. Use the same root for `SKY_TEST_SAVES` and set `SKY_STEAM_COMMON` to a Steam `steamapps\common` directory for optional checks. External data tests skip when their inputs are unavailable. `SKY_EDITOR_HOME` selects an isolated editor profile. Catalog regeneration is documented in `docs/CATALOG.md`.
