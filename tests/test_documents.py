"""Verify the bundled reference reader without launching an external viewer."""

import json
import shutil

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QTimer, QUrl
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from sky_editor import documents
from sky_editor.i18n import Text


@pytest.fixture(scope="module")
def app():
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("QT_QPA_PLATFORM", "offscreen")
        instance = QApplication.instance() or QApplication(["documents-test"])
        assert instance.platformName() == "offscreen"
        yield instance


@pytest.fixture
def parent(app):
    owner = QWidget()
    owner.resize(980, 570)
    owner.t = Text("ru")
    yield owner
    owner.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture
def resources(tmp_path, monkeypatch):
    source = documents.ROOT
    shutil.copytree(source / "licenses", tmp_path / "licenses")
    (tmp_path / "docs").mkdir()
    for file in (
        "README_RU.md",
        "README_EN.md",
        "docs/OVERVIEW.md",
        "CHANGELOG.md",
        "NOTICES.md",
        "LICENSE",
    ):
        shutil.copyfile(source / file, tmp_path / file)
    monkeypatch.setattr(documents, "ROOT", tmp_path)
    return tmp_path


def test_real_resources_and_license_digests_are_valid():
    assert documents.validate_documents()


@pytest.mark.parametrize("language", ["ru", "en"])
def test_manual_language_navigation_and_selection(parent, language, monkeypatch):
    parent.t.language = language
    read = documents._read
    requested = []

    def trace(name, expected=None):
        requested.append(name)
        return read(name, expected)

    monkeypatch.setattr(documents, "_read", trace)
    dlg = documents._Documents(parent)
    dlg.show()
    QApplication.processEvents()
    assert dlg.reader.verticalScrollBar().value() == 0
    assert dlg.reader.textCursor().position() == 0
    page = f"README_{language.upper()}.md"
    assert dlg.selector.currentData() == page
    assert requested == ["licenses/sources.json", page]
    assert "Trails in the Sky" in dlg.reader.toPlainText()
    assert dlg.reader.isReadOnly() and not dlg.reader.openLinks() and not dlg.reader.openExternalLinks()
    dlg.reader.anchorClicked.emit(QUrl("NOTICES.md"))
    assert dlg.reader.verticalScrollBar().value() == 0
    assert dlg.selector.currentData() == "NOTICES.md" and "MIT" in dlg.reader.toPlainText()
    dlg.reader.anchorClicked.emit(QUrl("licenses/Qt/LGPL-3.0-only.txt"))
    assert "GNU LESSER GENERAL PUBLIC LICENSE" in dlg.reader.toPlainText()
    dlg.reader.selectAll()
    assert dlg.reader.textCursor().hasSelection()
    for i in range(dlg.selector.count()):
        dlg.selector.setCurrentIndex(i)
        assert dlg.reader.toPlainText().strip()
    assert set(requested) == set(documents._DOCUMENTS) | set(documents._licenses())
    dlg.close()


def test_links_only_navigate_to_whitelisted_documents(parent, monkeypatch):
    dlg = documents._Documents(parent)
    dlg.show()
    requested = []
    monkeypatch.setattr(documents, "_read", lambda *args: requested.append(args) or "unexpected")
    initial = dlg.reader.toPlainText()
    for address in ("../LICENSE", "file:///C:/other.txt", "//example.invalid/index", "images/1.png"):
        dlg.reader.anchorClicked.emit(QUrl(address))
        assert dlg.address.isHidden()
    dlg.reader.anchorClicked.emit(QUrl("https://example.invalid/test"))
    assert dlg.address.isReadOnly() and dlg.address.selectedText() == "https://example.invalid/test"
    assert dlg.reader.toPlainText() == initial and not requested
    assert dlg.reader.loadResource(2, QUrl("file:///C:/other.png")).isEmpty()
    dlg.close()


def test_tampered_license_fails_validation_and_other_documents_survive(parent, resources):
    path = resources / "licenses/Python/LICENSE.txt"
    path.write_text("changed", encoding="utf-8")
    assert not documents.validate_documents()
    dlg = documents._Documents(parent)
    dlg.reader.anchorClicked.emit(QUrl("licenses/Python/LICENSE.txt"))
    assert "повреждён" in dlg.reader.toPlainText()
    dlg.reader.anchorClicked.emit(QUrl("LICENSE"))
    assert "MIT License" in dlg.reader.toPlainText()


def test_unsafe_manifest_is_rejected_without_breaking_the_manual(parent, resources):
    manifest = resources / "licenses/sources.json"
    entries = json.loads(manifest.read_bytes())
    entries["Qt/../../README.md"] = {"sha256": "0" * 64}
    manifest.write_text(json.dumps(entries), encoding="utf-8")
    assert not documents.validate_documents()
    dlg = documents._Documents(parent)
    assert dlg.selector.count() == len(documents._DOCUMENTS)
    assert "Trails in the Sky" in dlg.reader.toPlainText()


def test_show_documents_closes_and_disposes_the_dialog(parent):
    def dismiss():
        dlg = QApplication.activeModalWidget()
        if dlg:
            close = dlg.findChild(QPushButton, "close")
            close.click() if close else dlg.reject()

    QTimer.singleShot(0, dismiss)
    documents.show_documents(parent)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not parent.findChildren(documents._Documents)
