# Validation / Проверка редактора

**Windows 11 x64 · Python 3.12.10 · PySide6 6.12.1**

## 1.0.4 · 21 December 2026

**542 automated tests passed.** The save adapters and formats are unchanged. All 300 copies (159 FC, 64 SC, 77 the 3rd) matched byte for byte without edits. Targeted edits across 44,063 inventory entries preserved every byte outside the expected changes. The sample included ten NG+ files. [In-game tests](#new-game) were performed for 1.0.0. This release was tested on existing save copies.

- Checked the English and Russian update dialogs, startup and manual checks, cancellation, offline behavior, retries, invalid metadata, incorrect signatures and hashes, locked files, rollback and opt-out across versions. The update test uses a local earlier build with the updater enabled. Published versions 1.0.0–1.0.3 cannot initiate an update.
- The migration test reopened 13 saves and 52 backups from versions 1.0.0–1.0.3. We also exercised 48 Qt editing scenarios with and without game archives.
- On one Windows 11 PC, the median time to switch games in a warmed-up Qt window fell from 54.11 to 44.16 ms over 60 switches per variant. Switching languages took 36.61 ms instead of 45.57 ms. The banner matched in all 96 pixel comparisons. Private memory after the run grew by about 2 MiB. Measurements were taken from source.

**Пройдены 542 автоматических теста.** Адаптеры и форматы сохранений не менялись. Без правок все 300 копий (159 FC, 64 SC, 77 the 3rd) совпали с оригиналами побайтно. При точечных правках 44 063 записей инвентаря сохранились все байты за пределами ожидаемых изменений. Выборка включала десять файлов NG+. [Проверки в самих играх](#new-game) проводились для 1.0.0. В этом выпуске использовали существующие копии сохранений.

- Проверены русское и английское окна обновления, проверка при запуске и вручную, отмена, работа без сети, повторные запросы, неверные данные выпуска, подписи и хеши, блокировка файлов, откат и сохранение отказа от автопроверки при смене версий. Для проверки перехода использована локальная сборка с меньшим номером и встроенным обновлением. В опубликованных 1.0.0–1.0.3 этой функции нет.
- При переходе между версиями открыты 13 сохранений и 52 резервные копии из 1.0.0–1.0.3. Дополнительно проверены 48 сценариев редактирования в Qt с игровыми архивами и без них.
- На одном компьютере с Windows 11 при повторном переключении игр медианное время сократилось с 54,11 до 44,16 мс за 60 переходов на вариант. При смене языка время сократилось с 45,57 до 36,61 мс. Все 96 пар изображений баннера совпали попиксельно. Расход памяти после прогона вырос примерно на 2 МиБ. Измерения выполнены при запуске из исходников.

## 1.0.3 · 19 December 2026

**420 automated tests passed**, including 74 additional cases since 1.0.2. The save formats are unchanged.

| Game / Игра | Save copies / Копии | NG+ | Inventory entries / Записи |
|---|---:|---:|---:|
| FC | 159 | 3 | 25 861 |
| SC | 64 | 4 | 8 830 |
| the 3rd | 77 | 3 | 9 372 |
| **Total / Всего** | **300** | **10** | **44 063** |

Unedited saves matched byte for byte. After adding, removing or changing items, all bytes outside the expected edits matched the originals. The 48 Qt scenarios covered English and Russian, all three games, regular and NG+ saves, with and without local game archives. The Windows EXE passed its self-test in both modes. We used copies of existing NG+ saves for this update. The [in-game checks](#new-game) were performed for 1.0.0.

In a paired Windows 11 test, switching back to a previously opened game took a median of 35.1 ms instead of 51.6 ms over 60 switches per version. Keeping decoded images in memory used about 11 MiB more after visiting all three games. These measurements cover the Qt interface running from source on one PC.

**Пройдены все 420 автоматических тестов**, включая 74 новых случая по сравнению с 1.0.2. Форматы сохранений остались прежними.

Без правок файлы совпали побайтно. После добавления, удаления и изменения количества предметов все байты за пределами ожидаемых правок совпали с оригиналами. В 48 сценариях Qt проверили русский и английский интерфейсы, обычные слоты и NG+ всех трёх игр с локальными игровыми архивами и без них. EXE прошёл самопроверку в обоих режимах. Для этого обновления использовали копии существующих сохранений NG+. [Проверки в играх](#new-game) проводились для версии 1.0.0.

При повторном переключении игр в Windows 11 медианное время сократилось с 51,6 до 35,1 мс за 60 переходов на каждую версию. После открытия всех трёх игр кэш изображений увеличил расход памяти примерно на 11 МиБ. Измерения проводились на одном компьютере при запуске интерфейса Qt из исходников.

## 1.0.2 · 13 December 2026

All **346 automated tests** passed, including 69 new checks. Diagnostics covered 300 save copies from FC (159), SC (64) and the 3rd (77), with 44,063 inventory entries in total. The set includes 10 files from the NG+ tests. Unedited saves matched byte for byte. After edits, every byte outside the expected changes matched the original.

The 24 Qt scenarios covered both languages, all three games, regular and NG+ slots, writing a copy, backup and restore, and rejection of incompatible files. The single EXE passed its self-test with the local game archives and with an empty library. The save layouts are unchanged. We did not repeat the in-game tests for this patch. The [in-game NG+ results](#new-game) below are from 1.0.0.

Пройдены все **346 автоматических тестов**, включая 69 новых проверок. Диагностика охватила 300 копий сохранений FC (159), SC (64) и the 3rd (77) с 44 063 записями инвентаря. В выборку вошли 10 файлов из проверок NG+. Без правок файлы совпали побайтно. После редактирования все байты за пределами ожидаемых изменений совпали с оригиналами.

В 24 сценариях Qt проверили оба языка, три игры, обычные слоты и NG+, запись копии, резервное копирование, восстановление и отказ при открытии несовместимых файлов. Однофайловый EXE прошёл самопроверку с локальными архивами игр и с пустой библиотекой. Форматы сохранений остались прежними. Для этого обновления игры повторно не запускали. [Результаты проверки NG+ в самих играх](#new-game) ниже относятся к версии 1.0.0.

## 1.0.1 · 13 December 2026

All **277 automated tests** passed. File diagnostics passed on the same 300 save copies with 44,063 inventory entries. The save adapters are unchanged. The in-game New Game+ results below are from 1.0.0.

The six bundled images passed SHA-256 and dimension checks. We compared the banner in the Windows UI with the games available and with game discovery disabled. All 54 pairs matched pixel for pixel across FC, SC and the 3rd, English and Russian, three window sizes (900×464, 1500×856, 2560×600) and three display scales (100%, 150%, 200%). The language, settings and help buttons remained accessible.

Пройдены все **277 автоматических тестов**. Диагностика прошла на тех же 300 копиях сохранений с 44 063 записями инвентаря. Адаптеры сохранений не изменились. Приведённые ниже результаты проверки «Новой игры+» в самих играх получены на версии 1.0.0.

Проверены размеры и SHA-256 шести встроенных изображений. В интерфейсе Windows сравнили баннеры с доступом к играм и с отключённым поиском установок. Все 54 пары совпали пиксель в пиксель. Проверили FC, SC и the 3rd, оба языка, три размера окна (900×464, 1500×856, 2560×600) и три масштаба (100%, 150%, 200%). Кнопки выбора языка, настроек и справки остались доступны.

## 1.0.0 · 13 December 2026

## New Game+

**FC, SC and the 3rd support New Game+ (NG+) saves in v1.0.0.** We started each original Steam DX9 game on Normal from its own Clear Data with all five carry-over options enabled. We skipped optional imports from earlier games. Each game loaded the edited copy, saved it to another slot and loaded that slot after a restart.

**Версия 1.0.0 поддерживает сохранения «Новой игры+» (NG+) в FC, SC и the 3rd.** В каждой оригинальной Steam-версии DX9 начали повторное прохождение на обычной сложности из её собственного файла Clear Data. Включили все пять параметров переноса и пропустили дополнительный импорт из предыдущих частей. Каждая игра загрузила изменённую копию, записала её в другой слот и снова загрузила этот слот после перезапуска.

| Game / Игра | Location / Локация | Tear Balm #501 | Matching entries / Совпало записей |
|---|---|---:|---:|
| FC | Bright Family House | 7 → 47 | 148 / 148 |
| SC | Castle – Garden Terrace | 0 → 48 | 4 / 4 |
| the 3rd | Lusitania | 26 → 49 | 202 / 202 |
| **Total / Всего** | | | **354 / 354** |

We made two edits per copy with the v1.0.0 editor core and changed the Tear Balm quantity in the released EXE. The editor changed only the expected inventory bytes. The games reordered new entries when saving, so we compared all item IDs and quantities. We also checked the inventory menus in FC and SC.

В каждой копии две правки внесли через программный модуль редактора 1.0.0, а количество бальзамов «Тиар» изменили в выпущенном EXE. Редактор изменил только ожидаемые байты инвентаря. При записи игры переставили новые предметы, поэтому мы сверили ID и количество каждого предмета. В FC и SC дополнительно проверили меню инвентаря.

- **SC** — We added three items before the scripted handover. We did not test whether they remain in the inventory after that event.  
  Три предмета добавили до сюжетной выдачи перенесённых вещей. Сохранятся ли добавленные предметы после самой выдачи, не проверяли.
- **The 3rd** — The Items tab is locked at this point on the Lusitania. We verified all 202 entries in the file written by the game.  
  На этом этапе пролога на «Лузитании» вкладка Items недоступна. Все 202 записи проверили в файле, который сохранила сама игра.

## English

All 252 automated tests passed with copies of real saves and local installations. The independent reviewer also ran the suite in an isolated source folder. The optional tests skip on machines without their external inputs. No save files or full game data are included.

| Game / Игра | Files / Файлы | Inventory rows / Записи | Item texts / Тексты | Icon tiles / Иконки |
|---|---:|---:|---:|---:|
| FC | 159 | 25,861 | 366 | 23 |
| SC | 64 | 8,830 | 661 | 31 |
| the 3rd | 77 | 9,372 | 702 | 39 |
| **Total / Всего** | **300** | **44,063** | **1,729** | **93** |

- All 300 files passed diagnostics. The original 55 local copies and 235 [reference saves](https://github.com/MartinF99/Falcom-saves/tree/6592c23ea8ef7de36a359517c775318845f02e8e/Saved%20Games/Falcom) were joined by 10 files from different stages of the three NG+ tests, including one SC autosave. Unedited files round-tripped exactly. Targeted quantity, addition and deletion checks compared the expected bytes, including every byte outside the edit. The fixtures include seven empty inventories and 33 SC saves with a pre-existing stack of 999. Eight pairs of saves reproduced the observed inventory changes exactly.
- The runtime reader matched all 1,729 English name and description pairs against a separate offline import. The graphics matched all 1,572,864 decoded reference bytes. All 12 original game archives and indexes retained their hashes.
- Qt checks covered 3,458 localized cards, 55 copies, pending quantities, language and source changes, undo, backups and saving new copies. Another 250 dialog checks covered scaling and long paths. The review found two edge cases involving partially translated tables and incomplete installations. Both fixes have regression tests.
- A translation patch can change individual names or descriptions. Synthetic Windows-1251 and UTF-8 archives tested that behavior. We did not test a particular community translation.

## Русский

Все 252 автоматических теста прошли с копиями сохранений и установленными играми. Независимый рецензент повторил проверку в отдельной папке исходников. При отсутствии внешних данных соответствующие тесты пропускаются. Сохранения и полные игровые таблицы в пакет не входят.

- Диагностику прошли все 300 файлов с 44 063 записями инвентаря. К исходным 55 локальным и 235 эталонным сохранениям добавили 10 файлов с разных этапов трёх проверок NG+, включая одно автосохранение SC. Чтение и запись без правок сохранили каждый байт. При добавлении, удалении и изменении количества проверялись ожидаемые данные и все байты вне правки. В выборке были семь пустых инвентарей и 33 сохранения SC с исходным запасом 999 единиц. На восьми парах файлов воспроизведены точные изменения инвентаря.
- Сверены 1 729 пар английских названий и описаний с отдельным импортом и 1 572 864 байта декодированной графики с эталоном. Контрольные суммы всех 12 исходных файлов игр совпали до и после проверки.
- Проверены 3 458 карточек на двух языках, 55 копий сохранений в Qt, ввод количества, смена языка и источника данных, отмена, резервирование и запись новых файлов. Для масштаба экрана и длинных путей выполнено 250 проверок диалогов. Исправлены ошибки с частичными переводами и неполными установками. Добавлены регрессионные тесты, повторный аудит пройден.
- Поддержка кириллицы в таблицах проверена на синтетических примерах Windows-1251 и UTF-8. Настоящие русификаторы отдельно не проверялись.

## In-game checks during development / Проверка в играх при разработке

The same inventory adapters were tested in the original Steam DX9 games before the GitHub release. The table shows separate local copies. The final EXE was checked separately from these earlier in-game trials.

На этапе разработки с теми же адаптерами загружали отдельные копии в оригинальных Steam-играх DX9. Проверка выпускного EXE проводилась отдельно от этих запусков игр.

| Game / Игра | Source copy / Копия | Test slot / Тестовый слот | Tear Balm #501 | Location / Локация |
|---|---|---|---|---|
| FC | Auto0.sav | SVDAT007.SAV | 7 → 37 | Grancel, West Block |
| SC | Auto0.sav | SVDAT012.SAV | 0 → 38 | Liber Ark Tunnels |
| the 3rd | Auto2.sav | SVDAT013.SAV | 26 → 39 | Giant Gate |

GOG releases, Windows 10 and Steam Cloud transfers between computers remain unverified.  
Версии GOG, Windows 10 и синхронизацию Steam Cloud между разными ПК не проверяли.

[Inventory layout / Формат](FORMAT.md) · [Catalog / Каталог](CATALOG.md)
