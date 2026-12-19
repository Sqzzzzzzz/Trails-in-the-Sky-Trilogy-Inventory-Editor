"""Offline manuals and licenses for both the source tree and the single-file build."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from PySide6.QtCore import QByteArray, QUrl
from PySide6.QtGui import QColor, QPalette, QTextCursor, QTextDocument
from PySide6.QtWidgets import QComboBox, QLineEdit, QMenu, QTextBrowser

from .dialogs import Dialog
from .storage import read_limited

ROOT = Path(__file__).resolve().parents[1]
_MANIFEST = "licenses/sources.json"
_DOCUMENTS = {
    "README_RU.md": ("Руководство на русском", "Руководство на русском"),
    "README_EN.md": ("English manual", "English manual"),
    "docs/OVERVIEW.md": ("Обзор", "Overview"),
    "CHANGELOG.md": ("История версий", "Changelog"),
    "NOTICES.md": ("Компоненты и источники", "Components and sources"),
    "LICENSE": ("Лицензия редактора · MIT", "Editor license · MIT"),
    _MANIFEST: ("Источники и суммы SHA-256", "Sources and SHA-256 checksums"),
}
_REQUIRED = {
    "Python/LICENSE.txt",
    "PyInstaller/COPYING.txt",
    "Qt/LGPL-3.0-only.txt",
    "Qt/GPL-3.0-only.txt",
}
_ERRORS = (OSError, ValueError, RuntimeError)


def _read(name: str, expected: str | None = None) -> str:
    # File names come exclusively from the built-in index, never a clicked URL.
    path = ROOT / name
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(name)
    data = read_limited(path, 1_048_576)
    if len(data) > 1_048_576 or not data.strip():
        raise ValueError(name)
    if expected is not None and hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(name)
    return data.decode("utf-8-sig")


def _licenses() -> dict[str, str]:
    records = json.loads(_read(_MANIFEST))
    if not isinstance(records, dict) or not _REQUIRED.issubset(records):
        raise ValueError(_MANIFEST)
    hashes = {}
    for name, metadata in records.items():
        digest = metadata.get("sha256") if isinstance(metadata, dict) else None
        if not (
            re.fullmatch(r"(?:Qt|Python|PyInstaller)/[\w.-]+\.txt", name)
            and isinstance(digest, str)
            and re.fullmatch(r"[a-f0-9]{64}", digest)
        ):
            raise ValueError(_MANIFEST)
        hashes["licenses/" + name] = digest
    return hashes


def validate_documents() -> bool:
    """Full integrity check for --self-test. Interactive viewing is lazy."""
    try:
        for name in _DOCUMENTS:
            if name != _MANIFEST:
                _read(name)
        for name, digest in _licenses().items():
            _read(name, digest)
    except _ERRORS:
        return False
    return True


class _Reader(QTextBrowser):
    def loadResource(self, kind, url):
        # Disallow even incidental lookups, e.g. images in Markdown.
        return QByteArray()

    def contextMenuEvent(self, event):
        # The default browser menu can offer to launch a link externally.
        menu = QMenu(self)
        copy, select = self.actions_text
        menu.addAction(copy, self.copy).setEnabled(self.textCursor().hasSelection())
        menu.addAction(select, self.selectAll)
        menu.exec(event.globalPos())
        menu.deleteLater()


class _Documents(Dialog):
    def __init__(self, owner):
        self.en = owner.t.language == "en"
        title = "Help and licenses" if self.en else "Помощь и лицензии"
        super().__init__(owner, title, width=660)
        self.setObjectName("documents")
        self.resize(min(910, owner.width() - 48), min(710, owner.height() - 50))
        self.selector = self.append(QComboBox())
        self.selector.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.selector.setAccessibleName("Document" if self.en else "Документ")
        self.selector.setMinimumHeight(36)
        self.selector.setStyleSheet(
            "QComboBox, QComboBox QAbstractItemView {background:#162b46; border:1px solid #6084aa;"
            "border-radius:5px; padding:4px 10px; selection-background-color:#285c99;}"
            "QComboBox:focus {border-color:#a2dcff;}"
        )
        for name, titles in _DOCUMENTS.items():
            self.selector.addItem(titles[self.en], name)
        try:
            self.hashes = _licenses()
        except _ERRORS:
            self.hashes = {}
            self.message(
                "The license index is unavailable." if self.en else "Указатель лицензий недоступен.",
                "warning",
            )
        for name in self.hashes:
            title = name.removeprefix("licenses/").removesuffix(".txt").replace("/", "  ·  ")
            self.selector.addItem(title, name)
        self.reader = self.append(_Reader(), 1)
        self.reader.actions_text = ("Copy", "Select all") if self.en else ("Копировать", "Выбрать всё")
        self.reader.setOpenExternalLinks(False)
        self.reader.setOpenLinks(False)
        self.reader.setAcceptDrops(False)
        self.reader.setStyleSheet(
            "QTextBrowser {background:#101f33;border:1px solid #526f8d;"
            "border-radius:6px; padding:10px;selection-background-color:#2d68a9;}"
            "QTextBrowser:focus {border-color:#a2dcff;}"
        )
        palette = self.reader.palette()
        palette.setColor(QPalette.ColorRole.Link, QColor("#91d6ff"))
        self.reader.setPalette(palette)
        self.address = self.append(QLineEdit())
        self.address.setReadOnly(True)
        self.address.setAccessibleName("Link to copy" if self.en else "Адрес для копирования")
        self.address.hide()
        self.reader.anchorClicked.connect(self._follow)
        self.action("close")
        self.selector.setCurrentIndex(
            self.selector.findData("README_EN.md" if self.en else "README_RU.md")
        )
        self.selector.currentIndexChanged.connect(self._display)
        self._display()

    def _display(self):
        self.address.hide()
        name = self.selector.currentData()
        self.reader.setAccessibleName(self.selector.currentText())
        try:
            if name not in _DOCUMENTS and name not in self.hashes:
                raise ValueError(name)
            text = _read(name, self.hashes.get(name))
        except _ERRORS:
            self.reader.setPlainText(
                "Document missing or damaged." if self.en else "Документ отсутствует или повреждён."
            )
            return
        if name.endswith(".md"):
            flags = QTextDocument.MarkdownFeature
            self.reader.document().setMarkdown(text, flags.MarkdownDialectGitHub | flags.MarkdownNoHTML)
        else:
            self.reader.setPlainText(text)
        # Markdown import leaves the cursor at the end. On first show Qt
        # would scroll to it even after both scroll bars had been reset.
        self.reader.moveCursor(QTextCursor.MoveOperation.Start)
        self.reader.verticalScrollBar().setValue(0)
        self.reader.horizontalScrollBar().setValue(0)

    def _follow(self, url: QUrl):
        index = self.selector.findData(url.toString())
        if index >= 0:
            self.selector.setCurrentIndex(index)
        elif url.scheme() in ("https", "http"):
            self.address.setText(url.toString())
            self.address.show()
            self.address.setFocus()
            self.address.selectAll()


def show_documents(owner) -> None:
    _Documents(owner).exec()
