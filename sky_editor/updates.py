"""Portable editor updates. Only the GUI thread touches widgets and inventory state."""

from __future__ import annotations

import logging
import os
import re
import sys
import tempfile
from contextlib import suppress
from pathlib import Path
from threading import Event, Thread

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QColor, QFont, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QApplication, QCheckBox, QPlainTextEdit, QProgressBar

from . import VERSION
from .dialogs import Dialog
from .hud import button
from .update_install import prepare_install
from .update_trust import verify


def install_root() -> Path | None:
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return None


def localized_notes(body, language):
    """Use only the requested section. Never render remote markup or open links."""
    section = "Русский" if language == "ru" else "English"
    parts = re.split(r"(?m)^### (English|Русский)[ \t]*$", body)
    if section in parts[1::2]:
        body = parts[parts.index(section, 1) + 1]
    body = body.split("\n---", 1)[0].strip()
    lines = []
    for line in body.splitlines():
        if line.startswith("[") and "](" in line:
            continue
        line = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", line)
        line = re.sub(r"^[-*] ", "•  ", line.replace("**", "").replace("\x60", ""))
        if line.startswith("•  ") and lines and lines[-1]:
            lines.append("")
        lines.append(line)
    return "\n".join(lines).strip() or body


class UpdateDialog(Dialog):
    def __init__(self, owner, controller):
        t = owner.t
        super().__init__(owner, t("up_title"), width=600)
        self.setObjectName("updateDialog")
        self.controller = controller
        self.content.setSpacing(10)
        self.status = self.message("", "subheading")
        self.details = self.message(t("up_details", v=VERSION), "muted")
        self.notes = self.append(QPlainTextEdit(), 1)
        self.notes.setAccessibleName(t("up_notes"))
        self.notes.setTabChangesFocus(True)
        self.notes.setReadOnly(True)
        self.notes.setMinimumHeight(116)
        self.notes.hide()
        self.progress = self.append(QProgressBar())
        self.progress.setAccessibleName(t("up_download", v=""))
        self.progress.hide()
        self.hint = self.message(t("up_privacy"), "muted")
        self.auto = self.append(QCheckBox(t("up_auto")))
        self.auto.setObjectName("autoUpdates")
        self.auto.setChecked(owner.prefs.auto_updates)
        self.auto.toggled.connect(self.toggle)
        self.dismiss = button("dismissUpdate", self.reject)
        self.retry = button("retryUpdate", controller.check, role="primary", text=t("up_retry"))
        self.install = button(
            "installUpdate", controller.start_download, role="save", text=t("up_install")
        )
        for action in (self.retry, self.dismiss, self.install):
            action.setAutoDefault(False)
            action.setMinimumSize(115, 36)
            self.actions.addWidget(action)
        self.dismiss.setDefault(True)
        self.checking()

    def toggle(self, enabled):
        self.owner.prefs.auto_updates = enabled
        self.owner.preferences_changed()
        if self.owner.prefs.warning:
            self.hint.setText(self.t("prefs_error"))

    def checking(self):
        self.retry.hide()
        self.install.hide()
        self.notes.hide()
        self.progress.hide()
        self.auto.setEnabled(True)
        self.status.setText(self.t("up_check"))
        self.details.setText(self.t("up_details", v=VERSION))
        self.hint.setText(self.t("up_privacy"))
        self.dismiss.setText(self.t("cancel"))

    def show_notes(self, body):
        self.notes.setPlainText(localized_notes(body, self.t.language))
        heading = QTextCharFormat()
        heading.setFontWeight(QFont.Weight.DemiBold)
        heading.setForeground(QColor("#ffdb91"))
        cursor = QTextCursor(self.notes.document())
        for _ in range(100):
            line = cursor.block().text()
            if line.startswith("•  ") and 0 < line.find(". ") < 55:
                # Qt cursor offsets are UTF-16 code units.
                length = len(line.split(". ", 1)[0].encode("utf-16-le")) // 2 + 1
                cursor.setPosition(cursor.block().position() + length, QTextCursor.MoveMode.KeepAnchor)
                cursor.mergeCharFormat(heading)
            if not cursor.movePosition(QTextCursor.MoveOperation.NextBlock):
                break
        self.notes.show()

    def show_result(self, code, release):
        self.checking()
        self.dismiss.setText(self.t("close"))
        if code:
            self.status.setText(self.t("up_" + code))
            self.hint.setText(self.t("up_write_hint" if code == "write" else "up_unchanged"))
            self.retry.show()
        elif release is None:
            self.status.setText(self.t("up_current"))
        else:
            self.status.setText(self.t("up_available", v=release.version))
            mb = f"{release.size / 1_000_000:.1f}"
            if self.t.language == "ru":
                mb = mb.replace(".", ",")
            self.details.setText(self.details.text() + "   ·   " + self.t("up_size", n=mb))
            self.show_notes(release.notes)
            self.hint.setText(self.t("up_hint"))
            self.dismiss.setText(self.t("up_later"))
            self.install.show()
            self.install.setEnabled(self.controller.can_install())
            self.resize(self.width(), min(490, self.owner.height() - 34))
        if self.notes.isHidden():
            self.adjustSize()
        self.place()
        self.dismiss.setFocus()

    def place(self):
        # A manual check first opens a short dialog. Recenter the larger
        # preview within the current monitor, including its Windows frame.
        self.layout().activate()
        area = self.owner.screen().availableGeometry()
        rect = self.frameGeometry()
        rect.moveCenter(self.owner.frameGeometry().center())
        self.move(
            max(area.left(), min(rect.left(), area.right() - rect.width() + 1)),
            max(area.top(), min(rect.top(), area.bottom() - rect.height() + 1)),
        )

    def reject(self):
        if self.controller.allow_close():
            super().reject()


