"""Painted Sky panels, artwork and icons around native Qt controls."""

from __future__ import annotations

from functools import lru_cache
from typing import ClassVar

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from . import GAMES
from .banner import render_banner
from .catalog import ASSETS
from .steam_art import load_artwork

GOLD = "#ffcf70"
WHITE = "#daebff"
BLUE = "#8cd7ff"
GREEN = "#9edf72"
CENTER = Qt.AlignmentFlag.AlignCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
EXPAND = QSizePolicy.Policy.Expanding
IGNORE = QSizePolicy.Policy.Ignored
FIXED = QSizePolicy.Policy.Fixed

# Thin strokes remain legible on dark glass at 100–200% scaling.
PATHS = {
    "open": "M2 19V5Q2 3 4 3H9L12 6H19Q21 6 21 8V10M2 19L5 10H23L20 20H3Z",
    "find": "M17 10a7.5 7.5 0 1 1-15 0a7.5 7.5 0 1 1 15 0M15 16L22 23",
    "about": "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0M12 11V17M12 7V7.5",
    "settings": "M10 2H14L15 5L17 6L20 5L22 9L19.5 11V13L22 15L20 19L17 18L15 19L14 22H10L9 19L7 18L4 19L2 15L4.5 13V11L2 9L4 5L7 6L9 5ZM16 12a4 4 0 1 0-8 0a4 4 0 1 0 8 0",
    "inventory": "M7 8Q3 13 3 18Q3 22 7 22H17Q21 22 21 18Q21 13 17 8M7 5L6 3Q12 1 18 3L17 5M7 7H17M10 8L9 12M14 8L15 12",
    "catalog": "M2 7L12 2L22 7L12 12ZM2 12L12 17L22 12M2 17L12 22L22 17",
    "add": "M3 12H21M12 3V21",
    "remove": "M3 12H21",
    "edit": "M3 16L17 2L22 7L8 21L2 22ZM14 5L19 10M3 16L8 21",
    "all": "M3 3H10V10H3ZM14 3H21V10H14ZM3 14H10V21H3ZM14 14H21V21H14Z",
    "consumable": "M8 2H16V5H8ZM9 6V10Q1 14 6 21Q12 23 18 21Q23 14 15 10V6M6 14H18",
    "weapon": "M4 20L19 5M8 13L16 3L22 2L21 8L11 16M5 11L13 19M2 19L5 22",
    "armor": "M3 5L9 2Q12 7 15 2L21 5L22 11L18 12L19 20L12 22L5 20L6 12L2 11ZM5 9L12 13L19 9M12 13V21",
    "accessory": "M19.5 14a7.5 7.5 0 1 1-15 0a7.5 7.5 0 1 1 15 0M8 4L10 2H14L16 4L12 9ZM2 9L5 5M22 9L19 5",
    "quartz": "M2 12L11 2L17 4L22 12L13 22L6 19ZM2 12L11 15L17 4M11 15L13 22M6 19L11 15",
    "book": "M2 4Q8 2 12 5Q16 2 22 4V19Q16 17 12 21Q8 17 2 19ZM12 5V21",
    "food": "M3 13Q3 21 12 21Q21 21 21 13ZM2 13H22M7 10Q5 8 7 6M12 9Q10 6 13 3M17 10Q15 8 17 6",
    "key": "M13 11A6 6 0 1 1 16 14L9 21H4V17H7V14H10ZM18 7A1.5 1.5 0 1 1 15 7A1.5 1.5 0 1 1 18 7Z",
    "material": "M4 20L17 7M7 17Q2 7 21 3Q20 21 7 17ZM11 13V9M13 11H17",
    "other": "M3 12a1 1 0 1 1 2 0a1 1 0 1 1-2 0M11 12a1 1 0 1 1 2 0a1 1 0 1 1-2 0M19 12a1 1 0 1 1 2 0a1 1 0 1 1-2 0",
    "star": "M12 2L15.2 8.4L22.4 9.5L17.2 14.5L18.4 21.6L12 18.3L5.6 21.6L6.8 14.5L1.6 9.5L8.8 8.4Z",
    "undo": "M9 5L3 11L9 17M3 11H15Q21 11 21 19",
    "redo": "M15 5L21 11L15 17M21 11H9Q3 11 3 19",
    "reset": "M2 5V11H8M3 10A9 9 0 1 1 4 17",
    "backup": "M6 2H16L21 7V19H6ZM9 2V8H16V2M9 18V12H18V18M3 7V22H16",
    "save": "M3 2H17L22 7V22H3ZM7 2V9H16V2M7 22V14H18V22M13 4V7",
    "check": "M3 12L9 18L21 5",
    "ok": "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0M6 12L10 16L18 8",
    "close": "M5 5L19 19M5 19L19 5",
    "clock": "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0M12 6V12L17 15",
}


