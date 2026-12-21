"""Offline release workflows in a real Qt event loop, with no live installation."""

from threading import Event
from time import monotonic

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QCheckBox

from sky_editor import update_feed as feed
from sky_editor.storage import Preferences
from tests.test_ui import answer, app, window  # noqa: F401

BODY = """### Windows x64
### English
- **Items.** Easier editing.
- Safe copies.

### Русский
- **Предметы.** Правка стала удобнее.
- Надёжные копии.

---
More links"""
RELEASE = feed.Release("1.2.0", BODY, 12345678, "a" * 64, "signed")


def wait_for(predicate):
    until = monotonic() + 3
    while not predicate() and monotonic() < until:
        QTest.qWait(15)
    assert predicate()


@pytest.fixture
def ready(window, monkeypatch, tmp_path):  # noqa: F811
    from sky_editor import updates

    monkeypatch.setattr(updates, "install_root", lambda: tmp_path)
    monkeypatch.setattr(updates, "verify", lambda *args: args[-2] == "signed")
    monkeypatch.setattr(feed, "check_latest", lambda *_: RELEASE)
    return window.updates


def test_settings_entry_and_merge(window, answer, monkeypatch):  # noqa: F811
    root = window.prefs.root
    other = Preferences(root)
    assert other.auto_updates
    monkeypatch.setattr(feed, "check_latest", lambda *_: None)
    answer("updates")
    window.settings()
    dlg = window.updates.dialog
    wait_for(lambda: window.t("up_current") in dlg.status.text())
    dlg.findChild(QCheckBox, "autoUpdates").click()
    dlg.reject()
    other.language = "en"
    other.save()
    assert not Preferences(root).auto_updates
    assert Preferences(root).language == "en"
    assert window.updates.job is None


@pytest.mark.parametrize(
    "language,expected,absent", [("en", "Safe copies", "Предметы"), ("ru", "Надёжные копии", "Items")]
)
def test_preview_only_then_later(ready, language, expected, absent, monkeypatch):
    attempted = []
    monkeypatch.setattr(feed, "download", lambda *_: attempted.append(True))
    ready.owner.set_language(language)
    ready.check()
    wait_for(lambda: ready.dialog is not None and ready.dialog.install.isVisible())
    dialog = ready.dialog
    assert "1.2.0" in dialog.status.text()
    assert dialog.install.text() == ("Обновить" if language == "ru" else "Update")
    assert dialog.dismiss.isDefault()
    notes = dialog.notes.toPlainText()
    assert expected in notes and absent not in notes and "More links" not in notes
    dialog.dismiss.click()
    assert ready.dialog is None and not attempted


def test_auto_check_joins_manual_request(ready, monkeypatch):
    gate, calls = Event(), []

    def check(*args):
        calls.append(True)
        gate.wait(2)
        return RELEASE

    monkeypatch.setattr(feed, "check_latest", check)
    ready.check(auto=True)
    ready.check(auto=True)
    wait_for(lambda: calls)
    assert ready.dialog is None
    ready.check()
    assert ready.dialog
    gate.set()
    wait_for(lambda: ready.dialog.install.isVisible())
    assert len(calls) == 1
    ready.dialog.reject()


def test_no_auto_when_disabled_and_no_silent_network_error(ready, monkeypatch):
    def offline(*args):
        raise feed.UpdateError("network")

    monkeypatch.setattr(feed, "check_latest", offline)
    ready.owner.prefs.auto_updates = False
    ready.check(auto=True)
    assert ready.job is None
    ready.owner.prefs.auto_updates = True
    ready.check(auto=True)
    wait_for(lambda: ready.job is None)
    assert not ready.dialog
    ready.check()
    wait_for(lambda: ready.job is None)
    assert ready.dialog.status.text() == ready.owner.t("up_network")
    ready.dialog.reject()


