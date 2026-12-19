"""Transactions, user settings and read-only fallbacks. All writes stay in tmp_path."""

import csv
import json
import os
from dataclasses import replace
from pathlib import Path

import pytest

from scripts.validate_saves import main as validate_saves
from sky_editor import backend, storage
from sky_editor.adapters import ADAPTERS, SaveError
from sky_editor.backend import EditorCore, ItemChange
from sky_editor.storage import Preferences, StorageError
from tests.test_adapters import sample


@pytest.fixture(params=("fc", "sc", "3rd"))
def editor(tmp_path, request):
    core = EditorCore(request.param, tmp_path / "Profile")
    slot = tmp_path / "Слот 01.SAV"
    slot.write_bytes(sample(core.adapter))
    core.open_file(slot)
    return core


def test_unloaded_operations_never_touch_disk(tmp_path):
    editor = EditorCore("fc", tmp_path)
    for action in [
        editor.backup,
        editor.overwrite_with_backup,
        editor.payload,
        lambda: editor.change({501: 1}),
        lambda: editor.save_copy(tmp_path / "A.sav"),
        lambda: editor.export_csv(tmp_path / "A.csv"),
        lambda: editor.compare(tmp_path / "B.sav"),
    ]:
        with pytest.raises(StorageError, match="no_file"):
            action()
    assert not list(tmp_path.iterdir())
    assert not editor.can_overwrite


def test_batch_undo_redo_and_reset(editor):
    src = editor.source.read_bytes()
    assert not editor.change({501: 3, 505: 0})
    assert not editor.undo_stack
    assert editor.change({501: 0, 502: 99, 505: 1})
    assert editor.changes == [ItemChange(501, 3, 0), ItemChange(502, 2, 99), ItemChange(505, 0, 1)]
    edited = sample(editor.adapter, {502: 99, 505: 1})
    assert editor.payload() == edited
    editor.undo()
    assert editor.payload() == src and not editor.dirty
    editor.redo()
    assert editor.payload() == edited
    editor.reset()
    assert editor.payload() == src and not editor.dirty
    editor.undo()
    assert editor.payload() == edited
    assert editor.change({501: 3, 502: 2, 505: 0})
    editor.redo()
    assert editor.payload() == src and not editor.dirty
    assert list(editor.items) == [501, 502]
    assert not editor.redo_stack
    assert editor.source.read_bytes() == src
    assert editor.overwrite_with_backup() is None
    assert not editor.backup_dir.exists()


def test_bad_batch_does_not_change_history_or_data(editor):
    src = editor.original
    editor.change({501: 4})
    editor.undo()
    unique = next(i for i, limit in editor.limits.items() if limit == 1)
    for invalid in [{502: 100}, {502: -1}, {502: True}, {502: 3.5}, {unique: 2}, {9999: 1}, {False: 1}]:
        with pytest.raises(SaveError):
            editor.change({501: 5, **invalid})
        assert editor.payload() == src == editor.source.read_bytes()
        assert not editor.dirty and not editor.undo_stack
    editor.redo()
    assert editor.items == {501: 4, 502: 2}


def test_protected_and_unknown_items_pass_through(tmp_path):
    for game, protected, quantity in [("fc", 9, 1), ("3rd", 520, 1), ("sc", 982, 999)]:
        slot = tmp_path / f"{game}.sav"
        editor = EditorCore(game, tmp_path)
        slot.write_bytes(sample(editor.adapter, {501: 1, protected: quantity, 502: 4}))
        editor.open_file(slot)
        if not editor.item(protected).limit:
            for q in (0, 1):
                with pytest.raises(SaveError, match="save_item"):
                    editor.change({501: 2, protected: q})
        else:
            with pytest.raises(SaveError, match="save_quantity"):
                editor.change({protected: 998})
        editor.change({501: 0, 503: 1})
        editor.overwrite_with_backup()
        assert slot.read_bytes() == sample(editor.adapter, {protected: quantity, 502: 4, 503: 1})