@lru_cache(maxsize=160)
def icon(kind: str, color: str = WHITE, filled: bool = False) -> QIcon:
    fill = color if filled else "none"
    body = f'<path d="{PATHS[kind]}" stroke="{color}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" fill="{fill}" fill-rule="evenodd"/>'
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{body}</svg>'
    pix = QPixmap(72, 72)
    pix.fill(Qt.GlobalColor.transparent)
    with QPainter(pix) as p:
        QSvgRenderer(svg.encode()).render(p)
    result = QIcon(pix)
    result.addPixmap(pix, QIcon.Mode.Active)
    result.addPixmap(pix, QIcon.Mode.Selected)
    return result


@lru_cache(maxsize=1)
def concept() -> QPixmap:
    pix = QPixmap(str(ASSETS / "concept.png"))
    if pix.size() != QSize(1672, 941):
        raise ValueError("Invalid Sky artwork")
    return pix


def box(widget=None, *, vertical=False, margins=0, spacing=0):
    layout = QVBoxLayout(widget) if vertical else QHBoxLayout(widget)
    if type(margins) is int:
        margins = (margins,) * 4
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return layout


def label(text="", name="", align=LEFT, shrink=False):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setAlignment(align)
    if name:
        w.setObjectName(name)
    if shrink:
        w.setSizePolicy(IGNORE, QSizePolicy.Policy.Preferred)
    return w


class PathLabel(QLabel):
    """Keep the original slot or status text available even in a narrow panel."""

    def __init__(self, align=LEFT, *, filename=False):
        super().__init__()
        self.filename = filename
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(IGNORE, QSizePolicy.Policy.Preferred)
        self.setAlignment(align)

    def display_text(self):
        text = self.text()
        metrics = self.fontMetrics()
        width = self.contentsRect().width()
        if self.filename and text.lower().endswith(".bak"):
            # Automatic backups start with the source slot, followed by the
            # timestamp. Eliding in the middle can hide its last digit.
            stem, suffix = text[:-4], text[-4:]
            available = width - metrics.horizontalAdvance(suffix)
            return metrics.elidedText(stem, Qt.TextElideMode.ElideRight, max(0, available)) + suffix
        return metrics.elidedText(text, Qt.TextElideMode.ElideMiddle, width)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setPen(self.palette().windowText().color())
            painter.drawText(self.contentsRect(), self.alignment(), self.display_text())


class CardLabel(QLabel):
    """Keep the original text for tooltips and accessibility at every window size."""

    def __init__(self, style, *, wrap=False):
        super().__init__()
        self.setObjectName(style)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(IGNORE, IGNORE if wrap else QSizePolicy.Policy.Preferred)
        self.flags = int(LEFT) | int(Qt.TextFlag.TextWordWrap if wrap else Qt.TextFlag.TextSingleLine)

    def fitted(self) -> tuple[QFont, str]:
        font = self.font()
        text = self.text()
        rect = self.contentsRect()
        for pixels in range(max(font.pixelSize(), 11), 10, -1):
            font.setPixelSize(pixels)
            metrics = QFontMetrics(font)
            bounds = metrics.boundingRect(rect, self.flags, text)
            if bounds.width() <= rect.width() and bounds.height() <= rect.height():
                return font, text
        return font, metrics.elidedText(text, Qt.TextElideMode.ElideRight, rect.width())

    def paintEvent(self, event):
        font, text = self.fitted()
        with QPainter(self) as painter:
            painter.setFont(font)
            painter.setPen(self.palette().windowText().color())
            painter.drawText(self.contentsRect(), self.flags, text)


