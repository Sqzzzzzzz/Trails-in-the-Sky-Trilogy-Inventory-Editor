"""UI text. The installed games supply item names and descriptions separately."""

TEXT = {
    "updates": ("Обновления", "Updates"),
    "up_title": ("Обновление редактора", "Editor update"),
    "up_check": ("Проверяем обновления на GitHub…", "Checking GitHub for updates…"),
    "up_auto": ("Проверять обновления при запуске", "Check for updates at startup"),
    "up_current": ("У вас последняя версия", "You’re up to date"),
    "up_available": ("Доступна версия {v}", "Version {v} is available"),
    "up_details": ("Установлена {v}   ·   Windows x64", "Installed version {v}   ·   Windows x64"),
    "up_size": ("{n} МБ", "{n} MB"),
    "up_later": ("Позже", "Later"),
    "up_install": ("Обновить", "Update"),
    "up_notes": ("Что изменилось", "What’s new"),
    "up_hint": (
        "После установки редактор перезапустится автоматически.",
        "The editor will restart automatically after installation.",
    ),
    "up_unsaved": (
        "Сохраните или отмените правки, затем откройте «Настройки → Обновления».",
        "Save or undo your edits, then open Settings → Updates.",
    ),
    "up_source": (
        "Автоустановка доступна в однофайловой версии для Windows.",
        "Automatic installation is available in the standalone Windows EXE.",
    ),
    "up_privacy": (
        "Редактор запрашивает список изменений с GitHub. Данные сохранений остаются на компьютере.",
        "The editor checks GitHub for release notes. Your save data stays on this PC.",
    ),
    "up_download": ("Скачиваем версию {v}…", "Downloading version {v}…"),
    "up_installing": (
        "Проверяем файл и готовим перезапуск…",
        "Verifying the file and preparing to restart…",
    ),
    "up_stopping": ("Отменяем загрузку…", "Cancelling the download…"),
    "up_network": ("Не удалось подключиться к GitHub.", "Could not reach GitHub."),
    "up_invalid": ("Данные выпуска не прошли проверку.", "The release information is invalid."),
    "up_integrity": ("Не удалось подтвердить подлинность обновления.", "Could not verify the update."),
    "up_write": ("Не удалось подготовить обновление.", "Could not prepare the update."),
    "up_write_hint": (
        "Закройте другие окна редактора. Проверьте свободное место и доступ к папке программы.",
        "Close other editor windows. Check the free space and write access to the editor folder.",
    ),
    "up_retry": ("Повторить", "Retry"),
    "up_unchanged": (
        "Текущая версия не изменена. Можно продолжать работу.",
        "Your current version is unchanged. You can keep editing.",
    ),
    "save_busy": ("Этот слот уже сохраняется в другом окне.", "Another editor is saving this slot."),
    "draft_prompt": (
        "Применить количество {n} к прежнему выбору ({name})?",
        "Apply quantity {n} to your previous selection ({name})?",
    ),
    "auto_short": ("Авто", "Auto"),
    "add_hint": (
        "Выберите предмет в каталоге и задайте количество справа. Enter применяет правку.",
        "Select an item in the catalog and enter the quantity on the right. Press Enter to apply.",
    ),
    "inventory": ("Инвентарь", "Inventory"),
    "inventory_editor": ("Редактор инвентаря", "Inventory Editor"),
    "open": ("Открыть сохранение", "Open save"),
    "open_short": ("Открыть файл", "Open save"),
    "find_short": ("Автопоиск", "Find saves"),
    "find": ("Автопоиск сохранений", "Find saves"),
    "about": ("О программе", "About"),
    "settings": ("Настройки", "Settings"),
    "help": ("Помощь и лицензии", "Help and licenses"),
    "item_icons": ("Тексты и иконки", "Item text and icons"),
    "local_data": ("Из игры", "From game"),
    "editor_data": ("Из редактора", "Built-in"),
    "texts_found": (
        "Названия и описания из игры · {lang} · {n}",
        "Names and descriptions from game · {lang} · {n}",
    ),
    "texts_base": (
        "Названия и краткие описания из редактора",
        "Built-in names and short descriptions",
    ),
    "original_icons": ("Из игры", "From game"),
    "base_icons": ("Иконки категорий", "Category icons"),
    "icon_hint": (
        "Укажите папку установленной игры. Редактор читает архивы без изменений и запоминает папку для каждой части.",
        "Select your game folder. The editor reads the archives without modifying them and remembers each game's folder.",
    ),
    "icon_missing": (
        "Игра не найдена. Редактирование инвентаря доступно.",
        "No game found. You can still edit your inventory.",
    ),
    "icon_error": (
        "Не удалось прочитать данные. Проверьте папку и версию игры.",
        "Could not read game data. Check the folder and edition.",
    ),
    "icon_not_found": (
        "Игра не найдена. Текущий источник сохранён.",
        "No compatible installation found. The current source was kept.",
    ),
    "icon_folder": ("Выбрать папку…", "Select folder…"),
    "icon_auto": ("Найти автоматически", "Detect automatically"),
    "icon_refresh": ("Обновить", "Refresh"),
    "icon_found": ("Иконки из игры · {n}", "Original icons · {n}"),
    "icon_updated": ("Обновлено", "Updated"),
    "game": ("Выбор игры", "Select game"),
    "loaded": ("Загруженное сохранение", "Loaded save"),
    "slot": ("Слот", "Slot"),
    "auto": ("Автосохранение", "Autosave"),
    "time": ("Время в игре", "Play time"),
    "empty": ("Сохранение не открыто", "No save open"),
    "hint_open": ("Выберите файл .SAV или запустите автопоиск.", "Open a .SAV file or use Find saves."),
    "empty_items": ("Инвентарь пуст", "Inventory is empty"),
    "no_items": ("Совпадений нет", "No matching items"),
    "no_stars": (
        "Нажмите звезду в карточке предмета, чтобы добавить его в избранное.",
        "Use the star in the item card to mark a favorite.",
    ),
    "inv_title": ("Инвентарь сохранения", "Save inventory"),
    "cat_title": ("Каталог предметов", "Item catalog"),
    "add": ("Добавить", "Add"),
    "edit": ("Изменить", "Edit"),
    "remove": ("Удалить", "Remove"),
    "search": ("Название на русском, английском или ID", "Item name in English or Russian, or ID"),
    "search_inv": ("Поиск в инвентаре", "Search inventory"),
    "all": ("Все", "All"),
    "consumable": ("Расходники", "Supplies"),
    "weapon": ("Оружие", "Weapons"),
    "armor": ("Броня", "Armor"),
    "accessory": ("Аксессуары", "Accessories"),
    "quartz": ("Кварцы", "Quartz"),
    "book": ("Книги", "Books"),
    "other": ("Другое", "Other"),
    "key": ("Ключевые предметы", "Key items"),
    "food": ("Еда", "Food"),
    "material": ("Материалы", "Materials"),
    "stars": ("Избранное", "Favorites"),
    "star": ("В избранное", "Add to favorites"),
    "unstar": ("Убрать из избранного", "Remove from favorites"),
    "name": ("Предмет", "Item"),
    "category": ("Категория", "Category"),
    "qty": ("Количество", "Quantity"),
    "quantity_range": (
        "Введите целое число от 1 до {limit}. Для удаления используйте кнопку «Удалить».",
        "Enter a whole number from 1 to {limit}. To delete items, use Remove.",
    ),
    "discard_invalid": (
        "Количество указано неверно. Отбросить введённое значение и сменить выбор?",
        "The quantity is invalid. Discard this value and change the selection?",
    ),
    "limit": ("Макс. количество", "Max. quantity"),
    "inbag": ("В инвентаре", "In inventory"),
    "add_item": ("Добавить в инвентарь", "Add to inventory"),
    "set_item": ("Изменить количество", "Set quantity"),
    "remove_item": ("Удалить из инвентаря", "Remove from inventory"),
    "apply_n": ("Применить ({n})", "Apply to {n} items"),
    "remove_n": ("Удалить ({n})", "Remove selected ({n})"),
    "selected": ("Выбрано предметов — {n}", "{n} items selected"),
    "set_all": (
        "Установить одинаковое количество для всех выбранных предметов. Лимит равен наименьшему из допустимых.",
        "Set the same quantity for all selected items. The lowest item limit applies.",
    ),
    "batch": ("Массовая правка", "Batch edit"),
    "multi_hint": (
        "Ctrl или Shift для выбора нескольких строк. Ctrl+A выбирает все видимые строки.",
        "Hold Ctrl or Shift to select multiple rows. Ctrl+A selects all visible rows.",
    ),
    "readonly": ("Только просмотр", "Read only"),
    "show_readonly": (
        "Показывать в каталоге предметы только для просмотра",
        "Show read-only items in the catalog",
    ),
    "readonly_tip": (
        "В инвентаре эти предметы видны всегда, если уже есть в сохранении.",
        "Reserved and unverified items. They always appear in the inventory if present in a save.",
    ),
    "catalog_tip": (
        "Скрыто записей только для просмотра — {n}. Включить их можно в настройках.",
        "{n} read-only entries hidden. Enable them in Settings.",
    ),
    "hidden_stars": (
        "В избранном только скрытые записи. Их можно показать в настройках.",
        "Your favorites contain only hidden entries. You can show them in Settings.",
    ),
    "sepith": (
        "Это обозначение сепита. Его запас хранится отдельно от предметов.",
        "This is a sepith marker. Sepith balances are stored separately from items.",
    ),
    "unused": ("Неиспользуемая ячейка игровой таблицы.", "Unused slot in the game data."),
    "debug": ("Отладочный кварц. В инвентарь не добавляется.", "Debug quartz. Cannot be added."),
    "monster": (
        "Кварц для монстров. В инвентарь не добавляется.",
        "Monster-only quartz. Cannot be added.",
    ),
    "zero_limit": (
        "В этой игре у предмета нулевой лимит.",
        "The item has a zero stack limit in this game.",
    ),
    "unverified": (
        "Назначение записи не подтверждено. Изменения заблокированы.",
        "This entry is unverified. Editing is disabled.",
    ),
    "blocked": (
        "Неизвестный или служебный предмет. Изменения заблокированы.",
        "Unknown or reserved item. Editing is disabled.",
    ),
    "skipped": ("Только просмотр — {n}", "Read only — {n}"),
    "pick": ("Выберите предмет", "Select an item"),
    "description": ("Описание отсутствует в игре.", "No description in the game data."),
    "undo": ("Отменить", "Undo"),
    "redo": ("Повторить", "Redo"),
    "reset": ("Сбросить изменения", "Reset changes"),
    "reset_short": ("Сбросить", "Reset"),
    "changes": ("Изменения", "Changes"),
    "backup": ("Создать резервную копию", "Create backup"),
    "backup_short": ("Копия", "Backup"),
    "backup_tip": (
        "Сохранить резервную копию исходного файла до правок",
        "Back up the original file before edits",
    ),
    "backups": ("Папка резервных копий", "Backup folder"),
    "save": ("Сохранить", "Save"),
    "save_as": ("Сохранить копию…", "Save a copy…"),
    "overwrite": ("Заменить с резервной копией", "Replace with backup"),
    "copy_saved": (
        "Записана отдельная копия. Открытый файл не изменён.",
        "Copy saved. The opened file is unchanged.",
    ),
    "saved": ("Сохранено. Резервная копия", "Saved. Backup"),
    "backed": ("Резервная копия создана", "Backup created"),
    "backup_header": ("Резервные копии", "Backups"),
    "autoload": (
        "Открывать последнее сохранение при запуске и смене игры",
        "Open the latest save on startup and game switch",
    ),
    "tools": ("Инструменты", "Tools"),
    "compare": ("Сравнить с сохранением…", "Compare with save…"),
    "export": ("Экспорт инвентаря в CSV…", "Export inventory to CSV…"),
    "exported": ("Инвентарь экспортирован", "Inventory exported"),
    "before": ("Было", "Before"),
    "after": ("Стало", "After"),
    "current": ("Текущее", "Current"),
    "other_save": ("В файле", "In file"),
    "same": ("Инвентари совпадают.", "Inventories match."),
    "ready": ("Сохранение успешно загружено", "Save loaded"),
    "edited": (
        "Правки в памяти. Для записи нажмите «Сохранить».",
        "Changes are in memory. Click Save to write them.",
    ),
    "save_info": (
        "Закройте игру перед записью. При замене редактор автоматически сохранит резервную копию исходного файла.",
        "Close the game before writing. Replacing the save creates a backup of the original file automatically.",
    ),
    "key_warn": (
        "Среди выбранных есть ключевые предметы. Изменение их количества может повлиять на прохождение.",
        "The selection includes key items. Changing their quantities can affect progression.",
    ),
    "dirty": ("Есть несохранённые изменения", "Unsaved changes"),
    "discard_prompt": (
        "Отбросить правки в текущем инвентаре?",
        "Discard changes to the current inventory?",
    ),
    "pending": ("Введённое количество ещё не применено.", "The entered quantity has not been applied."),
    "apply": ("Применить", "Apply"),
    "discard": ("Отбросить", "Discard"),
    "cancel": ("Отмена", "Cancel"),
    "close": ("Закрыть", "Close"),
    "choose": ("Открыть", "Open"),
    "file": ("Файл", "File"),
    "date": ("Дата изменения", "Modified"),
    "folder": ("Папка", "Folder"),
    "no_saves": (
        "Совместимые сохранения не найдены. Откройте файл вручную.",
        "No compatible saves found. Open a file manually.",
    ),
    "sav_filter": (
        "Сохранения (*.sav *.SAV *.bak);;Все файлы (*)",
        "Save files (*.sav *.SAV *.bak);;All files (*)",
    ),
    "error": ("Операция не выполнена", "Operation failed"),
    "no_file": ("Сначала откройте сохранение.", "Open a save first."),
    "copy_only": (
        "Для этого файла доступно только сохранение отдельной копии.",
        "This file can only be saved to a new copy.",
    ),
    "save_size": (
        "Размер файла не соответствует выбранной игре. Проверьте версию игры и слот.",
        "Wrong save size. Check the game, version and slot.",
    ),
    "save_format": (
        "Неизвестная структура или повреждённое сохранение. Проверьте выбранную игру.",
        "Unrecognized or damaged save. Check the selected game.",
    ),
    "save_item": ("Этот предмет нельзя изменить.", "This item cannot be edited."),
    "save_quantity": (
        "Количество превышает допустимый диапазон.",
        "Quantity is outside the allowed range.",
    ),
    "save_capacity": (
        "Превышено безопасное число записей инвентаря.",
        "Safe inventory capacity exceeded.",
    ),
    "save_verify": (
        "Проверка инвентаря не пройдена. Запись отменена.",
        "Inventory verification failed. Write cancelled.",
    ),
    "changed_file": (
        "Файл изменился после открытия. Запись отменена. Откройте его заново или сохраните правки в отдельную копию.",
        "The save changed since opening. Write cancelled. Reopen it or save your edits to a separate copy.",
    ),
    "copy_extension": (
        "Для сохранения выберите новое имя с расширением .sav.",
        "Use a new filename with a .sav extension.",
    ),
    "csv_extension": ("Выберите файл с расширением .csv.", "Use a .csv filename."),
    "exists": (
        "Такой файл уже существует. Выберите новое имя.",
        "File already exists. Choose a new name.",
    ),
    "write_verify": (
        "Не удалось подтвердить записанные данные. Проверьте файл и резервную копию.",
        "Could not verify the written data. Check the file and backup.",
    ),
    "prefs_error": ("Настройки не сохранены", "Preferences could not be saved"),
    "prefs_unreadable": (
        "Не удалось прочитать настройки. Автозагрузка сохранения отключена.",
        "Could not read preferences. Automatic save opening is disabled.",
    ),
    "redirected_profile": (
        "Путь в профиле редактора содержит ссылку или точку подключения. Проверьте папку профиля.",
        "The editor profile contains a link or junction. Check the profile folder.",
    ),
    "about_body": (
        "Неофициальный редактор инвентаря для оригинальных ПК-версий FC, SC и the 3rd.\n\nРедактор читает названия, описания и иконки из папки игры. Без игры доступны встроенные переводы и краткие описания. Поиск работает на обоих языках.\n\nCtrl+O — открыть файл    Ctrl+F — поиск\nCtrl+Z / Ctrl+Y — отменить / повторить\nCtrl+S — сохранить    Ctrl+Shift+S — сохранить копию\n\nОснова интерфейса — Cold Steel IV Inventory Editor. Структура файлов сверена со Stormwave/SaveEditor. Игры и графика принадлежат их правообладателям.",
        "Unofficial inventory editor for the original PC releases of FC, SC and the 3rd.\n\nThe editor reads names, descriptions and icons from your local game. Built-in translations and short descriptions are available offline. Search works in both languages.\n\nCtrl+O — open file    Ctrl+F — search\nCtrl+Z / Ctrl+Y — undo / redo\nCtrl+S — save    Ctrl+Shift+S — save a copy\n\nBased on Cold Steel IV Inventory Editor. File structure cross-checked against Stormwave/SaveEditor. Games and artwork belong to their respective owners.",
    ),
}


class Text:
    def __init__(self, language: str):
        self.language = language

    def __call__(self, key: str, **kwargs) -> str:
        value = TEXT[key][int(self.language == "en")]
        return value.format(**kwargs) if kwargs else value

    def readonly_reason(self, game, row):
        if game != "3rd" or row.icon < 0:
            return self("blocked")
        if 990 <= row.id <= 997:
            return self("sepith")
        if row.name == "NON_ITEM":
            return self("unused")
        if 680 <= row.id <= 690:
            return self("debug")
        if row.id in (650, 651, 654, 655):
            return self("monster")
        if row.id in (520, 526):
            return self("zero_limit")
        return self("unverified")
