<div align="center">

<img src="docs/screenshots/orbment.png" width="92" alt="Winged orbment">

# Trails in the Sky Trilogy Inventory Editor

**FC　·　SC　·　the 3rd**

A bilingual inventory editor for the original PC trilogy.  
Двуязычный редактор инвентаря для оригинальной трилогии на ПК.

<kbd>Windows x64</kbd>　<kbd>v1.0.4</kbd>　<kbd>EN / RU</kbd>　<kbd>New Game+</kbd>　<kbd>Offline editing</kbd>

### [Download EXE · Скачать EXE](https://github.com/Sqzzzzzzz/Trails-in-the-Sky-Trilogy-Inventory-Editor/releases/download/v1.0.4/Trails-in-the-Sky-Trilogy-Inventory-Editor-v1.0.4-x64.exe)

[English](#english)　·　[Русский](#русский)　·　[Release notes / О выпуске](https://github.com/Sqzzzzzzz/Trails-in-the-Sky-Trilogy-Inventory-Editor/releases/tag/v1.0.4)

</div>

[![Trails in the Sky FC — English inventory, item list and original Tear Balm card](docs/screenshots/fc-en.png)](docs/screenshots/fc-en.png)

## English

Find an item, check what it does in the selected game, and set the quantity you want. The same item can work differently across the trilogy. For example, **Tear Balm** restores 200 HP in FC, 800 HP in SC and 2,000 HP in the 3rd.

**New Game+ (NG+) saves are supported in FC, SC and the 3rd.** Open a save from your NG+ playthrough and edit it like any other slot. All three Steam games loaded the edited saves, saved them to new slots and loaded those slots again after a restart. In SC, the test covered the opening sequence before the scripted item handover. [See the results for each game](docs/VALIDATION.md#new-game).

### New in 1.0.4 · In-app updates

**Coming from 1.0.0–1.0.3 or the build labeled 1.1.0?** Download 1.0.4 once using the link above. For future releases, the editor shows the changes and download size at startup. Choose **Update** to download, verify and restart, or **Later** to keep working. You can cancel a download.

Use **Settings → Updates** to check manually or turn off automatic checks. Save or undo pending edits before installing. The inventory editor works offline. Update requests to GitHub contain no save data.

[Update guide](README_EN.md#updates) · [All changes](CHANGELOG.md) · [Test results](docs/VALIDATION.md)

### First edit

1. Close the game and let Steam finish syncing. Run the [single Windows executable](https://github.com/Sqzzzzzzz/Trails-in-the-Sky-Trilogy-Inventory-Editor/releases/download/v1.0.4/Trails-in-the-Sky-Trilogy-Inventory-Editor-v1.0.4-x64.exe). Python and Qt are included.
2. Select **FC**, **SC** or **the 3rd**. Check the slot, date and play time. You can also use **Find saves**, open a file, or drop a save onto the window.
3. Search for `Tear Balm`, `тиар` or `0501`. Select the item, enter the **final quantity** and press **Enter**.
4. Review **Changes**. Press **Ctrl+Shift+S** to try your edit in a new slot. Load that copy in the game to check the result.

### What you can do

- **Edit individual stacks or batches.** Use Ctrl or Shift to select rows. Undo and redo up to 100 operations, including batch edits.
- **Browse the full catalog.** Search in either language, sort by name or ID, filter categories and keep separate favorites for each game.
- **Switch games offline.** The single EXE includes each game’s original banner and logo.
- **Read the game's item text and icons.** The app detects local Steam libraries. Use **Settings → Item text and icons** to check the source, select a folder or refresh it. Without a compatible installation, the editor uses short descriptions and category icons.
- **Check a save before writing.** Compare inventories, export CSV and review the exact quantity changes. Overwriting a slot creates a verified backup and checks whether the source changed.

Only inventory records are edited. Character data, equipped gear, levels, story flags, mira and sepith balances stay untouched. **Changing quest items out of sequence can still affect progression.** Remakes and console saves are unsupported.

[English guide](README_EN.md) · [Backup and restore](README_EN.md#write-and-restore) · [Build from source](README_EN.md#build-from-source)

## Русский

Найдите предмет, проверьте его действие в выбранной игре и укажите нужное количество. Один и тот же предмет может работать по-разному. Например, **бальзам «Тиар»** восстанавливает 200 HP в FC, 800 HP в SC и 2 000 HP в the 3rd.

**Сохранения «Новой игры+» (NG+) поддерживаются в FC, SC и the 3rd.** Откройте сохранение из повторного прохождения и редактируйте его как обычный слот. Все три Steam-версии загрузили изменённые сохранения, записали их в новые слоты и снова загрузили после перезапуска. В SC проверили начало игры до сюжетной выдачи перенесённых предметов. [Результаты по каждой игре](docs/VALIDATION.md#new-game).

[![Trails in the Sky SC — русские названия, фильтр кварцев и избранное](docs/screenshots/sc-ru.png)](docs/screenshots/sc-ru.png)

### Новое в 1.0.4 · Обновления из редактора

**У вас 1.0.0–1.0.3 или сборка с номером 1.1.0?** Один раз скачайте 1.0.4 по ссылке вверху. При выходе следующих версий редактор покажет при запуске список изменений и размер файла. Нажмите **Обновить**, чтобы скачать и проверить выпуск и перезапустить редактор, или **Позже**, чтобы продолжить работу. Загрузку можно отменить.

В разделе **Настройки → Обновления** можно проверить версию вручную или отключить автоматическую проверку. Перед установкой сохраните или отмените правки. Для редактирования инвентаря интернет не требуется. Запросы к GitHub не содержат данных сохранений.

[Как обновиться](README_RU.md#обновления) · [Все изменения](CHANGELOG.md) · [Результаты проверок](docs/VALIDATION.md)

### Первая правка

1. Закройте игру и дождитесь завершения синхронизации Steam. Запустите [EXE для Windows](https://github.com/Sqzzzzzzz/Trails-in-the-Sky-Trilogy-Inventory-Editor/releases/download/v1.0.4/Trails-in-the-Sky-Trilogy-Inventory-Editor-v1.0.4-x64.exe). Python и Qt уже включены.
2. Выберите **FC**, **SC** или **the 3rd**. Проверьте номер слота, дату и время в игре. Можно воспользоваться автопоиском, открыть файл вручную или перетащить сохранение в окно.
3. Введите `тиар`, `Tear Balm` или `0501`. Выберите предмет, укажите **итоговое количество** и нажмите **Enter**.
4. Откройте **Изменения**. Нажмите **Ctrl+Shift+S**, чтобы записать копию в свободный слот. Загрузите её в игре и проверьте результат.

### Возможности

- **Правка одного или нескольких предметов.** Выделяйте строки с помощью Ctrl и Shift. Можно отменить и повторить до 100 действий, включая массовые правки.
- **Полный каталог.** Поиск работает на обоих языках. Доступны сортировка по названию и ID, фильтры категорий и отдельное избранное для каждой игры.
- **Переключение игр без интернета.** Баннеры и логотипы всех трёх игр встроены в EXE.
- **Названия, описания и иконки из игры.** Редактор сам находит библиотеки Steam. В разделе **Настройки → Тексты и иконки** можно проверить источник, выбрать папку или обновить данные. Без совместимой установки остаются краткие описания и значки категорий.
- **Проверка перед записью.** Можно сравнить два инвентаря, экспортировать CSV и просмотреть изменения количества. При замене слота редактор проверяет исходный файл и создаёт резервную копию.

Редактор меняет только инвентарь. Данные персонажей, надетые вещи, уровни, сюжетные флаги, мира и сепит остаются без изменений. **Выдача и удаление квестовых предметов вне нужной главы могут повлиять на прохождение.** Ремейки и консольные сохранения не поддерживаются.

[Русское руководство](README_RU.md) · [Резервные копии и восстановление](README_RU.md#запись-и-восстановление) · [Сборка из исходников](README_RU.md#разработка-и-сборка-из-исходников)

## The 3rd · Gallery / Галерея

| Batch edit / Массовая правка | Accessories / Аксессуары |
|:---:|:---:|
| [![Five selected items in the English catalog](docs/screenshots/3rd-en.png)](docs/screenshots/3rd-en.png) | [![Карточка аксессуара в русской версии](docs/screenshots/3rd-ru.png)](docs/screenshots/3rd-ru.png) |

## Compatibility / Совместимость

| Original PC release / Игра | Catalog / Каталог | Editable / Доступно | Local saves / Локальные слоты |
|---|---:|---:|---|
| Trails in the Sky FC | 366 | 366 | `FALCOM\ED6` |
| Trails in the Sky SC | 661 | 661 | `FALCOM\ED_SORA2` |
| Trails in the Sky the 3rd | 702 | 668 | `FALCOM\ED_SORA3` |

The 3rd has 34 read-only entries. Reveal them in Settings. Existing entries always remain visible in your inventory.  
В the 3rd есть 34 защищённые записи. Их можно показать в настройках. В самом инвентаре уже имеющиеся записи видны всегда.

Tested on Windows 11 x64 with the three English Steam releases. The EXE has no Windows Authenticode signature. The built-in updater verifies a separate publisher signature and the EXE’s SHA-256.

Проверено на Windows 11 x64 с тремя английскими Steam-версиями. У EXE нет подписи Windows Authenticode. При обновлении редактор проверяет отдельную подпись издателя и SHA-256 файла.

[Validation / Проверки](docs/VALIDATION.md) · [Save format / Формат](docs/FORMAT.md) · [Catalog / Каталог](docs/CATALOG.md) · [Changelog / История](CHANGELOG.md)

## Credits / Авторы и источники

Based on [Sqzzzzzzz's Cold Steel IV Inventory Editor](https://github.com/Sqzzzzzzz/Cold-Steel-IV-Save-Editor). Save layouts were checked against [Stormwave/SaveEditor](https://github.com/Stormwave/SaveEditor) and real save samples. The Python adapters were written separately.

За основу взят интерфейс редактора Cold Steel IV. Форматы сверены с проектом Stormwave и реальными сохранениями. Для трилогии написаны отдельные адаптеры на Python.

Unofficial fan project. The [MIT license](LICENSE) covers the editor code. Game names, artwork and texts belong to their respective owners.  
Неофициальный проект. Лицензия MIT распространяется на код редактора. Права на названия, изображения и тексты игр сохраняются за их владельцами. [Notices / Лицензии](NOTICES.md)