def test_tampered_metadata_never_offered(ready, monkeypatch):
    from sky_editor import updates

    monkeypatch.setattr(updates, "verify", lambda *_: False)
    ready.check()
    wait_for(lambda: ready.job is None)
    assert ready.dialog.status.text() == ready.owner.t("up_integrity")
    assert not ready.dialog.install.isVisible()
    ready.dialog.reject()


@pytest.mark.parametrize("kind", ["typed", "changed"])
def test_updates_preserve_pending_and_dirty(ready, kind, monkeypatch, tmp_path):
    from tests.test_adapters import sample

    w = ready.owner
    path = tmp_path / "SVDAT004.SAV"
    path.write_bytes(sample(w.core.adapter))
    assert w.open_path(path)
    if kind == "changed":
        w._change({501: 7})
    else:
        w.pending = True
    assert w.pending or w.core.dirty
    ready.check()
    wait_for(lambda: ready.job is None)
    assert not ready.dialog.install.isEnabled() and ready.dialog.notes.toPlainText()
    assert w.t("up_unsaved") in ready.dialog.hint.text()
    ready.dialog.reject()
    assert w.pending or w.core.dirty


def test_cancel_download_and_cleanup(ready, monkeypatch, tmp_path):
    def download(release, path, cancel, progress):
        path.write_bytes(b"partial")
        progress(12345)
        cancel.wait(2)
        path.unlink()
        raise feed.UpdateError("cancelled")

    monkeypatch.setattr(feed, "download", download)
    ready.check()
    wait_for(lambda: ready.dialog.install.isVisible())
    ready.dialog.install.click()
    wait_for(lambda: ready.dialog.progress.value() > 0)
    ready.dialog.dismiss.click()
    wait_for(lambda: ready.job is None)
    assert not list(tmp_path.glob(".sky-update-*"))
    assert ready.owner.isVisible()


def test_install_failure_keeps_editor(ready, monkeypatch, tmp_path):
    from sky_editor import updates

    def fail(*args):
        raise OSError("locked")

    monkeypatch.setattr(updates, "prepare_install", fail)
    monkeypatch.setattr(feed, "download", lambda r, p, *args: p.write_bytes(b"candidate") and p.stat())
    ready.check()
    wait_for(lambda: ready.dialog.install.isVisible())
    ready.dialog.install.click()
    wait_for(lambda: ready.job is None)
    assert ready.dialog.status.text() == ready.owner.t("up_write")
    assert ready.owner.isVisible() and not list(tmp_path.glob(".sky-update-*"))
    ready.dialog.reject()


def test_install_transfers_validated_file_only_on_click(ready, monkeypatch):
    from sky_editor import updates

    calls = []

    def prepare(path, *args):
        calls.append((path.read_bytes(), args))

    monkeypatch.setattr(updates, "prepare_install", prepare)
    monkeypatch.setattr(feed, "download", lambda r, p, *args: p.write_bytes(b"candidate") and p.stat())
    ready.check()
    wait_for(lambda: ready.dialog.install.isVisible())
    assert not calls
    ready.dialog.install.click()
    wait_for(lambda: not ready.owner.isVisible())
    assert calls == [(b"candidate", (RELEASE.sha256, RELEASE.version, RELEASE.signature, BODY))]


def test_worker_failure_is_not_install_success(ready, monkeypatch):
    from sky_editor import updates

    monkeypatch.setattr(feed, "download", lambda r, p, *args: p.write_bytes(b"candidate") and p.stat())

    def interrupted(*args):
        raise KeyError("unexpected failure")

    monkeypatch.setattr(updates, "prepare_install", interrupted)
    ready.check()
    wait_for(lambda: ready.dialog.install.isVisible())
    ready.dialog.install.click()
    wait_for(lambda: ready.job is None)
    assert ready.owner.isVisible() and ready.dialog.status.text() == ready.owner.t("up_write")
    ready.dialog.reject()


