from __future__ import annotations

import hashlib
import os
import sys
import tempfile
from pathlib import Path

import pytest

from sky_editor import update_install as installer


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def package(tmp_path, monkeypatch):
    target = tmp_path / "Новая папка с пробелами" / "Sky editor 1.0.4.exe"
    target.parent.mkdir()
    target.write_bytes(b"old editor")
    stage = Path(tempfile.mkdtemp(prefix=".sky-update-", dir=target.parent))
    update = stage / "update.exe"
    update.write_bytes(b"new editor")
    monkeypatch.setattr(installer, "VERSION", "1.0.4")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(target))
    monkeypatch.setattr(installer, "_trusted", lambda *args: args[-2:] == ("signature", "notes"))
    return target, update


def prepare(update, digest=None, version="1.1.0", signature="signature"):
    return installer.prepare_install(update, digest or sha(update), version, signature, "notes")


def test_regular_startup_and_source_checkout_cannot_install(package, monkeypatch):
    target, update = package
    monkeypatch.setattr(sys, "argv", [str(target), "--self-test"])
    assert installer.handle_update_args() is None
    monkeypatch.setattr(sys, "frozen", False)
    monkeypatch.setattr(sys, "argv", [str(target), "--install-update"])
    assert installer.handle_update_args() != 0
    with pytest.raises(ValueError):
        prepare(update)


@pytest.mark.parametrize("version", ["1.0.4", "0.9.9", "1.0.3", "1.1.0rc", "2.0", "1.02.0"])
def test_rejects_non_upgrade(package, version):
    target, update = package
    with pytest.raises(ValueError):
        prepare(update, version=version)
    assert target.read_bytes() == b"old editor"
    assert list(update.parent.iterdir()) == [update]


def test_reject_changed_download_or_wrong_signature(package):
    target, update = package
    with pytest.raises(ValueError):
        prepare(update, sha(target))
    with pytest.raises(ValueError):
        prepare(update, signature="incorrect")
    assert list(update.parent.iterdir()) == [update]


def test_reject_outside_folder_and_hardlinks(package):
    target, update = package
    wrong = target.parent / "update.exe"
    wrong.write_bytes(update.read_bytes())
    with pytest.raises(ValueError):
        prepare(wrong)
    os.link(update, target.parent / "link.exe")
    with pytest.raises(ValueError):
        prepare(update)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows EXE replacement")
def test_staging_protects_files_on_spawn_failure(package, monkeypatch):
    target, update = package

    def fail(*args, **kwargs):
        raise OSError("Access denied")

    monkeypatch.setattr(installer.subprocess, "Popen", fail)
    with pytest.raises(OSError):
        prepare(update)
    assert list(update.parent.iterdir()) == [update]
    assert target.read_bytes() == b"old editor"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows EXE replacement")
@pytest.mark.parametrize("substitution", ["manifest", "helper", "directory", "modified"])
def test_spawn_failure_cleanup_respects_file_and_folder_identity(package, monkeypatch, substitution):
    target, update = package
    stage = update.parent
    files = []

    def fail(helper, *_args, **_kwargs):
        manifest = stage / "release.json"
        if substitution == "directory":
            # Move the original two files to a replacement directory with the same name.
            previous = stage.rename(stage.with_name("previous"))
            stage.mkdir()
            for path in (manifest, helper):
                (previous / path.name).rename(path)
                files.append((path, path.read_bytes()))
        elif substitution == "modified":
            helper.write_bytes(b"unexpected change")
            files.append((helper, helper.read_bytes()))
        else:
            path = manifest if substitution == "manifest" else helper
            original = path.rename(stage / "previous")
            # Even a new file containing the same bytes is not ours to delete.
            replacement = b"unrelated file" if substitution == "manifest" else original.read_bytes()
            path.write_bytes(replacement)
            files.append((path, replacement))
        raise OSError("spawn failed")

    monkeypatch.setattr(installer, "_spawn", fail)
    with pytest.raises(OSError, match="spawn failed"):
        prepare(update)
    assert files and all(path.exists() and path.read_bytes() == data for path, data in files)
    assert target.read_bytes() == b"old editor"