def test_open_failure_preserves_work(editor, tmp_path, monkeypatch):
    original_path = editor.source
    editor.change({501: 4})
    edited = editor.payload()
    bad = tmp_path / "bad.sav"
    for content, code in [(b"", "save_size"), (bytes(editor.adapter.size), "save_format")]:
        bad.write_bytes(content)
        with pytest.raises(ValueError, match=code):
            editor.open_file(bad)
    real_read = backend.read_limited

    def touch_while_reading(path, size):
        blob = real_read(path, size)
        timestamp = path.stat().st_mtime_ns + 5_000_000_000
        os.utime(path, ns=(timestamp, timestamp))
        return blob

    monkeypatch.setattr(backend, "read_limited", touch_while_reading)
    with pytest.raises(StorageError, match="changed_file"):
        editor.open_file(bad)
    assert editor.source == original_path
    assert editor.payload() == edited and editor.undo_stack


def test_save_copy_and_verified_backup(editor, tmp_path):
    src = editor.original
    editor.change({502: 0, 503: 5})
    edited = editor.payload()
    backup = editor.backup()
    assert backup.parent == editor.backup_dir and backup.read_bytes() == src
    copy = editor.save_copy(tmp_path / "Дополнительная копия")
    assert copy.suffix == ".sav" and copy.read_bytes() == edited
    assert editor.dirty and editor.original == src == editor.source.read_bytes()
    assert not editor.compare(copy)
    assert editor.compare(backup) == [ItemChange(502, 0, 2), ItemChange(503, 5, 0)]
    automatic = editor.overwrite_with_backup()
    assert automatic != backup and automatic.read_bytes() == src
    assert not editor.dirty and not editor.undo_stack and not editor.redo_stack
    assert editor.original == editor.source.read_bytes() == edited
    editor.open_file(backup)
    assert not editor.can_overwrite and editor.payload() == src
    editor.change({501: 1})
    with pytest.raises(StorageError, match="copy_only"):
        editor.overwrite_with_backup()
    assert backup.read_bytes() == src
    assert editor.save_copy(tmp_path / "Restored.sav").read_bytes() == sample(
        editor.adapter, {501: 1, 502: 2}
    )


def test_no_copy_or_csv_can_clobber_files(editor, tmp_path):
    foreign = tmp_path / "other.sav"
    foreign.write_bytes(b"busy")
    editor.change({501: 5})
    for target in [editor.source, foreign]:
        with pytest.raises(FileExistsError):
            editor.save_copy(target)
        with pytest.raises(StorageError, match="csv_extension"):
            editor.export_csv(target)
    with pytest.raises(StorageError, match="copy_extension"):
        editor.save_copy(tmp_path / "slot.bak")
    path = tmp_path / "taken.csv"
    path.write_bytes(b"busy")
    with pytest.raises(FileExistsError):
        editor.export_csv(path)
    assert not list(tmp_path.glob(".sky-*.tmp"))
    assert path.read_bytes() == foreign.read_bytes() == b"busy"
    assert editor.source.read_bytes() == editor.original


def test_conflict_detected_before_and_during_backup(editor, monkeypatch):
    src = editor.original
    editor.change({501: 33})
    other = sample(editor.adapter, {501: 2})
    editor.source.write_bytes(other)
    with pytest.raises(StorageError, match="changed_file"):
        editor.overwrite_with_backup()
    assert editor.source.read_bytes() == other and not editor.backup_dir.exists()
    editor.source.write_bytes(src)
    backup = editor.backup

    def change_during_backup():
        path = backup()
        editor.source.write_bytes(other)
        return path

    monkeypatch.setattr(editor, "backup", change_during_backup)
    with pytest.raises(StorageError, match="changed_file"):
        editor.overwrite_with_backup()
    assert editor.source.read_bytes() == other
    assert editor.dirty and editor.original == src
    assert [b.read_bytes() for b in editor.backup_dir.iterdir()] == [src]
    assert not list(editor.source.parent.glob(".sky-*.tmp"))