def button(name, action=None, kind=None, color=WHITE, role="normal", text=""):
    w = QPushButton(text)
    w.setObjectName(name)
    w.setProperty("role", role)
    w.setCursor(Qt.CursorShape.PointingHandCursor)
    w.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    if kind:
        w.setIcon(icon(kind, color, kind in ("catalog", "inventory")))
        w.setIconSize(QSize(20, 20))
    if action:
        w.clicked.connect(action)
    return w


def rounded(p, rect, radius, brush, border, width=1.0):
    p.setBrush(brush)
    p.setPen(QPen(QColor(border), width))
    p.drawRoundedRect(rect, radius, radius)


class Panel(QFrame):
    def __init__(self, mode="main"):
        super().__init__()
        self.mode = mode
        self.setObjectName("panel")

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
            grad = QLinearGradient(0, 0, self.width(), self.height() * 0.6)
            grad.setColorAt(0, QColor("#172840"))
            grad.setColorAt(0.52, QColor("#0b1b31"))
            grad.setColorAt(1, QColor("#101f32"))
            side = self.mode == "nav"
            detail = self.mode == "detail"
            border = "#b7996b" if side or detail else "#6c8099"
            rounded(p, r, 13, grad, border, 1.5)
            path = QPainterPath()
            path.addRoundedRect(r.adjusted(1, 1, -1, -1), 12, 12)
            p.setClipPath(path)
            if side:
                h = min(self.height() * 0.68, self.width() * 1.79)
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                p.fillRect(r, QColor("#101d30"))
                p.drawPixmap(
                    QRectF(0, self.height() - h, self.width(), h), concept(), QRectF(3, 464, 240, 430)
                )
                fade = QLinearGradient(0, self.height() - h, 0, self.height() - h * 0.76)
                fade.setColorAt(0, QColor("#101d30"))
                fade.setColorAt(1, QColor(16, 29, 48, 0))
                p.fillRect(r, fade)
            else:
                glow = QRadialGradient(self.width() / 2, -20, max(220, self.width() * 0.72))
                glow.setColorAt(0, QColor(46, 101, 173, 46))
                glow.setColorAt(1, QColor(17, 47, 94, 0))
                p.fillRect(r, glow)
                p.setPen(QPen(QColor(192, 220, 247, 49), 1.2))
                p.drawLine(13, 2, self.width() - 13, 2)
                if detail:
                    rounded(p, r.adjusted(4, 4, -4, -4), 9, Qt.BrushStyle.NoBrush, "#85785f")


class Banner(QWidget):
    """Keep the chapter art independent of the interactive controls."""

    def __init__(self):
        super().__init__()
        self.setObjectName("banner")
        self.game = None
        self.caption = ""
        self.background = QPixmap()
        self.languages = QFrame(self)
        self.languages.setObjectName("languageBox")
        lang = box(self.languages, margins=4)
        self.buttons = {}
        for code in ("ru", "en"):
            btn = button(code, role="language", text=code.upper())
            btn.setCheckable(True)
            btn.setSizePolicy(IGNORE, IGNORE)
            btn.setAccessibleName("Русский" if code == "ru" else "English")
            lang.addWidget(btn, 1)
            self.buttons[code] = btn
        self.settings = button("settings", kind="settings", role="glass")
        self.about = button("info", kind="about", role="glass")
        for w in (self.settings, self.about):
            w.setParent(self)

    def set_title(self, game, caption):
        if (game, caption) == (self.game, self.caption):
            return
        if game != self.game:
            self.hero, self.logo = load_artwork(game)
        self.game, self.caption = game, caption
        self.background = QPixmap()
        self.setAccessibleName(f"Trails in the Sky {GAMES[game]} · {caption}")
        self.update()

    def resizeEvent(self, event):
        width, height = self.width(), self.height()
        size = max(34, min(48, round(height * 0.28)))
        y = (height - size) // 2
        margin = max(16, min(80, round(width * 0.036)))
        self.about.setGeometry(width - margin - size, y, size, size)
        self.settings.setGeometry(width - margin - size * 2 - 9, y, size, size)
        language_width = round(size * 3.1)
        self.languages.setGeometry(self.settings.x() - language_width - 14, y, language_width, size)
        for w in (self.settings, self.about):
            w.setIconSize(QSize(int(size * 0.58), int(size * 0.58)))

    def paintEvent(self, event):
        if self.game is None:
            return
        dpr = self.devicePixelRatioF()
        if self.background.size() != self.size() * dpr or self.background.devicePixelRatio() != dpr:
            self.background = render_banner(
                self.size(), dpr, self.game, self.hero, self.logo, self.caption
            )
        with QPainter(self) as p:
            p.drawPixmap(0, 0, self.background)


