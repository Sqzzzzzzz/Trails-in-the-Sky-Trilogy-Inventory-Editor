# Формат инвентаря / Inventory format

Охват — оригинальные ПК-версии FC, SC и the 3rd. Сведения о структуре сверены с
[модулями Stormwave/SaveEditor](https://github.com/Stormwave/SaveEditor/tree/68ec0b794d3a4e304f55a72b33537fa6f5fbbda2/public/modules)
и с независимой выборкой файлов. Лицензия источника — [GPL-3.0](https://github.com/Stormwave/SaveEditor/blob/68ec0b794d3a4e304f55a72b33537fa6f5fbbda2/LICENSE).
Python-адаптеры реализованы отдельно. Из внешней схемы взяты сведения об адресах и полях,
причём число 366 в ней не доказывает общую ёмкость инвентарей.

## Карта / Layout

Все адреса отсчитываются в байтах от начала файла. Правая граница диапазона исключается.
All offsets are absolute byte offsets. End offsets are exclusive.

| Game | File bytes | Inventory window | Preview start | Timer | Additional read-only check |
|---|---:|---|---|---|---|
| FC | 212160 | `0x24C88..0x25C88` | `0x2A6C0` | `0x0C` | — |
| SC | 177184 | `0x22ECC..0x23ECC` | `0x2C` | `0x14` | `0x24EE0` → `D6 00 30 00` |
| the 3rd (TC) | 184176 | `0x22F0C..0x23F0C` | `0x2C` | `0x14` | `0x26760` → `71 02 30 00` |

* Запись занимает 4 байта, без сжатия, выравнивающих байтов и текстовых полей.
  По смещению `+0` хранится ID, по `+2` — количество. Оба значения — 16-битные
  беззнаковые целые, младший байт первым (`struct.Struct("<HH")`).
* Список непрерывен. Каждому ID соответствует одна запись. Конец списка и все
  оставшиеся ячейки проверяемого окна равны `00 00 00 00`. Пустой список допустим.
  Пары с одним нулевым полем, дубликаты, разрывы или отсутствие терминатора
  приводят к отказу от редактирования.
* В каждой игре редактор проверяет первые 4096 байт таблицы и резервирует одну
  запись под терминатор. Лимит редактора — 1023 разных ID. Он вмещает каждый
  каталог. Физический предел движка не измерялся. Байты за окном остаются
  без изменений во всех трёх играх, даже если они нулевые.
* В 6 из 64 копий SC в расширенной выборке по адресу `0x23ECC` начинается
  ещё одна последовательность пар, похожих на ID и количество. В публичных
  слотах 002 и 003 первые 8 байт равны `5C 03 01 00 08 02 01 00`. Во всех
  четырёх файлах проверки NG+ в этом блоке по 255 пар. Назначение блока
  не установлено. Редактор не использует его для чтения и записи инвентаря.
* При чтении допустимы положительные ID до 1009, 1059 и 1649 соответственно,
  количество от 1 до 999. Новое значение проверяется по игровому каталогу и
  ограничено 99. Ноль в команде редактора означает удаление. Нераспознанные ID
  в допустимом диапазоне проходят без изменения и недоступны для добавления.
  В 33 публичных файлах SC встречается ID 982 ×999. Его исходное количество
  сохраняется при правке других предметов. Происхождение этого превышения неизвестно.
* Порядок записей сохраняется. Правка количества меняет только его поле.
  Добавление использует первую свободную ячейку. Удаление сдвигает оставшиеся
  записи и обнуляет освободившийся хвост. При длинах списка `n` и `m` до и после
  правки изменяться могут лишь байты от начала таблицы до `4 × max(n, m)` байт
  от него. Вся остальная часть файла сравнивается побайтно.
* Миниатюра — 160 × 120 пикселей ARGB4444 в порядке little-endian. Старшие
  четыре бита всех 19 200 слов равны `F`, включая полностью чёрные кадры.
  Счётчик игрового времени интерпретируется как `uint32` в миллисекундах
  по сравнению последовательных автосохранений. Оба поля только для чтения.
  Признаки SC и TC в последнем столбце эмпирические, их смысл не установлен.
  При несовпадении редактор отклоняет файл. Иные издания могут отличаться.

## Исходная выборка / Initial sample

| Game | Local Steam copies | Public copies | Distinct item IDs observed | Stacks per save | Largest observed quantity |
|---|---:|---:|---:|---:|---:|
| FC | 15 | 141 | 311 | 1–239 | 99 |
| SC | 20 | 40 | 456 | 1–345 | 999 |
| the 3rd | 20 | 54 | 300 | 0–203 | 99 |

Из 55 локальных файлов 30 — автосохранения. Локальные папки имели вид
`Steam/userdata/<account>/251150/remote/{FC,SC,TC}`, что соответствует
[описанию размещения сохранений](https://kiseki.fandom.com/wiki/The_Legend_of_Heroes:_Trails_in_the_Sky_FC/Technical).
Ещё 235 файлов — полная выборка `*.sav` из папок `ED6`, `ED_SORA2` и
`ED_SORA3` в [MartinF99/Falcom-saves, ревизия 6592c23](https://github.com/MartinF99/Falcom-saves/tree/6592c23ea8ef7de36a359517c775318845f02e8e/Saved%20Games/Falcom).
Длина и Git blob SHA-1 скачанных файлов сверены с деревом репозитория.
Сами сохранения в приложение и тесты не включены.

### Контрольные пары / Reproducible comparisons

В указанной публичной ревизии для каждой пары возьмите два файла `SVDATnnn.SAV`
из общей папки. Примените к первому перечисленные изменения. Все 4096 байт
инвентаря результата должны совпасть со вторым файлом, а все байты вне таблицы
— с первым. Между игровыми сеансами менялись и прочие данные, поэтому сравнение
целых файлов из пары на равенство некорректно.

| Folder | Slots | First and second file SHA-256 prefixes | Record offset | Original → target bytes | ID and quantity |
|---|---|---|---|---|---|
| ED6 | 110 → 111 | `70209b835a8c` / `624068947f73` | `0x24E7C` | `A1 01 09 00` → `A1 01 08 00` | 417 ×9 → ×8 |
| ED_SORA2 | 026 → 027 | `7a33b6949c4e` / `c58e89998b7c` | `0x22F38` | `F5 01 0B 00` → `F5 01 06 00` | 501 ×11 → ×6 |
| ED_SORA2 | same pair | same pair | `0x22F5C` | `FE 01 0E 00` → `FE 01 0D 00` | 510 ×14 → ×13 |
| ED_SORA3 | 022 → 023 | `16fdbf375465` / `b8130c740f7a` | `0x22F9C` | `70 01 05 00` → `70 01 06 00` | 368 ×5 → ×6 |

Отдельный прогон адаптеров подтвердил совпадение всех трёх пар. Повторная
сериализация без изменений и добавление с обратным удалением дали исходные байты
во всех 290 случаях. На 283 непустых образцах проверены правка количества,
возврат исходного значения и уплотнение при удалении. Семь пустых инвентарей
относятся к TC. Все 580 попыток передать образец другой игре после подгонки
длины усечением или дополнением нулями отклонены.

### Целостность и ограничения / Integrity and limits

Для активных записей и всего окна не обнаружены сохранённые за его пределами
CRC-32 или Adler-32 ни в одном порядке байтов. Первые и последние 4 байта
файлов также не совпали с такими суммами оставшейся части. В коде сохранения
Stormwave для этих игр пересчёта нет. Другие схемы этим не исключены.
Редактор не пересчитывает контрольные суммы и не меняет байты вне списка.
Для исходной выборки из 290 файлов точные версии игр и режим прохождения
неизвестны. Отдельно в каждой из трёх игр начали «Новую игру+» из Clear Data
и проверили загрузку и повторную запись изменённых сохранений.
[Результаты проверки NG+](VALIDATION.md#new-game) относятся к указанным этапам
игры. Выдача недоступных по сюжету предметов может повлиять на прохождение.

## English notes

The original Windows layouts above were checked against Stormwave's GPL-3.0
format descriptions and two sets of real files. The Python implementation is
independent. Each uncompressed record contains a little-endian unsigned 16-bit
ID and a little-endian unsigned 16-bit quantity. Unique positive IDs form a
dense list. A zero pair terminates the list. The rest of the 4096-byte window
must be zero. The editor reserves one terminator, leaving room for 1023 stacks.
This is an editor safety bound. The game's actual capacity remains unverified.

Read limits are 1009, 1059 and 1649 for IDs, and 999 for quantities.
The catalog governs new values up to 99. Unchanged stacks pass through intact,
including SC item 982 ×999 in 33 public saves. Unknown in-range IDs are read-only.
Updates retain order, append new records and compact deletions. Only the longer
of the old and new active prefixes may change. The 160 × 120 opaque ARGB4444
preview, inferred millisecond timer and empirical SC/TC markers remain untouched.
Other layouts may be rejected.

In the expanded sample, 6 of 64 SC files contain a second sequence of apparent
ID and quantity pairs at `0x23ECC`, immediately after the inventory window.
Public slots 002 and 003 begin that block with `5C 03 01 00 08 02 01 00`.
All four SC files from the NG+ test contain 255 pairs there. The purpose of
this block is unknown. The editor excludes it from inventory reads and writes.

For the public revision linked above, apply the listed changes to each first
slot. Its inventory window must then match the second slot and its remaining
bytes must match the first. All three comparisons passed. All 290 files
round-tripped byte for byte and survived an append followed by removal.
Quantity changes, reversals and deletions were checked on the 283 nonempty
inventories. All 580 wrong-game inputs padded or truncated to the target size
were rejected.

No separate CRC-32 or Adler-32 of the live list or the full window was found
in either byte order. Neither end of the files held either checksum of the
remaining bytes. This does not rule out other schemes. No checksum is rewritten.
The exact builds and playthrough modes of the initial 290 files are unknown.
In a separate [New Game+ test](VALIDATION.md#new-game), we started each game
from its own Clear Data, loaded an edited save and saved again in game.
These results cover the stages listed. Adding quest items out of sequence
can affect progression.
