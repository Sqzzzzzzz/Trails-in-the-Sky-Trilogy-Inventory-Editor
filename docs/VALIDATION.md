# Validation / Проверка редактора

**GitHub v1.0.0 · 13 December 2026 · Windows 11 x64 · Python 3.12.10 · PySide6 6.12.1**

## English

All 252 automated tests passed with copies of real saves and local installations. The independent reviewer also ran the suite in an isolated source folder. The optional tests skip on machines without their external inputs. No save files or full game data are included.

| Game / Игра | Files / Файлы | Inventory rows / Записи | Item texts / Тексты | Icon tiles / Иконки |
|---|---:|---:|---:|---:|
| FC | 156 | 25,417 | 366 | 23 |
| SC | 60 | 8,820 | 661 | 31 |
| the 3rd | 74 | 8,766 | 702 | 39 |
| **Total / Всего** | **290** | **43,003** | **1,729** | **93** |

- Save diagnostics covered 55 local copies and 235 [reference saves](https://github.com/MartinF99/Falcom-saves/tree/6592c23ea8ef7de36a359517c775318845f02e8e/Saved%20Games/Falcom). Unedited files round-tripped exactly. Targeted quantity, addition and deletion checks compared the expected bytes, including every byte outside the edit. The fixtures include seven empty inventories and 33 SC saves with a pre-existing stack of 999. Eight pairs of saves reproduced the observed inventory changes exactly.
- The runtime reader matched all 1,729 English name and description pairs against a separate offline import. The graphics matched all 1,572,864 decoded reference bytes. All 12 original game archives and indexes retained their hashes.
- Qt checks covered 3,458 localized cards, 55 copies, pending quantities, language and source changes, undo, backups and saving new copies. Another 250 dialog checks covered scaling and long paths. The review found two edge cases involving partially translated tables and incomplete installations. Both fixes have regression tests.
- A translation patch can change individual names or descriptions. Synthetic Windows-1251 and UTF-8 archives tested that behavior. We did not test a particular community translation.

## Русский

Все 252 автоматических теста прошли с копиями сохранений и установленными играми. Независимый рецензент повторил проверку в отдельной папке исходников. При отсутствии внешних данных соответствующие тесты пропускаются. Сохранения и полные игровые таблицы в пакет не входят.

- Диагностика охватила 55 локальных и 235 эталонных сохранений. Чтение и запись без правок сохранили каждый байт. При добавлении, удалении и изменении количества проверялись ожидаемые данные и все байты вне правки. В выборке были семь пустых инвентарей и 33 сохранения SC с исходным запасом 999 единиц. На восьми парах файлов воспроизведены точные изменения инвентаря.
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

Clear Data passed file-level tests. Confirmed NG+, GOG releases, Windows 10 and Steam Cloud transfers between computers remain unverified.  
Файлы Clear Data проверены на уровне данных. Не проверены подтверждённые NG+, GOG, Windows 10 и синхронизация Steam Cloud между ПК.

[Inventory layout / Формат](FORMAT.md) · [Catalog / Каталог](CATALOG.md)
