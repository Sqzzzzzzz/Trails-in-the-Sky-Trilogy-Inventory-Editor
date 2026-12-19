# Каталоги ПК-версий / PC item catalogues

| Game | Steam app | Steam build (English) | Named IDs | Editable | HD tiles |
| --- | ---: | ---: | ---: | ---: | ---: |
| FC | 251150 | 9572188 | 366 | 366 | 23 |
| SC | 251290 | 9572195 | 661 | 661 | 31 |
| the 3rd | 436670 | 9572202 | 702 | 668 | 39 |

## RU

При загрузке встроенного каталога редактор сверяет два значения SHA-256 в `sky_editor/catalog.py`. Первое проверяет ID и лимиты, второе — содержимое карточек, включая названия, описания и значки. Порядок полей JSON и строк каталога не влияет на результат. При повторном импорте проверьте изменения через `--out` до обновления эталонных значений. Новые данные с несовпадающей контрольной суммой не заменяют встроенный каталог.

Редактор сопоставляет точные английские имена со словарём `assets/names_ru.json`. В нём 1 119 вариантов для 1 729 строк. Перевод выполнен для редактора. Он не меняет игровые таблицы и сохранения. Для описаний отдельно сверяются игра, ID и первые 16 шестнадцатеричных цифр SHA-256 исходного текста. У бальзамов «Тиар» с ID 501 и 515 в the 3rd одинаковые названия, но разное действие.

Фильтр в настройках скрывает из каталога все строки с нулевым лимитом редактора. Он не отфильтровывает существующие записи из инвентаря. Позиции, помеченные как доступные только для просмотра, пропускаются при групповых правках. Причина ограничения указана в карточке. Выбор языка влияет на отображение, сортировку и CSV, а обе версии названия участвуют в поиске.

Имена и полные описания загружаются из установленной игры при запуске, смене части и обновлении ресурсов. FC использует ED6_DT02, SC и the 3rd — ED6_DT22. Временный кэш в памяти ограничен одной версией таблиц на игру. Перед повторным использованием сравниваются сжатые данные. Для отображения сверяются ID и структура, права на изменение и лимиты остаются заданными во встроенном каталоге. При несовместимых данных доступны краткие встроенные карточки. В исходных каталогах JSON хранится `source_hash` для сверки русских переводов.

Для оригинальных иконок читается элемент `H_ICON1._CH` из пары ED6_DT00 (FC) или ED6_DT20 (SC и the 3rd). В локальном `IconCache` сохраняются декодированные пиксели используемых ячеек. Кэш сверяется с SHA-256 источника и контрольной суммой пикселей. Атласов и кэша в сборке нет. Игры повторно используют одну картинку для группы предметов.

Импорт работает без сети и только читает игровые архивы. Команды для повторной проверки из корневой папки проекта приведены ниже. Для одной игры добавьте `--game fc`, `--game sc` или `--game 3rd`. Без `--out` обновляются только JSON с краткими карточками в `assets/catalog`. С `--out` выгружаются полные оригинальные описания и PNG для личной сверки. Исключайте такие выгрузки из Git.

```powershell
$env:SKY_STEAM_COMMON = 'D:\Steam\steamapps\common'
.\.venv\Scripts\python.exe scripts\catalog_import.py "$env:SKY_STEAM_COMMON" --out .work\catalog-check
.\.venv\Scripts\python.exe -m pytest -q tests\test_catalog_import.py
```

Игра определяет предел количества в поле `+30` записи предмета. В SC есть пределы 2, 3 и 5 наряду с 1 и 99. Нулевой `limit` в JSON означает запрет добавления. Для the 3rd таким образом показаны две книги и восемь меток сепита с исходным нулевым пределом, семь записей NON_ITEM, одиннадцать отладочных кварцев, четыре кварца для монстров и два спорных предмета. У ID 650, 651, 654 и 655 есть пометка Monster Only. Эти ID не встречались ни в одном из 74 проверенных сохранений the 3rd. Practice Weapon (1000) имеет признак 0x80 в the 3rd. У The Recluse (1466) тип равен нулю, несмотря на описание меча. Оба ID оставлены для просмотра. В FC и SC тип и предел Practice Weapon соответствуют игровым таблицам, а в образце FC этот предмет встречается в инвентаре.

Пропущены служебные ID 0 и 9999, пустые строки и прочерки. В FC исключены 40 конкретных японских тестовых записей, эффектов монстров и прототипов из списка `FC_INTERNAL`. В the 3rd исключены 28 записей с явными пометками о переносе или неиспользуемом слоте. Названия Earth Sepith у ID 990 и 993 сохранены как в исходной локализации. Для информационных меток сепита и The Recluse выбраны соответствующие по смыслу значки из игровых ресурсов, так как собственный тип иконки равен нулю. Редактор не изменяет баланс сепита.