def test_never_unlink_foreign_file_after_failed_transfer(ready, monkeypatch, tmp_path):
    def replaced(r, path, *args):
        path.write_bytes(b"unrelated file")
        raise feed.UpdateError("write")

    monkeypatch.setattr(feed, "download", replaced)
    ready.check()
    wait_for(lambda: ready.dialog.install.isVisible())
    ready.dialog.install.click()
    wait_for(lambda: ready.job is None)
    assert [p.read_bytes() for p in tmp_path.glob(".sky-update-*/update.exe")] == [b"unrelated file"]
    ready.dialog.reject()


def test_auto_offer_waits_for_modal_and_minimize(ready):
    from PySide6.QtWidgets import QDialog

    owner = ready.owner
    owner.showMinimized()
    other = QDialog(owner)
    other.open()
    ready.check(auto=True)
    ready.job.thread.join(1)
    ready.poll()
    assert ready.dialog is None
    other.reject()
    ready.poll()
    assert ready.dialog is None
    owner.showNormal()
    ready.poll()
    assert ready.dialog and ready.dialog.isVisible()
    ready.dialog.reject()


def test_cancel_before_check_returns(ready, monkeypatch):
    gate = Event()

    def check(v, cancel):
        gate.wait(1)
        return RELEASE

    monkeypatch.setattr(feed, "check_latest", check)
    ready.check()
    job = ready.job
    ready.dialog.reject()
    gate.set()
    job.thread.join(2)
    assert not ready.dialog and job.cancel.is_set() and not ready.timer.isActive()


def test_quick_reopen_never_runs_parallel_checks(ready, monkeypatch):
    calls, gate = [], Event()

    def check(v, cancel):
        calls.append(True)
        gate.wait(2)
        return RELEASE

    monkeypatch.setattr(feed, "check_latest", check)
    try:
        for i in range(6):
            ready.check()
            QTest.qWait(20)
            ready.dialog.reject()
        ready.check()
        QTest.qWait(20)
        assert len(calls) == 1
    finally:
        gate.set()
    wait_for(lambda: ready.dialog.install.isVisible())
    ready.dialog.reject()


@pytest.mark.parametrize("auto", [True, False])
def test_preview_stays_on_screen_near_bottom(ready, auto):
    w = ready.owner
    screen = w.screen().availableGeometry()
    w.resize(900, 464)
    w.move(0, screen.bottom() - w.height() - 8)
    QTest.qWait(20)
    ready.check(auto=auto)
    wait_for(lambda: ready.dialog and ready.dialog.install.isVisible())
    dialog = ready.dialog
    assert screen.contains(dialog.frameGeometry())
    for button in (dialog.install, dialog.dismiss):
        assert screen.contains(button.mapToGlobal(button.rect().bottomRight()))
    dialog.reject()


def test_opt_out_survives_older_editor_rewriting_settings(tmp_path):
    import json

    p = Preferences(tmp_path)
    assert p.auto_updates
    p.auto_updates = False
    p.save()
    assert not p.warning
    legacy = json.loads(p.path.read_text("utf8"))
    legacy.pop("auto_updates", None)
    legacy["language"] = "en"
    p.path.write_text(json.dumps(legacy), "utf8")
    restarted = Preferences(tmp_path)
    assert not restarted.auto_updates and restarted.language == "en"
    restarted.auto_updates = True
    restarted.save()
    assert Preferences(tmp_path).auto_updates


@pytest.mark.parametrize("data", [b"null", b'"false"', b"1", b'{"value":true}', b"true" * 80])
def test_unreadable_opt_in_cannot_start_a_request(tmp_path, data):
    (tmp_path / "updates.json").write_bytes(data)
    assert not Preferences(tmp_path).auto_updates


def test_offer_has_readable_sections_and_compact_status(ready):
    ready.owner.resize(1440, 810)
    ready.check()
    wait_for(lambda: ready.dialog and ready.dialog.install.isVisible())
    dialog = ready.dialog
    height = dialog.height()
    assert dialog.notes.toPlainText().count("\n\n") >= 1
    dialog.show_result("network", None)
    assert dialog.retry.isVisible() and not dialog.notes.isVisible()
    assert dialog.height() < height
    dialog.reject()