def test_write_failure_is_recoverable(editor, monkeypatch):
    src = editor.original
    editor.change({501: 8})
    with monkeypatch.context() as patch:

        def io_failure(*args):
            raise OSError("disk full")

        patch.setattr(os, "fsync", io_failure)
        with pytest.raises(OSError, match="disk full"):
            editor.overwrite_with_backup()
        assert not list(editor.backup_dir.iterdir())
    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", io_failure)
        with pytest.raises(OSError, match="disk full"):
            editor.overwrite_with_backup()
    assert editor.dirty and editor.original == src == editor.source.read_bytes()
    assert [b.read_bytes() for b in editor.backup_dir.iterdir()] == [src]
    assert not list(editor.source.parent.glob(".sky-*.tmp"))


def test_corrupt_staged_file_fails_before_replace(tmp_path, monkeypatch):
    path = tmp_path / "file.sav"
    path.write_bytes(b"original")
    read = storage.read_limited

    def corrupted(temp, size):
        return b"error" if temp.suffix == ".tmp" else read(temp, size)

    monkeypatch.setattr(storage, "read_limited", corrupted)
    with pytest.raises(StorageError, match="write_verify"):
        storage.publish(path, b"edited", expected=b"original")
    assert path.read_bytes() == b"original" and list(tmp_path.iterdir()) == [path]


def test_csv_exports_current_quantities_and_escapes_spreadsheet_formulas(editor, tmp_path):
    editor.change({501: 6, 502: 0})
    name = '  =SUM(1,2) "Зелье"'
    editor.catalog = {501: replace(editor.item(501), name=name)}
    csv_path = editor.export_csv(tmp_path / "Inventory")
    assert csv_path.suffix == ".csv" and csv_path.read_bytes().startswith(b"\xef\xbb\xbf")
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        assert list(csv.reader(stream)) == [["ID", "Name", "Quantity"], ["501", "'" + name, "6"]]
    assert editor.source.read_bytes() == editor.original


def test_preferences_round_trip_and_fallbacks(tmp_path, monkeypatch):
    monkeypatch.setenv("SKY_EDITOR_HOME", str(tmp_path))
    prefs = Preferences()
    assert prefs.root == tmp_path
    assert prefs.language == "ru" and prefs.game == "fc" and prefs.autoload
    prefs.game, prefs.language, prefs.autoload = "3rd", "en", False
    prefs.favorites["fc"].update({502, 501})
    prefs.folders["sc"] = str(tmp_path / "Сохранения")
    prefs.save()
    assert not prefs.warning
    restored = Preferences()
    assert (restored.game, restored.language, restored.autoload) == ("3rd", "en", False)
    assert restored.folders == prefs.folders
    assert restored.favorites == {"fc": {501, 502}, "sc": set(), "3rd": set()}
    prefs.path.write_bytes(b"{broken")
    assert Preferences().warning
    untrusted = {"game": [], "language": 1, "fc": {"favorites": [True, -3, 3.4, "4", 5], "folder": "\0"}}
    prefs.path.write_text(json.dumps(untrusted), encoding="utf-8")
    clean = Preferences()
    assert clean.game == "fc" and clean.language == "ru" and not clean.folders
    assert clean.favorites["fc"] == {5}
    with monkeypatch.context() as patch:

        def deny(*args, **kwargs):
            raise PermissionError("locked")

        patch.setattr(storage, "publish", deny)
        clean.save()
        assert "locked" in clean.warning
    clean.save()
    assert not clean.warning