class _Job:
    """A single blocking operation with a Qt-free worker and cooperative cancellation."""

    def __init__(self, phase, release=None, path=None, identity=None):
        self.phase = phase
        self.release = release
        self.path = path
        self.cancel = Event()
        self.received = 0
        self.identity = identity
        # Success is explicit. A thread that cannot start or dies unexpectedly
        # must never cause the editor to exit or advance the installer.
        self.error = "network" if phase == "check" else "write"
        self.thread = Thread(target=self.run, name="SkyUpdate", daemon=phase == "check")

    def report(self, n):
        self.received = n

    def run(self):
        from . import update_feed as feed

        try:
            if self.phase == "check":
                self.release = feed.check_latest(VERSION, self.cancel)
                r = self.release
                if r and not verify(r.version, r.size, r.sha256, r.signature, r.notes):
                    raise feed.UpdateError("integrity")
            elif self.phase == "download":
                self.identity = feed.download(self.release, self.path, self.cancel, self.report)
            else:
                r = self.release
                prepare_install(self.path, r.sha256, r.version, r.signature, r.notes)
            self.error = None
        except feed.UpdateError as error:
            self.error = error.code
        except (OSError, ValueError, RuntimeError, LookupError, TypeError, ArithmeticError) as exc:
            logging.getLogger(__name__).warning("Update %s failed (%s)", self.phase, type(exc).__name__)


class UpdateController(QObject):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.job = self.dialog = self.release = None
        self.cancelled_check = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.startup = QTimer(self)
        self.startup.setSingleShot(True)
        self.startup.timeout.connect(lambda: self.check(auto=True))

    def schedule(self):
        if install_root() and self.owner.prefs.auto_updates:
            self.startup.start(1800)

    def _open(self):
        if not self.dialog:
            self.dialog = UpdateDialog(self.owner, self)
            self.dialog.finished.connect(self._finished)
            self.dialog.open()
            self.dialog.dismiss.setFocus()

    def _finished(self, _result):
        self.dialog.deleteLater()
        self.dialog = None
        self.release = None

    def check(self, *_args, auto=False):
        self.startup.stop()
        if auto:
            if not self.owner.prefs.auto_updates or self.dialog or self.job:
                return
        else:
            self._open()
            if self.job:
                return
            self.dialog.checking()
        if self.cancelled_check and self.cancelled_check.thread.is_alive():
            # A TLS read may still be unwinding. Don't stack requests when the
            # user reopens Settings several times before the socket returns.
            self.job = self.cancelled_check
            self.timer.start(60)
            return
        self.cancelled_check = None
        self._start(_Job("check"))

    def _start(self, job):
        self.job = job
        try:
            job.thread.start()
        except RuntimeError:
            self.poll()
            return
        self.timer.start(60)

    def can_install(self):
        if not install_root():
            self.dialog.hint.setText(self.owner.t("up_source"))
            return False
        if self.owner.pending or self.owner.core.dirty:
            self.dialog.hint.setText(self.owner.t("up_unsaved"))
            return False
        return True

    def start_download(self):
        if self.job or not self.release or not self.can_install():
            return
        try:
            path = Path(tempfile.mkdtemp(prefix=".sky-update-", dir=install_root())) / "update.exe"
        except OSError:
            self.dialog.show_result("write", None)
            return
        d = self.dialog
        d.install.hide()
        d.auto.setEnabled(False)
        d.dismiss.setText(self.owner.t("cancel"))
        d.status.setText(self.owner.t("up_download", v=self.release.version))
        d.progress.setRange(0, self.release.size)
        d.progress.setValue(0)
        d.progress.show()
        d.place()
        self._start(_Job("download", self.release, path))

    def allow_close(self):
        if self.job and self.job.phase == "install":
            return False
        if self.job and self.job.phase == "download":
            self.job.cancel.set()
            self.dialog.status.setText(self.owner.t("up_stopping"))
            self.dialog.dismiss.setEnabled(False)
            return False
        if self.job:
            self.job.cancel.set()
            self.cancelled_check = self.job
            self.job = None
        self.startup.stop()
        self.timer.stop()
        return True

    def poll(self):
        job = self.job
        if not job:
            self.timer.stop()
            return
        if job.thread.is_alive():
            if job.phase == "download":
                self.dialog.progress.setValue(job.received)
            return
        if job is self.cancelled_check:
            self.cancelled_check = self.job = None
            self.check()
            return
        if job.phase == "check" and not self.dialog and job.release and not job.error:
            if (
                QApplication.activeModalWidget()
                or self.owner.isMinimized()
                or not self.owner.isVisible()
            ):
                self.timer.start(750)
                return
            self._open()
        self.timer.stop()
        self.job = None
        if job.phase == "check":
            if self.dialog:
                self.release = job.release if not job.error else None
                self.dialog.show_result(job.error, self.release)
            return
        if job.phase == "install" and not job.error:
            self.dialog.accept()
            self.owner.close()
            return
        if job.phase == "download" and not job.error and not job.cancel.is_set() and self.can_install():
            self.dialog.status.setText(self.owner.t("up_installing"))
            self.dialog.dismiss.setEnabled(False)
            self.dialog.progress.setValue(job.release.size)
            self._start(_Job("install", job.release, job.path, job.identity))
            return
        with suppress(OSError):
            if job.identity is not None and os.path.samestat(job.identity, job.path.lstat()):
                job.path.unlink()
        with suppress(OSError):
            job.path.parent.rmdir()
        if job.cancel.is_set() or job.error == "cancelled":
            self.dialog.reject()
        else:
            self.dialog.dismiss.setEnabled(True)
            self.dialog.show_result(job.error, job.release)