Проверка 55 локальных и 235 [публичных сохранений](https://github.com/MartinF99/Falcom-saves/tree/6592c23ea8ef7de36a359517c775318845f02e8e) охватила 43 003 строки инвентаря до первого пустого слота. Все ID распознаны. Среди 33 публичных сохранений SC обнаружено количество 999 у Dumplings (982), хотя предел в таблице равен 99. В локальных образцах превышений нет. Сверка подтверждает соответствие наблюдаемых ID, но не гарантирует безопасность выдачи квестовых предметов вне их обычной главы.

## EN

The editor checks two SHA-256 digests in `sky_editor/catalog.py` when loading a bundled catalog. The first covers IDs and limits. The second covers the full cards, including names, summaries and icon indices. JSON field and row order do not affect the results. Use `--out` to review changes before updating the reference digests. A reimport with a mismatched digest leaves the bundled catalogs in place.

`assets/names_ru.json` maps 1,119 exact English titles to Russian names for 1,729 rows. The translation was written for this editor. An unfamiliar English name falls back to the original. Descriptions are matched separately by game, ID and the first 16 hexadecimal digits of the source SHA-256 checksum. For example, Tear Balm in the 3rd has different effects at IDs 501 and 515.

The visibility preference hides zero-limit catalog rows by default. It leaves existing inventory entries visible. Batch operations skip locked rows. Select a row to see the reason. The display language controls sorting and CSV export. Search considers both names.

The source is the locally installed English PC edition of each game. The key is the game code plus the numeric ID. Duplicate names remain separate. Names and descriptions use the English game text. These installations do not contain Russian tables. The games share icons between items of the same kind.

To regenerate locally, use the commands above with your own Steam library path. The Python importer needs Pillow and works offline. Optional `--game` values are `fc`, `sc` and `3rd`. Omitting `--out` regenerates only the JSON summaries in `assets/catalog`. An explicit output path exports the full original English text and PNG previews for private verification. Keep those exports out of Git. The tests use `SKY_STEAM_COMMON` to check the local Steam tables and icon pixels.

### Runtime resources

The selected installation supplies names and descriptions via ED6_DT02 (FC) or ED6_DT22 (SC and the 3rd). On startup, switching games and refresh, the reader validates table sizes, pointers, IDs, strings and editable metadata. It caches one decoded result per game in memory and checks the compressed bytes on every visit. External data only supplies display fields. The built-in records control limits and editability. Compatible Cyrillic text can override Russian labels independently for names and descriptions. Synthetic UTF-8 and Windows-1251 fixtures exercise partial translations. No specific fan patch is certified.

The application finds a compatible local game on startup and game selection. It reads the compressed icon member, fingerprints it with SHA-256 and caches the referenced tiles under `IconCache` in the user's profile. The pixel checksum is verified before use. If the member changes, the cache is regenerated. Without a local installation the editor uses category symbols. The executable and source package omit the game icon sheets and caches.

The preview uses a 96×96 intermediate image, cubic interpolation of premultiplied RGBA and limited edge sharpening. It renders to the current display scale. The source remains a 32×32 tile. No generated details replace the game artwork.

### Table layout and decisions

- The importer reads the 36-byte LB DIR entries following the 16-byte header. It decodes the selected ED6 mode 2 frames from the paired DAT file. All table pointers are little-endian 16-bit byte offsets.
- FC uses ED6_DT02 for item data. SC and the 3rd use ED6_DT22. In FC and SC, T_ITEM contains 36-byte records, and T_ITEM2 supplies name and description pointers. The numeric ID at offset 0 must match the pointer index. In the 3rd, T_ITEM and T_ITEM2 instead pair with T_ITTXT and T_ITTXT2 respectively. Each text record begins with an explicit 32-bit ID, checked against its numeric counterpart. Record offsets are not assumed to be sequential in ID order.
- The flags, kind and stack limit are at offsets 2, 4 and 30. A zero catalogue limit is read-only. In the 3rd this includes ten zero-limit records, seven NON_ITEM placeholders, eleven debug quartz, four Monster Only effects (650, 651, 654 and 655, absent from all 74 sampled the 3rd saves), Practice Weapon (1000, flag 0x80) and The Recluse (1466, missing item kind). Blank slots, Japanese FC prototype and monster-only records, and 28 explicitly unused or moved dishes in the 3rd are excluded. SC item 91 is present in the installed game and local saves, although missing in the comparison project. The duplicated Earth Sepith source label at 990 and 993 is retained.
- CP932 text is trimmed and in-game line breaks are decoded. Inline element markers become readable labels. The HD source is H_ICON1._CH in ED6_DT00 (FC) or ED6_DT20 (SC and the 3rd). The importer decodes the used 32×32 ARGB4444 tiles on the original 16-column grid. For regular items, all three games use the original kind byte at offset 4 directly as the tile index. In the English FC build this maps Daedalus Arm to 8, Strega boots to 12, Tear Balm to 14 and Guild Referral to 16. T_QUARTZ provides the element at offset 2 for each quartz record, cross-checked against the item ID minus 600. Informational sepith labels and The Recluse have no native kind, so they use representative tiles from the game sheet.
- All 43,003 inventory rows in 290 sampled saves had known IDs. The only observed over-limit stack was Dumplings (982) at 999 in 33 public SC saves. Its game-table limit is 99. Sample coverage cannot establish that every quest item is appropriate in every chapter.

### References and rights / Источники и права

[LB-ARK archive notes](https://github.com/Aureole-Suite/LB-ARK#background-how-archives-work) and [Aureole](https://github.com/Kyuuhachi/Aureole/tree/658c8efc365069d0d11bb3608b3fbd1c1294df0c) were consulted for archive, frame and pixel formats. [Stormwave SaveEditor](https://github.com/Stormwave/SaveEditor/tree/68ec0b794d3a4e304f55a72b33537fa6f5fbbda2/public/modules) was used to compare IDs and icon conventions. The importer is independent Python code. It does not import third-party project tables, source files or PNGs.

Права на игровые тексты и изображения сохраняются за их владельцами. Не включайте частные выгрузки из игр в пакет.

Game texts and images remain the property of their owners. Keep private exports out of distribution packages.
