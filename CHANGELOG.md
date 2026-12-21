# Trails in the Sky Trilogy Inventory Editor

## [1.0.4](https://github.com/Sqzzzzzzz/Trails-in-the-Sky-Trilogy-Inventory-Editor/releases/tag/v1.0.4) · 2026-12-21

### English

- Added optional startup checks and a manual **Settings → Updates** action. The editor shows localized changes and download size before you decide. You can defer an update or cancel a download.
- The standalone Windows EXE verifies the signed release notes, version, file size and SHA-256. After download it tests the candidate and replaces the EXE in place, keeping a recovery copy until the new window opens. Pending edits block installation.
- Fixed overlapping checks after repeated cancellation, buttons outside the screen, and cleanup after a failed or interrupted update. The startup preference survives settings changes made in 1.0.0–1.0.3.
- Reused the rendered skyline when switching games and languages. The editor checks the original SVG and display scale before reuse.

### Русский

- Добавлены отключаемая проверка при запуске и ручная проверка в разделе **Настройки → Обновления**. Перед скачиванием редактор показывает список изменений на выбранном языке и размер файла. Установку можно отложить, а скачивание отменить.
- Однофайловый EXE проверяет подпись описания выпуска, версии, размера и SHA-256. После загрузки редактор тестирует новую сборку, заменяет EXE и хранит копию до открытия нового окна. Несохранённые правки блокируют установку.
- Исправлены одновременные запросы при быстрой отмене, выход кнопок за границы экрана и ошибки очистки после сбоя установки. Настройка проверки сохраняется при записи параметров из 1.0.0–1.0.3.
- При смене игры или языка редактор повторно использует отрисованный силуэт города, проверяя исходный SVG и масштаб экрана.

## [1.0.3](https://github.com/Sqzzzzzzz/Trails-in-the-Sky-Trilogy-Inventory-Editor/releases/tag/v1.0.3) · 2026-12-19

### English

- Holding Delete now removes the selection once. Removing a batch or the last visible match in a filter no longer targets an unrelated item for the next click.
- The editor checks its profile, icon cache and backup folders for redirects before use. If a verified backup cannot be created, the original save stays in place. Use **Ctrl+Shift+S** to keep a separate copy.
- Copy suggestions reserve the open slot even if the source disappears. Numbers with extra leading zeros count as the same slot. If all 999 numbers are taken, the editor suggests an unused filename.
- Damaged preferences no longer trigger an unexpected automatic load. The editor keeps valid settings and favorites when the auto-open option is invalid.
- Added checks for mismatched item names, invalid translations and damaged item tables. When multiple installations are detected, the icon cache follows the selected installation.
- Resizing keeps your place in the list. Tab leaves a table without changing the selection. Keyboard focus is easier to see, long paths keep their filenames visible and lengthy error messages fit on smaller screens.
- Returning to a game reuses its decoded banner and logo. The editor still checks the image data on each load. Clicking an item refreshes its card once.

### Русский

- Удержание Delete удаляет выделенные предметы один раз. После удаления группы или последнего видимого совпадения в фильтре повторный щелчок больше не затрагивает посторонний предмет.
- Редактор проверяет папки профиля, кэша и резервных копий на перенаправление. Если создать и проверить резервную копию не удалось, исходный файл остаётся на месте. Сохраните правки отдельно через **Ctrl+Shift+S**.
- При выборе номера для копии учитывается открытый слот, даже если файл исчез. Дополнительные нули в начале номера не создают новый слот. Когда заняты все 999 номеров, редактор предлагает свободное имя файла.
- Повреждённые настройки больше не вызывают неожиданную автозагрузку. При ошибке в параметре автозагрузки сохраняются избранное и остальные корректные настройки.
- Добавлены проверки соответствия названий предметам, переводов и целостности игровых таблиц. Если найдено несколько установок, кэш иконок соответствует выбранной папке.
- При изменении размера окна сохраняется положение списка. Tab переводит фокус из таблицы без смены выделения. Фокус лучше виден, в длинных путях сохраняется имя файла, а сообщения об ошибках помещаются на небольших экранах.
- При возвращении к игре редактор повторно использует уже загруженные баннер и логотип. Проверка данных при каждом чтении сохранена. Щелчок по строке обновляет карточку один раз.