def test_validate_saves_continues_after_corrupt_input_and_can_repeat(tmp_path, capsys):
    root = tmp_path / "public" / "TC"
    root.mkdir(parents=True)
    damaged = root / "SVDAT001.sav"
    valid = root / "SVDAT002.SAV"
    damaged.write_bytes(b"partial")
    raw = sample(ADAPTERS["3rd"], {})
    valid.write_bytes(raw)
    args = [str(tmp_path), "--game", "3rd"]
    assert validate_saves(args) == 1
    log = capsys.readouterr()
    assert "1/2 passed" in log.out and "unexpected save size" in log.err
    assert valid.read_bytes() == raw and damaged.read_bytes() == b"partial"
    damaged.write_bytes(raw)
    assert validate_saves(args) == 0
    assert "2/2 passed" in capsys.readouterr().out
    assert {p.name: p.read_bytes() for p in root.iterdir()} == {valid.name: raw, damaged.name: raw}
    assert validate_saves([str(tmp_path), "--game", "fc"]) == 1
    assert "no .sav files" in capsys.readouterr().err


def test_parallel_editors_must_not_lose_an_update(editor, tmp_path, monkeypatch):
    first = editor
    second = EditorCore(first.game, tmp_path / "Second")
    second.open_file(first.source)
    first.change({501: 10})
    second.change({501: 11})
    original_replace = storage.os.replace

    def write_in_race(temp, path):
        if path == first.source:
            with pytest.raises(StorageError, match="save_busy"):
                second.overwrite_with_backup()
        return original_replace(temp, path)

    monkeypatch.setattr(storage.os, "replace", write_in_race)
    backup = first.overwrite_with_backup()
    assert first.adapter.read(first.source.read_bytes())[501] == 10
    assert backup.read_bytes() == second.original
    assert not first.dirty and second.dirty and not second.backup_dir.exists()
    assert not list(first.source.parent.glob(".sky-*.lock"))
    with pytest.raises(StorageError, match="changed_file"):
        second.overwrite_with_backup()


def _replace_with_matching_copy(slot):
    """Model a restored slot or a swapped profile with matching contents and time."""
    initial = slot.stat()
    replacement = slot.with_suffix(".new")
    replacement.write_bytes(slot.read_bytes())
    os.utime(replacement, ns=(initial.st_atime_ns, initial.st_mtime_ns))
    replacement.replace(slot)
    if os.path.samestat(initial, slot.stat()):
        pytest.skip("This filesystem cannot distinguish the two files")


def test_replacement_during_open_with_matching_timestamp_keeps_previous_work(
    editor, tmp_path, monkeypatch
):
    old_slot = editor.source
    editor.change({501: 12})
    new_slot = tmp_path / "other.sav"
    new_slot.write_bytes(sample(editor.adapter, {501: 30}))
    read = backend.read_limited

    def replace_after_read(path, size):
        blob = read(path, size)
        _replace_with_matching_copy(path)
        return blob

    monkeypatch.setattr(backend, "read_limited", replace_after_read)
    with pytest.raises(StorageError, match="changed_file"):
        editor.open_file(new_slot)
    assert editor.source == old_slot and editor.dirty and editor.items[501] == 12


@pytest.mark.parametrize("during_backup", [False, True])
def test_identical_replacement_is_not_the_opened_slot(editor, monkeypatch, during_backup):
    source = editor.source
    editor.change({501: 9})
    original_backup = editor.backup

    def restore_after_backup():
        path = original_backup()
        _replace_with_matching_copy(source)
        return path

    if during_backup:
        monkeypatch.setattr(editor, "backup", restore_after_backup)
    else:
        _replace_with_matching_copy(source)
    with pytest.raises(StorageError, match="changed_file"):
        editor.overwrite_with_backup()
    assert editor.dirty and editor.items[501] == 9
    assert source.read_bytes() == editor.original
    assert len(list(editor.backup_dir.glob("*.bak"))) == int(during_backup)
    assert not list(source.parent.glob(".sky-*"))


