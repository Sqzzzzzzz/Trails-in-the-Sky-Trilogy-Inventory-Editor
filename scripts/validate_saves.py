"""Verify real Sky saves with the controller and separate byte-level expectations.

Usage: python scripts/validate_saves.py .work/format
The root may contain FC/, SC/, TC/ directly and/or under public/.
Only temporary files are passed to EditorCore. The input is read-only.
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sky_editor.backend import EditorCore

# Independent expected offsets, not obtained from the code under test.
LAYOUTS = {"fc": ("FC", 0x24C88, 212160), "sc": ("SC", 0x22ECC, 177184), "3rd": ("TC", 0x22F0C, 184176)}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def read_records(raw: bytes, start: int) -> dict[int, int]:
    records: dict[int, int] = {}
    for pos in range(start, start + 4096, 4):
        i, n = struct.unpack_from("<HH", raw, pos)
        if (i, n) == (0, 0):
            require(not any(raw[pos : start + 4096]), "nonempty data after terminator")
            return records
        require(i > 0 and n > 0 and i not in records, "invalid or duplicate item")
        records[i] = n
    raise RuntimeError("no terminator")


def choose_delta(before: dict[int, int], limits: dict[int, int]) -> dict[int, int]:
    """Cover quantity, removal and addition when possible. Keep unusual stacks intact."""
    updates = {}
    for i, n in before.items():
        if 1 <= n <= limits.get(i, 0) and limits[i] >= 2:
            updates[i] = 2 if n == 1 else 1
            break
    for i, n in before.items():
        if i not in updates and 1 <= n <= limits.get(i, 0):
            updates[i] = 0
            break
    if len(before) < 1023 or 0 in updates.values():
        for i, limit in limits.items():
            if limit > 0 and i not in before:
                updates[i] = 1
                break
    require(bool(updates), "no safe edit available")
    return updates


def validate(path: Path, game: str) -> tuple[int, float, float]:
    _, start, size = LAYOUTS[game]
    with path.open("rb") as source:
        raw = source.read(size + 1)
    require(len(raw) == size, "unexpected save size")
    before = read_records(raw, start)
    with TemporaryDirectory(prefix="sky-check-") as work:
        root = Path(work)
        slot = root / "SVDAT001.SAV"
        slot.write_bytes(raw)
        editor = EditorCore(game, root)
        t0 = perf_counter()
        editor.open_file(slot)
        opened_ms = (perf_counter() - t0) * 1000
        require(list(editor.items.items()) == list(before.items()), "decoded records differ")
        require(editor.payload() == raw, "round trip changed the file")
        delta = choose_delta(before, editor.limits)
        after = {**before, **delta}
        after = {i: n for i, n in after.items() if n}
        # Compare *every* byte, not just the areas outside the 4 KiB window.
        used = max(len(before), len(after)) * 4
        packed = b"".join(struct.pack("<HH", i, n) for i, n in after.items())
        expected = raw[:start] + packed.ljust(used, b"\0") + raw[start + used :]
        require(editor.change(delta), "batch unexpectedly ignored")
        require(editor.payload() == expected, "batch byte mismatch")
        editor.undo()
        require(editor.payload() == raw, "undo failed")
        editor.redo()
        copy = editor.save_copy(root / "SVDAT002.SAV")
        require(copy.read_bytes() == expected, "copy differs from expected bytes")
        require(slot.read_bytes() == raw, "copy modified its source")
        t0 = perf_counter()
        backup = editor.overwrite_with_backup()
        saved_ms = (perf_counter() - t0) * 1000
        require(backup is not None and backup.read_bytes() == raw, "invalid backup")
        require(slot.read_bytes() == expected, "saved file differs from expected bytes")
        require(not editor.dirty and not editor.compare(copy), "controller out of sync")
        editor.open_file(slot)
        require(list(editor.items.items()) == list(after.items()), "reopened records differ")
        editor.open_file(backup)
        require(editor.payload() == raw and not editor.can_overwrite, "invalid reopened backup")
    require(path.read_bytes() == raw, "input changed during validation")
    return len(before), opened_ms, saved_ms


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path, help="directory containing game subdirectories")
    parser.add_argument("--game", choices=tuple(LAYOUTS), help="only check one game")
    args = parser.parse_args(argv)
    if not args.root.is_dir():
        parser.error("input root must be a directory")
    t0 = perf_counter()
    errors = passed = records = 0
    for game in [args.game] if args.game else LAYOUTS:
        folder = LAYOUTS[game][0]
        results = []
        found = 0
        for base in (args.root, args.root / "public"):
            directory = base / folder
            if not directory.is_dir():
                continue
            try:
                files = sorted(directory.iterdir())
            except OSError as exc:
                print(f"{folder}: {exc}", file=sys.stderr)
                errors += 1
                continue
            for path in files:
                if path.suffix.casefold() != ".sav" or not path.is_file():
                    continue
                found += 1
                try:
                    results.append(validate(path, game))
                except (ValueError, RuntimeError, OSError, struct.error) as exc:
                    print(f"{path.relative_to(args.root)}: {type(exc).__name__}: {exc}", file=sys.stderr)
                    errors += 1
        if not found:
            print(f"{folder}: no .sav files found", file=sys.stderr)
            errors += 1
        if results:
            count, opens, saves = zip(*results)
            records += sum(count)
            passed += len(results)
            print(
                f"{folder}: {len(results)}/{found} passed, {sum(count)} records, "
                f"median open {median(opens):.3f} ms, median save with backup {median(saves):.3f} ms"
            )
    print(f"{passed} passed, {errors} errors, {records} records, elapsed {perf_counter() - t0:.2f} s")
    return int(errors > 0)


if __name__ == "__main__":
    raise SystemExit(main())