class GameButton(QPushButton):
    CROPS: ClassVar = {"fc": (278, 242, 211, 47), "sc": (514, 242, 195, 47), "3rd": (734, 242, 195, 47)}

    def __init__(self, game):
        super().__init__()
        self.game = game
        self.setObjectName("game_" + game)
        self.setAccessibleName("Trails in the Sky " + GAMES[game])
        self.setToolTip(self.accessibleName())
        self.setCheckable(True)
        self.setSizePolicy(IGNORE, EXPAND)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
            path = QPainterPath()
            path.addRoundedRect(r, 8, 8)
            p.save()
            p.setClipPath(path)
            p.drawPixmap(r, concept(), QRectF(*self.CROPS[self.game]))
            if not self.isChecked():
                p.fillRect(r, QColor(0, 13, 45, 28 if self.underMouse() else 70))
            elif self.underMouse():
                p.fillRect(r, QColor(255, 227, 155, 28))
            p.restore()
            if self.isChecked():
                rounded(p, r, 8, Qt.BrushStyle.NoBrush, "#9d6627", 4)
                rounded(p, r, 8, Qt.BrushStyle.NoBrush, "#ffda77", 2.6)
            else:
                rounded(
                    p,
                    r,
                    8,
                    Qt.BrushStyle.NoBrush,
                    BLUE if self.underMouse() or self.hasFocus() else "#526e8d",
                    2,
                )
            if self.hasFocus():
                rounded(p, r.adjusted(3, 3, -3, -3), 5, Qt.BrushStyle.NoBrush, "white")


class CategoryButton(QPushButton):
    def __init__(self, key):
        super().__init__()
        self.key = key
        self.setObjectName("category_" + key)
        self.setCheckable(True)
        self.setSizePolicy(IGNORE, IGNORE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
            if self.isChecked() or self.underMouse() or self.hasFocus():
                grad = QLinearGradient(0, 0, 0, self.height())
                grad.setColorAt(0, QColor("#317dba" if self.isChecked() else "#294772"))
                grad.setColorAt(1, QColor("#124175" if self.isChecked() else "#112544"))
                rounded(p, r, 6, grad, BLUE if self.isChecked() or self.hasFocus() else "#7088a9", 1.3)
            f = QFont(self.font())
            size = max(10, min(12, self.height() // 4))
            f.setPixelSize(size)
            p.setFont(f)
            while p.fontMetrics().horizontalAdvance(self.text()) > self.width() - 2 and size > 9:
                size -= 1
                f.setPixelSize(size)
                p.setFont(f)
            show_text = self.parentWidget().width() >= 383 and self.height() >= 37
            h = self.height() - (size + 4 if show_text else 0)
            d = min(23, h - 4)
            icon(self.key, GOLD if self.isChecked() else WHITE).paint(
                p, (self.width() - d) // 2, (h - d) // 2 + 1, d, d
            )
            if show_text:
                p.setPen(QColor("#ffffff"))
                p.drawText(0, h - 2, self.width(), size + 5, CENTER, self.text())
            if self.hasFocus():
                rounded(p, r.adjusted(1, 1, -1, -1), 5, Qt.BrushStyle.NoBrush, "white")