@pytest.fixture
def prepared(package, monkeypatch):
    target, update = package
    calls = []

    def launch(args, **kwargs):
        calls.append((args, kwargs))
        return object()

    monkeypatch.setattr(installer.subprocess, "Popen", launch)
    prepare(update)
    args, kwargs = calls.pop()
    assert kwargs["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    monkeypatch.setenv("SKY_UPDATE_TICKET", kwargs["env"].get("SKY_UPDATE_TICKET", ""))
    assert not kwargs.get("shell")
    assert args[1:] == ["--install-update"]
    helper = Path(args[0])
    assert helper.read_bytes() == target.read_bytes()
    monkeypatch.setattr(sys, "executable", str(helper))
    monkeypatch.setattr(sys, "argv", [str(helper), *args[1:]])
    monkeypatch.setattr(installer, "_alert", lambda *args: None)
    monkeypatch.setattr(installer, "_self_test", lambda *args: None)
    monkeypatch.setattr(installer, "_restart", lambda *args: None)
    monkeypatch.setattr(installer, "_WAIT", 0)
    return target, update


pytest_windows = pytest.mark.skipif(sys.platform != "win32", reason="Windows EXE replacement")


@pytest_windows
def test_replace_real_windows_files(prepared):
    target, update = prepared
    assert installer.handle_update_args() == 0
    assert target.read_bytes() == b"new editor"
    assert not update.exists()
    assert not (update.parent / "previous.exe").exists()


@pytest_windows
def test_acknowledged_restart_with_locked_marker(package, monkeypatch):
    target, staged = package
    locks = []

    def launch(*args, **kwargs):
        token = kwargs["SKY_UPDATE_HANDOFF"].split(":")[-1]
        locks.append((staged.parent / token).open("xb"))

    monkeypatch.setattr(installer, "_spawn", launch)
    try:
        installer._restart(target, sha(target), staged.parent, sha(target))
    finally:
        for lock in locks:
            lock.close()


@pytest_windows
def test_locked_backup_after_acknowledgement_does_not_fail_install(prepared, monkeypatch):
    target, staged = prepared
    previous = staged.parent / "previous.exe"
    locks = []
    alerts = []
    monkeypatch.setattr(installer, "_restart", lambda *_: locks.append(previous.open("rb")))
    monkeypatch.setattr(installer, "_alert", lambda *_: alerts.append(True))
    try:
        assert installer.handle_update_args() == 0
        assert target.read_bytes() == b"new editor"
        assert previous.read_bytes() == b"old editor"
        assert not alerts
    finally:
        for lock in locks:
            lock.close()


@pytest_windows
@pytest.mark.parametrize("path", ["target", "update", "manifest", "backup"])
def test_do_not_replace_unrelated_files(prepared, path):
    target, update = prepared
    wrong = {
        "target": target,
        "update": update,
        "manifest": update.parent / "release.json",
        "backup": update.parent / "previous.exe",
    }[path]
    wrong.write_bytes(b"unrelated file")
    assert installer.handle_update_args() != 0
    assert wrong.read_bytes() == b"unrelated file"
    if path != "target":
        assert target.read_bytes() == b"old editor"


@pytest_windows
def test_live_executable_lock_does_not_destroy_old_version(prepared):
    target, _update = prepared
    with target.open("rb"):
        assert installer.handle_update_args() != 0
    assert target.read_bytes() == b"old editor"


@pytest_windows
@pytest.mark.parametrize("phase", ["check", "launch"])
def test_update_failure_preserves_working_copy(prepared, monkeypatch, phase):
    target, _update = prepared

    def check(*args):
        if phase == "check":
            raise ValueError("self test failed")

    def launch(*args):
        if phase == "launch" and target.read_bytes() != b"old editor":
            raise OSError("restart denied")

    monkeypatch.setattr(installer, "_self_test", check)
    monkeypatch.setattr(installer, "_restart", launch)
    assert installer.handle_update_args() != 0
    assert target.read_bytes() == b"old editor"


@pytest_windows
def test_helper_refuses_tampered_signature(prepared, monkeypatch):
    target, _update = prepared
    monkeypatch.setattr(installer, "_trusted", lambda *args: False)
    assert installer.handle_update_args() != 0
    assert target.read_bytes() == b"old editor"


@pytest_windows
def test_timed_out_check_stops_its_private_process_tree(tmp_path):
    import _winapi

    # Model PyInstaller's one-file bootloader and the program it launches.
    # The short-lived fixtures also exit on their own if the test fails.
    marker = tmp_path / "child.pid"
    child = (
        "import os,pathlib,time; pathlib.Path('child.pid').write_text(str(os.getpid())); time.sleep(8)"
    )
    launcher = f"import subprocess,sys; subprocess.run([sys.executable,'-c',{child!r}])"
    with pytest.raises(OSError, match="timed out"):
        installer._run_check([sys.executable, "-c", launcher], tmp_path, os.environ.copy(), 3000)
    pid = int(marker.read_text())
    try:
        handle = _winapi.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    except OSError as exc:
        assert exc.winerror == 87  # Process ID no longer exists.
    else:
        try:
            assert _winapi.WaitForSingleObject(handle, 0) == _winapi.WAIT_OBJECT_0
        finally:
            _winapi.CloseHandle(handle)


@pytest_windows
def test_private_check_exit_status(tmp_path):
    installer._run_check([sys.executable, "-c", "pass"], tmp_path, os.environ.copy(), 10000)
    with pytest.raises(ValueError):
        installer._run_check(
            [sys.executable, "-c", "raise SystemExit(1)"], tmp_path, os.environ.copy(), 10000
        )


@pytest_windows
def test_direct_helper_without_parent_handoff_is_rejected(prepared, monkeypatch):
    target, _ = prepared
    monkeypatch.delenv("SKY_UPDATE_TICKET", raising=False)
    assert installer.handle_update_args() == 1
    assert target.read_bytes() == b"old editor"


@pytest_windows
def test_update_cannot_be_retargeted_to_another_identical_installation(prepared):
    import json

    target, staged = prepared
    other = target.parent / "other.exe"
    other.write_bytes(target.read_bytes())
    manifest = staged.parent / "release.json"
    spec = json.loads(manifest.read_text())
    spec[0] = other.name
    manifest.write_text(json.dumps(spec))
    assert installer.handle_update_args() == 1
    assert other.read_bytes() == b"old editor"


@pytest_windows
def test_handoff_acknowledged_on_ui_start_only(package, monkeypatch):
    import time

    target, staged = package
    old = sha(target)
    helper = staged.parent / f"helper-{old[:16]}.exe"
    helper.write_bytes(target.read_bytes())
    staged.unlink()
    token = "5" * 32
    marker = staged.parent / token
    monkeypatch.setenv("SKY_UPDATE_HANDOFF", f"{staged.parent.name}:{old}:{token}")
    monkeypatch.setattr(sys, "argv", [str(target)])
    assert installer.handle_update_args() is None
    assert not marker.exists() and "SKY_UPDATE_HANDOFF" not in os.environ
    with helper.open("rb"):
        start = time.monotonic()
        installer.acknowledge_startup()
        assert time.monotonic() - start < 1
        while time.monotonic() - start < 3 and not marker.exists():
            time.sleep(0.025)
        assert marker.exists()
        marker.unlink()
    while time.monotonic() - start < 5 and staged.parent.exists():
        time.sleep(0.1)
    assert not staged.parent.exists()


@pytest_windows
@pytest.mark.parametrize("relative", [True, False])
def test_handoff_cannot_target_another_directory(package, monkeypatch, relative):
    target, _staged = package
    different = Path(tempfile.mkdtemp(prefix=".sky-update-", dir=target.parent.parent))
    old = sha(target)
    helper = different / f"helper-{old[:16]}.exe"
    helper.write_bytes(target.read_bytes())
    folder = str(Path("..") / different.name) if relative else str(different)
    monkeypatch.setenv("SKY_UPDATE_HANDOFF", f"{folder}:{old}:{'2' * 32}")
    monkeypatch.setattr(sys, "argv", [str(target)])
    assert installer.handle_update_args() is None
    installer.acknowledge_startup()
    assert list(different.iterdir()) == [helper]


@pytest_windows
def test_helper_refuses_wrong_manifest_target(prepared):
    target, update = prepared
    import json

    other = target.parent.parent / target.name
    other.write_bytes(target.read_bytes())
    manifest = update.parent / "release.json"
    values = json.loads(manifest.read_text())
    values[0] = str(other)
    manifest.write_text(json.dumps(values))
    assert installer.handle_update_args() != 0
    assert other.read_bytes() == b"old editor"