def test_external_in_place_write_during_final_check_is_preserved(editor, monkeypatch):
    source = editor.source
    editor.change({501: 21})
    external = sample(editor.adapter, {501: 71})
    read = storage.read_limited
    reads = 0

    def update_during_read(path, size):
        nonlocal reads
        data = read(path, size)
        if path == source:
            reads += 1
            if reads == 2:
                # The editor has read the old bytes while another writer commits new ones.
                stamp = source.stat().st_mtime_ns + 5_000_000_000
                source.write_bytes(external)
                os.utime(source, ns=(stamp, stamp))
        return data

    monkeypatch.setattr(storage, "read_limited", update_during_read)
    with pytest.raises(StorageError, match="changed_file"):
        editor.overwrite_with_backup()
    assert source.read_bytes() == external and editor.dirty and editor.items[501] == 21
    assert [b.read_bytes() for b in editor.backup_dir.iterdir()] == [editor.original]
    assert not list(source.parent.glob(".sky-*"))


def test_successful_overwrites_track_the_new_slot_and_each_backup(editor):
    for quantity in (5, 6):
        before = editor.original
        editor.change({501: quantity})
        backup = editor.overwrite_with_backup()
        assert backup.read_bytes() == before
        assert (
            editor.source.read_bytes()
            == editor.original
            == sample(editor.adapter, {501: quantity, 502: 2})
        )
        assert not editor.dirty


def test_missing_source_can_only_be_recovered_to_a_separate_path(editor, tmp_path):
    slot = editor.source.rename(tmp_path / "missing.sav")
    editor.open_file(slot)
    editor.change({501: 17})
    slot.unlink()
    with pytest.raises(StorageError, match="changed_file"):
        editor.overwrite_with_backup()
    for invalid in [slot, tmp_path / "subdir" / ".." / slot.name, slot.with_suffix("")]:
        with pytest.raises(StorageError, match="changed_file"):
            editor.save_copy(invalid)
    assert not slot.exists() and not (tmp_path / "subdir").exists()
    assert editor.backup().read_bytes() == editor.original
    assert editor.save_copy(tmp_path / "Recovered.sav").read_bytes() == editor.payload()
    assert editor.source == slot and editor.dirty and not slot.exists()


def test_destination_directory_cannot_turn_into_a_sibling_file(editor, tmp_path):
    directory = tmp_path / "Existing"
    directory.mkdir()
    for action in (editor.save_copy, editor.export_csv):
        for path in (directory, directory / ".."):
            with pytest.raises(IsADirectoryError):
                action(path)
    assert not list(tmp_path.glob("Existing.*")) and not list(directory.iterdir())


def test_unexpandable_source_is_a_handled_file_error(editor, monkeypatch):
    source = editor.source
    editor.change({501: 10})

    def unknown_user(path):
        raise RuntimeError("Cannot determine home directory")

    monkeypatch.setattr(Path, "expanduser", unknown_user)
    with pytest.raises(OSError, match="home directory"):
        editor.open_file(Path("~no-user/unavailable.sav"))
    assert editor.source == source and editor.dirty and editor.items[501] == 10


def test_malformed_paths_must_not_break_all_future_settings_writes(tmp_path):
    config = {
        "language": "en",
        "fc": {"folder": "invalid\ud800", "game_folder": "invalid\udfff"},
        "sc": {"folder": "s" * 32768, "game_folder": "i" * 32768},
        "3rd": {"folder": "Valid", "favorites": [501, 99999]},
    }
    (tmp_path / "settings.json").write_text(json.dumps(config), encoding="utf-8")
    settings = Preferences(tmp_path)
    assert settings.folders == {"3rd": "Valid"} and not settings.game_folders
    settings.favorites["fc"].add(502)
    settings.save()
    assert not settings.warning
    saved = Preferences(tmp_path)
    assert saved.language == "en" and saved.favorites == {"fc": {502}, "sc": set(), "3rd": {501}}


