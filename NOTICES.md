# Trails in the Sky Trilogy Inventory Editor

## Происхождение компонентов

В папке `assets/banners` и в EXE находятся три иллюстрации и три логотипа из библиотеки Steam для FC (251150), SC (251290) и the 3rd (436670). Права на эти изображения остаются у их правообладателей. Лицензия MIT редактора на них не распространяется. Векторная панорама на фоне создана для редактора.

Код редактора распространяется на условиях [MIT](LICENSE). Основа архитектуры, некоторые элементы интерфейса и процедура сборки заимствованы из [Cold Steel IV Inventory Editor](https://github.com/Sqzzzzzzz/Cold-Steel-IV-Save-Editor/tree/224d381a1bd8dd055ef4ada0b37fb2451a56d0db). Информация о полях сверена с [модулями Stormwave/SaveEditor](https://github.com/Stormwave/SaveEditor/tree/68ec0b794d3a4e304f55a72b33537fa6f5fbbda2/public/modules) и с образцами сохранений. JavaScript, таблицы и атласы из этого GPL-3.0-проекта в сборку не входят.

Редактор читает оригинальные описания и иконки из локальных ПК-версий Nihon Falcom и XSEED. Архивов игр, полных исходных таблиц описаний, атласов и кэша игровых иконок в пакете нет. Встроенный каталог содержит названия предметов, характеристики, краткие сводки и русские переводы. Оформление основано на концепте, предоставленном автором проекта. Права на сторонние названия, изображения и тексты сохраняются за их владельцами. Неофициальный проект. Лицензия на код не предоставляет прав на сторонние материалы.

Тексты лицензий библиотек доступны в EXE через **F1 → Помощь и лицензии** и в папке `licenses` исходного проекта. Приложение использует динамические библиотеки Qt, PySide6 и Shiboken. В комплекте исходников редактора доступны инструкции для повторной сборки с изменёнными библиотеками. Пользователь вправе отлаживать свои изменения в этих библиотеках.

## Sources and licenses

The EXE and `assets/banners` include three illustrations and three logos from the Steam library artwork for FC (251150), SC (251290) and the 3rd (436670). The artwork belongs to its respective owners and is excluded from the editor’s MIT license. The vector landscape was drawn for the editor.

The [MIT license](LICENSE) covers the editor code. The architecture, some interface assets and the build procedure draw on [Cold Steel IV Inventory Editor](https://github.com/Sqzzzzzzz/Cold-Steel-IV-Save-Editor/tree/224d381a1bd8dd055ef4ada0b37fb2451a56d0db). The Python adapters were written separately, using file layout information checked against [Stormwave/SaveEditor](https://github.com/Stormwave/SaveEditor/tree/68ec0b794d3a4e304f55a72b33537fa6f5fbbda2/public/modules) and sample saves. This package contains no source, tables or artwork from that GPL-3.0 project.

The editor reads original descriptions and icons from locally installed Nihon Falcom / XSEED PC games. Game archives, full original description tables, icon sheets and caches are excluded. The built-in catalog contains item names, stats, summaries and Russian translations. The project owner provided the interface concept. Third-party names, artwork and texts remain the property of their respective owners. This is an unofficial fan project. The code license does not grant rights to third-party material. Open **F1 → Help and licenses** to review notices and licenses.

| Component | Build version | License and source |
| --- | --- | --- |
| CPython | 3.12.10 x64 | [PSF and bundled notices](licenses/Python/LICENSE.txt), [source](https://github.com/python/cpython/tree/v3.12.10) |
| Qt for Python, PySide6 Essentials and Shiboken6 | 6.12.1 | [LGPL v3](licenses/Qt/LGPL-3.0-only.txt), [upstream licensing](https://doc.qt.io/qtforpython-6/licenses.html), [source](https://code.qt.io/cgit/pyside/pyside-setup.git/tree/?h=v6.12.1) |
| Qt | 6.12.1 | [LGPL v3](licenses/Qt/LGPL-3.0-only.txt), [GPL v3 text](licenses/Qt/GPL-3.0-only.txt), [component notices](https://doc.qt.io/qt-6/licenses-used-in-qt.html), [Qt sources](https://download.qt.io/archive/qt/6.12/6.12.1/submodules/) |
| PyInstaller bootloader | 6.22.3 | [GPL with upstream bootloader exception](licenses/PyInstaller/COPYING.txt), [terms](https://pyinstaller.org/en/stable/license.html), [source](https://github.com/pyinstaller/pyinstaller/tree/v6.22.3) |

The Windows executable extracts Python and Qt shared libraries into a temporary directory on launch. To replace or modify these libraries, use the accompanying source project. Install compatible replacement wheels in the build environment and invoke `.venv\Scripts\python.exe scripts\build.py` directly to avoid reinstalling pinned dependencies. Debugging such modifications is permitted. The Qt license directory includes upstream texts for optional Qt components as well. See [the file list](licenses/sources.json) for provenance and SHA-256 digests.

Профили, сохранения и резервные копии пользователя в комплект не входят. No user profiles, saves or backups are included.