## [1.0.2](https://github.com/Sqzzzzzzz/Trails-in-the-Sky-Trilogy-Inventory-Editor/releases/tag/v1.0.2) · 2026-12-13

### English

- Fixed a batch edit that could turn an empty field or zero into 1, or truncate 100 to 10. Invalid quantities stay visible for correction. Changing focus, language or window size keeps the input with its selection.
- Typing 1 explicitly now counts as an edit. The arrows use the number shown in the field. In SC, editing another item preserves an existing stack of 999. One step down on that stack sets it to 99.
- Overwriting checks the identity and contents of the source file again before replacement. If the file changed or disappeared, you can still save a separate copy. Dragging a file into the editor with Shift no longer requests a move.
- Multiple windows merge changes to favorites and settings. Temporary read failures no longer cause the editor to overwrite preferences with defaults.
- Improved checks for invalid item IDs, stack limits and mismatched descriptions. Fixed clipped slot details, long paths and stale previews.

### Русский

- При массовой правке пустое поле или ноль могли превратиться в 1, а 100 — в 10. Теперь редактор оставляет ошибочное значение на экране для исправления. При смене фокуса, языка или размера окна ввод остаётся связан с выбранными предметами.
- Явно введённая единица учитывается при сохранении. Стрелки меняют видимое число. В SC запас в 999 единиц сохраняется при правке другого предмета. Одно нажатие стрелки вниз для такого запаса устанавливает 99.
- Перед заменой редактор повторно проверяет, что исходный файл и его содержимое остались прежними. Если файл изменился или исчез, правки можно записать в отдельную копию. При перетаскивании файла с Shift редактор больше не запрашивает его перемещение.
- При работе в нескольких окнах изменения избранного и настроек объединяются. Временная ошибка чтения больше не приводит к перезаписи настроек значениями по умолчанию.
- Усилена проверка ID, лимитов и соответствия описаний предметам. Исправлены обрезанные сведения о слоте, отображение длинных путей и зависший предпросмотр.

## [1.0.1](https://github.com/Sqzzzzzzz/Trails-in-the-Sky-Trilogy-Inventory-Editor/releases/tag/v1.0.1) · 2026-12-13

### English

- Each game now has its own banner. All three illustrations and logos are built into the Windows EXE and work offline without Steam.
- The banner adapts to the window and display scale. Its caption switches between English and Russian. The README shows all three games with the new design.
- The build verifies the six images and checks that every game can display its banner. Save formats, inventory editing and profile locations are unchanged.

### Русский

- У каждой игры появился свой баннер. Все три иллюстрации и логотипы встроены в EXE и отображаются без Steam и интернета.
- Баннер подстраивается под размер окна и масштаб экрана. Подпись переключается между русским и английским. В README обновлены скриншоты всех трёх игр.
- При сборке проверяются все шесть изображений и показ баннера в каждой игре. Форматы сохранений, редактирование инвентаря и расположение профиля остались прежними.

## [1.0.0](https://github.com/Sqzzzzzzz/Trails-in-the-Sky-Trilogy-Inventory-Editor/releases/tag/v1.0.0) · 2026-12-13

### English

First GitHub release for the original Windows versions of FC, SC and the 3rd.

- A single x64 executable with English and Russian interfaces, manuals and notices.
- Automatic discovery of local saves, Steam Cloud copies and game installations.
- Original names, descriptions and icons from installed games, plus a built-in catalog for offline editing.
- Bilingual search, categories, sorting, favorites, batch editing and quantity limits.
- Undo, redo, inventory comparison, CSV export, verified backups and saving to a new slot.
- Protected entries remain read-only. Save writes are restricted to inventory records.

### Русский

Первый выпуск на GitHub для оригинальных ПК-версий FC, SC и the 3rd.

- Один EXE для Windows x64 с русским и английским интерфейсом, руководствами и лицензиями.
- Автопоиск локальных сохранений, копий Steam Cloud и установленных игр.
- Оригинальные названия, описания и иконки из игр. Для работы без установки игры предусмотрен встроенный каталог.
- Двуязычный поиск, категории, сортировка, избранное, массовые правки и проверка количества.
- Отмена и повтор, сравнение инвентарей, экспорт CSV, проверенные резервные копии и запись в новый слот.
- Служебные записи защищены. В сохранении меняются только записи инвентаря.