def test_independent_windows_merge_settings_without_losing_favorites(tmp_path):
    first = Preferences(tmp_path)
    first.favorites["fc"].update({501, 502})
    first.game_folders["3rd"] = "old"
    first.save()
    second = Preferences(tmp_path)
    first.favorites["fc"].difference_update({501})
    first.favorites["fc"].add(512)
    first.folders["fc"] = "saves"
    first.game_folders.pop("3rd")
    first.language = "en"
    first.save()
    second.favorites["fc"].add(510)
    second.favorites["sc"].add(606)
    second.autoload = False
    second.save()
    first.show_readonly = True
    first.save()
    result = Preferences(tmp_path)
    assert result.favorites == {"fc": {502, 510, 512}, "sc": {606}, "3rd": set()}
    assert result.language == "en" and not result.autoload and result.show_readonly
    assert result.folders == {"fc": "saves"} and not result.game_folders


def test_read_failure_cannot_overwrite_other_window_preferences(tmp_path, monkeypatch):
    first, second = Preferences(tmp_path), Preferences(tmp_path)
    first.favorites["fc"].update({501, 502})
    first.folders["fc"] = "primary"
    first.save()
    previous = first.path.read_bytes()
    second.favorites["fc"].add(606)
    read = storage.read_limited

    def deny_settings_file(path, size):
        if path == first.path:
            raise PermissionError("locked")
        return read(path, size)

    with monkeypatch.context() as patch:
        patch.setattr(storage, "read_limited", deny_settings_file)
        second.save()
        assert first.path.read_bytes() == previous
        assert "locked" in second.warning
    second.save()
    result = Preferences(tmp_path)
    assert not second.warning and result.favorites["fc"] == {501, 502, 606}
    assert result.folders == first.folders


def test_bad_json_can_be_replaced_by_valid_preferences(tmp_path):
    (tmp_path / "settings.json").write_bytes(b"{broken")
    prefs = Preferences(tmp_path)
    assert prefs.warning
    prefs.favorites["sc"].add(606)
    prefs.save()
    assert not prefs.warning and Preferences(tmp_path).favorites["sc"] == {606}


def _redirect_folder(path, target):
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(target), str(path))
    else:
        path.symlink_to(target, target_is_directory=True)


def test_redirected_profile_does_not_read_or_replace_unrelated_settings(tmp_path):
    external = tmp_path / "outside"
    external.mkdir()
    original = b'{"language": "en", "fc": {"favorites": [501]}}'
    other = external / "settings.json"
    other.write_bytes(original)
    profile = tmp_path / "Profile"
    prefs = Preferences(profile)
    _redirect_folder(profile, external)
    fresh = Preferences(profile)
    assert fresh.warning and not fresh.favorites["fc"]
    prefs.favorites["fc"].add(502)
    prefs.save()
    assert prefs.warning and other.read_bytes() == original
    assert list(external.iterdir()) == [other]


def test_bad_autoload_flag_does_not_discard_other_preferences(tmp_path):
    pending = Preferences(tmp_path)
    pending.favorites["sc"].add(506)
    pending.path.write_text('{"autoload":0,"language":"en","fc":{"favorites":[501]}}', encoding="utf-8")
    pending.save()
    result = Preferences(tmp_path)
    assert not result.autoload and result.language == "en" and not result.warning
    assert result.favorites["fc"] == {501} and result.favorites["sc"] == {506}


@pytest.mark.parametrize("level", ["parent", "game"])
def test_redirected_backup_aborts_before_modifying_slot(editor, tmp_path, level):
    outside = tmp_path / "outside"
    outside.mkdir()
    _redirect_folder(editor.backup_dir.parent if level == "parent" else editor.backup_dir, outside)
    editor.change({501: 12})
    for action in (editor.backup, editor.overwrite_with_backup):
        with pytest.raises(storage.RedirectedProfileError):
            action()
        assert not list(outside.iterdir())
        assert editor.source.read_bytes() == editor.original and editor.dirty
    assert editor.save_copy(tmp_path / "recovery.sav").read_bytes() == editor.payload()
