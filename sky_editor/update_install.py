"""Install a verified newer build beside the original portable Windows EXE.

The helper is a copy of the running editor. It only replaces its own exact twin.
Neither a destination path nor a download URL is accepted on the command line.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager, suppress
from pathlib import Path

from . import TITLE, VERSION
from .storage import read_limited, transaction_lock, unchanged
from .update_trust import verify as _trusted

_WAIT = 15
_STAGE = re.compile(r"\.sky-update-[a-z0-9_]{8}")
_HANDOFF = "SKY_UPDATE_HANDOFF"
_TICKET = "SKY_UPDATE_TICKET"
_FLAG = "--install-update"
_pending: tuple[Path, str, str] | None = None


def _require(valid: object) -> None:
    if not valid:
        raise ValueError("Invalid editor update")


def _version(version: str) -> tuple[int, ...]:
    _require(re.fullmatch(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}", version))
    return tuple(map(int, version.split(".")))


def _folder(folder: Path) -> None:
    _require(_STAGE.fullmatch(folder.name))
    _require(folder.resolve(strict=True) == folder and folder.is_dir() and not folder.is_junction())


def _plain(path: Path) -> None:
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and path.resolve(strict=True) == path)
    _require(not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


@contextmanager
def _locked(path: Path):
    """Deny writes and replacement during verification and CreateProcess."""
    import _winapi
    import msvcrt

    _plain(path)
    handle = _winapi.CreateFile(str(path), 0x80000000, 1, 0, 3, 0, 0)  # GENERIC_READ, SHARE_READ
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except OSError:
        _winapi.CloseHandle(handle)
        raise
    with os.fdopen(fd, "rb") as stream:
        _plain(path)
        _require(os.path.samestat(path.stat(), os.fstat(fd)))
        yield stream


def _digest(path: Path) -> str:
    with _locked(path) as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _verify(path: Path, version: str, digest: str, signature: str, notes: str) -> None:
    _require(_version(version) > _version(VERSION))
    _require(
        _digest(path) == digest and _trusted(version, path.stat().st_size, digest, signature, notes)
    )


def _spawn(path: Path, digest: str, *args: str, **environment: str) -> subprocess.Popen:
    with _locked(path) as stream:
        _require(hashlib.file_digest(stream, "sha256").hexdigest() == digest)
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1", **environment)
        return subprocess.Popen([str(path), *args], cwd=path.parent, env=env)


def prepare_install(
    staged: Path, sha256: str, version: str, signature: str, notes: str
) -> subprocess.Popen:
    """On success the caller must close the editor and leave the folder to the helper."""
    _require(sys.platform == "win32" and getattr(sys, "frozen", False))
    target, folder = Path(sys.executable), staged.parent
    _require(staged.name == "update.exe" and folder.parent == target.parent)
    _folder(folder)
    directory = folder.stat()
    _require(list(folder.iterdir()) == [staged])
    _verify(staged, version, sha256, signature, notes)
    manifest = folder / "release.json"
    old = _digest(target)
    helper = folder / f"helper-{old[:16]}.exe"
    created = {}
    completed = {}
    try:
        data = json.dumps([target.name, version, sha256, signature, notes], ensure_ascii=False).encode()
        _require(len(data) <= 1024 * 1024)
        with manifest.open("xb") as file:
            created[manifest] = os.fstat(file.fileno())
            file.write(data)
        completed[manifest] = hashlib.sha256(data).hexdigest()
        with _locked(target) as src, helper.open("xb") as dst:
            created[helper] = os.fstat(dst.fileno())
            shutil.copyfileobj(src, dst)
        completed[helper] = old
        return _spawn(helper, old, _FLAG, **{_TICKET: completed[manifest]})
    except (OSError, ValueError):
        for path, identity in created.items():
            with suppress(OSError, ValueError, RuntimeError):
                _folder(folder)
                _require(os.path.samestat(directory, folder.stat()))
                _plain(path)
                _require(path not in completed or _digest(path) == completed[path])
                _require(os.path.samestat(identity, path.stat()))
                path.unlink()
        raise


def _run_check(args: list[str], cwd: Path, env: dict[str, str], timeout_ms: int) -> None:
    """Run only the disposable self-test inside a private Windows job.

    Start suspended so that even a fast PyInstaller bootloader cannot create an
    untracked GUI process between CreateProcess and AssignProcessToJobObject.
    """
    import _winapi

    class Limits(ctypes.Structure):
        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION (Windows x64)
        _fields_ = [
            ("TimeLimits", ctypes.c_int64 * 2),
            ("LimitFlags", ctypes.c_ulong),
            ("WorkingSetLimits", ctypes.c_size_t * 2),
            ("ActiveProcessLimit", ctypes.c_ulong),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", ctypes.c_ulong),
            ("SchedulingClass", ctypes.c_ulong),
            ("IoCounters", ctypes.c_uint64 * 6),
            ("MemoryLimitsAndPeaks", ctypes.c_size_t * 4),
        ]

    class ProcessList(ctypes.Structure):
        _fields_ = [
            ("Assigned", ctypes.c_ulong),
            ("Count", ctypes.c_ulong),
            ("Ids", ctypes.c_size_t * 16),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    ptr = ctypes.c_void_p
    kernel.CreateJobObjectW.restype = ptr
    kernel.SetInformationJobObject.argtypes = [ptr, ctypes.c_int, ptr, ctypes.c_ulong]
    kernel.QueryInformationJobObject.argtypes = [ptr, ctypes.c_int, ptr, ctypes.c_ulong, ptr]
    kernel.AssignProcessToJobObject.argtypes = [ptr, ptr]
    kernel.ResumeThread.argtypes = [ptr]
    kernel.TerminateJobObject.argtypes = [ptr, ctypes.c_uint]
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        # KILL_ON_JOB_CLOSE | ACTIVE_PROCESS. The bootloader normally needs two slots.
        limits = Limits(LimitFlags=0x2008, ActiveProcessLimit=16)
        if not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise ctypes.WinError(ctypes.get_last_error())
        process, thread, _, _ = _winapi.CreateProcess(
            args[0],
            subprocess.list2cmdline(args),
            None,
            None,
            False,
            _winapi.CREATE_NO_WINDOW | 4,  # CREATE_SUSPENDED
            env,
            str(cwd),
            subprocess.STARTUPINFO(),
        )
        try:
            if not kernel.AssignProcessToJobObject(job, process):
                error = ctypes.get_last_error()
                _winapi.TerminateProcess(process, 1)
                _winapi.WaitForSingleObject(process, 10000)
                raise ctypes.WinError(error)
            if kernel.ResumeThread(thread) == -1:
                raise ctypes.WinError(ctypes.get_last_error())
            if _winapi.WaitForSingleObject(process, timeout_ms) == _winapi.WAIT_TIMEOUT:
                # Windows can report zero active job members before their process
                # objects are signaled. Keep handles until exit actually completes.
                members = ProcessList()
                if not kernel.QueryInformationJobObject(
                    job, 3, ctypes.byref(members), ctypes.sizeof(members), None
                ):
                    raise ctypes.WinError(ctypes.get_last_error())
                handles = []
                try:
                    for pid in members.Ids[: members.Count]:
                        try:
                            handles.append(_winapi.OpenProcess(0x00100000, False, pid))
                        except OSError as exc:
                            if exc.winerror != 87:  # Process already gone.
                                raise
                    if not kernel.TerminateJobObject(job, 1):
                        raise ctypes.WinError(ctypes.get_last_error())
                    if (
                        handles
                        and _winapi.WaitForMultipleObjects(handles, True, 10000) == _winapi.WAIT_TIMEOUT
                    ):
                        raise OSError("Startup test shutdown timed out")
                finally:
                    for handle in handles:
                        _winapi.CloseHandle(handle)
                raise OSError("Startup test timed out")
            _require(_winapi.GetExitCodeProcess(process) == 0)
        finally:
            _winapi.CloseHandle(thread)
            _winapi.CloseHandle(process)
    finally:
        _winapi.CloseHandle(job)


def _self_test(path: Path, digest: str) -> None:
    with tempfile.TemporaryDirectory(prefix="sky-check-") as directory:
        root = Path(directory)
        env = dict(
            os.environ,
            PYINSTALLER_RESET_ENVIRONMENT="1",
            USERPROFILE=directory,
            APPDATA=str(root / "roaming"),
            LOCALAPPDATA=str(root / "local"),
            SKY_EDITOR_HOME=str(root / "editor"),
            SKY_STEAM_COMMON=directory,
            SKY_EXPECT_GAME_ICONS="0",
        )
        with _locked(path) as stream:
            _require(hashlib.file_digest(stream, "sha256").hexdigest() == digest)
            _run_check([str(path), "--self-test"], root, env, 120_000)


def _replace(target: Path, update: Path, backup: Path, old: str, digest: str) -> None:
    """Wait for the original PyInstaller bootloader and other EXE locks to clear."""
    replace = ctypes.WinDLL("kernel32", use_last_error=True).ReplaceFileW
    replace.argtypes = [ctypes.c_wchar_p] * 3 + [ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
    deadline = time.monotonic() + _WAIT
    while True:
        _folder(update.parent)
        _require(not os.path.lexists(backup))
        _require(_digest(target) == old and _digest(update) == digest)
        if replace(str(target), str(update), str(backup), 0, None, None):
            return
        error = ctypes.get_last_error()
        if error not in (5, 32, 33) or time.monotonic() >= deadline or os.path.lexists(backup):
            raise ctypes.WinError(error)
        time.sleep(0.25)


def _restart(target: Path, digest: str, folder: Path, old: str) -> None:
    # Let the new process acknowledge initialization before deleting the rollback copy.
    token = os.urandom(16).hex()
    child = _spawn(target, digest, **{_HANDOFF: f"{folder.name}:{old}:{token}"})
    marker = folder / token
    deadline = time.monotonic() + 60
    while not marker.is_file():
        if child.poll() is not None or time.monotonic() >= deadline:
            raise OSError("Restart failed")
        time.sleep(0.1)
    # Startup is committed. A scanner locking the marker is not a startup failure.
    with suppress(OSError):
        marker.unlink()


def _cleanup(folder: Path, old: str, token: str) -> None:
    # The helper remains locked until both it and its bootloader have exited.
    # A missing acknowledgement makes the helper retain the recovery copy.
    with suppress(OSError, ValueError, RuntimeError):
        helper = folder / f"helper-{old[:16]}.exe"
        _folder(folder)
        identity = helper.stat()
        _require(_digest(helper) == old)
        (folder / token).touch(exist_ok=False)
        deadline = time.monotonic() + 10
        while True:
            try:
                _folder(folder)
                _plain(helper)
                _require(unchanged(identity, helper.stat()))
                helper.unlink()
                folder.rmdir()
                return
            except PermissionError:
                if time.monotonic() >= deadline:
                    return
                time.sleep(0.1)


def acknowledge_startup() -> None:
    """Call after window.show(), never from a self-test or failed startup."""
    global _pending
    handoff, _pending = _pending, None
    if handoff:
        threading.Thread(target=_cleanup, args=handoff, daemon=True).start()


def _install(helper: Path, ticket: str) -> int:
    folder = helper.parent
    _folder(folder)
    old = _digest(helper)
    _require(helper.name == f"helper-{old[:16]}.exe")
    manifest, staged, backup = (folder / n for n in ("release.json", "update.exe", "previous.exe"))
    _plain(manifest)
    data = read_limited(manifest, 1024 * 1024)
    _require(hashlib.sha256(data).hexdigest() == ticket)
    values = json.loads(data)
    _require(isinstance(values, list) and all(isinstance(s, str) for s in values))
    name, version, digest, signature, notes = values
    _require(Path(name).name == name and ":" not in name and name.lower().endswith(".exe"))
    target = folder.parent / name
    _require(_digest(target) == old and not os.path.lexists(backup))
    _verify(staged, version, digest, signature, notes)
    with transaction_lock(target):
        try:
            _self_test(staged, digest)
            _replace(target, staged, backup, old, digest)
            _require(_digest(backup) == old)
            _restart(target, digest, folder, old)
        except (ValueError, OSError):
            # A failed ReplaceFileW may already have moved the previous file.
            if (
                backup.exists()
                and _digest(backup) == old
                and (not os.path.lexists(target) or _digest(target) == digest)
            ):
                os.replace(backup, target)
            if _digest(target) == old:
                _alert(folder)
                _restart(target, old, folder, old)
                return 1
            raise
        finally:
            # Never recursively remove a staging folder or overwrite a foreign file.
            with suppress(OSError, ValueError):
                if staged.exists() and _digest(staged) == digest:
                    staged.unlink()
            with suppress(OSError, ValueError):
                if _digest(manifest) == ticket:
                    manifest.unlink()
        # A locked backup may remain for manual cleanup. The new GUI is already live.
        with suppress(OSError, ValueError, RuntimeError):
            if _digest(backup) == old:
                backup.unlink()
        return 0


def _alert(folder: Path) -> None:
    message = (
        "Не удалось завершить обновление. Закройте другие окна редактора и повторите попытку.\n"
        "Update failed. Close other editor windows and try again."
    )
    if (folder / "previous.exe").exists():
        message += f"\n\nРезервная копия / Backup\n{folder / 'previous.exe'}"
    ctypes.windll.user32.MessageBoxW(None, message, TITLE, 0x10)


def handle_update_args() -> int | None:
    """Handle private update mode before argparse and QApplication creation."""
    global _pending
    _pending = None
    frozen = sys.platform == "win32" and getattr(sys, "frozen", False)
    handoff = os.environ.pop(_HANDOFF, None)
    ticket = os.environ.pop(_TICKET, None)
    if handoff and frozen and not sys.argv[1:]:
        fields = handoff.split(":")
        if (
            len(fields) == 3
            and _STAGE.fullmatch(fields[0])
            and re.fullmatch("[0-9a-f]{64}", fields[1])
            and re.fullmatch("[0-9a-f]{32}", fields[2])
        ):
            _pending = Path(sys.executable).parent / fields[0], fields[1], fields[2]
    if sys.argv[1:] != [_FLAG]:
        return None
    if not frozen or not ticket:
        return 1
    try:
        return _install(Path(sys.executable), ticket)
    except (OSError, ValueError, RuntimeError):
        _alert(Path(sys.executable).parent)
        return 1
