"""Scalable title strip. Keep the Steam illustration and wordmark in their own proportions."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtSvg import QSvgRenderer

from .catalog import ASSETS
from .storage import read_limited

# Visible scanlines in the 1920 x 620 library illustrations. The faces are at
# different heights, particularly in the 3rd. Keep these bands on short windows.
_BANDS = {"fc": (0, 340), "sc": (49, 488), "3rd": (0, 519)}
_CENTER = Qt.AlignmentFlag.AlignCenter


@lru_cache(maxsize=1)
def _renderer(data: bytes) -> QSvgRenderer:
    return QSvgRenderer(QByteArray(data)) if data else QSvgRenderer()


def skyline() -> QSvgRenderer:
    # Key the renderer by the actual SVG, including replacements of the same size.
    try:
        data = read_limited(ASSETS / "skyline.svg", 65536)
    except OSError:
        data = b""
    return _renderer(data if len(data) <= 65536 else b"")


def _landscape(p: QPainter, w: int, h: int, svg: QSvgRenderer):
    # Keep the central landscape in proportion even on very wide, shallow windows.
    span = h * 10
    left = (w - span) / 2
    if left < 1:
        svg.render(p, QRectF(0, 0, w, h))
        return
    # Scale the outer scenery separately, leaving the central third intact.
    middle = span / 3
    wing = (w - middle) / 2
    for pos, width, origin in (
        (0, wing, 0),
        (wing, middle, left),
        (w - wing, wing, w - 3 * wing),
    ):
        p.save()
        p.setClipRect(QRectF(pos, 0, width, h))
        svg.render(p, QRectF(origin, 0, width * 3, h))
        p.restore()


def _panorama(p: QPainter, w: int, h: int, game: str, image: QImage):
    top, bottom = _BANDS[game]
    dpr = p.device().devicePixelRatioF()
    band = image.copy(0, top, image.width(), bottom - top)
    strip = band.scaledToHeight(round(h * dpr), Qt.TransformationMode.SmoothTransformation)
    strip = strip.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    # Dissolve both edges into the skyline without distorting the cast.
    edges = QLinearGradient(0, 0, strip.width(), 0)
    for stop, alpha in ((0, 0), (0.025, 20), (0.105, 174), (0.19, 255)):
        for at in (stop, 1 - stop):
            edges.setColorAt(at, QColor(0, 0, 0, alpha))
    with QPainter(strip) as mask:
        mask.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        mask.fillRect(strip.rect(), edges)
    strip.setDevicePixelRatio(dpr)
    p.drawImage(QPointF((w - strip.width() / dpr) / 2, 0), strip)


def _dial(p: QPainter, x: float, y: float, radius: float):
    """Fine brass dial behind the logo and controls."""
    p.save()
    p.translate(x, y)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for factor, alpha in ((0.80, 46), (0.82, 29), (0.95, 55), (1.0, 40), (1.13, 27)):
        p.setPen(QPen(QColor(241, 202, 137, alpha), 1))
        p.drawEllipse(QPointF(), radius * factor, radius * factor)
    p.setPen(QPen(QColor(241, 206, 145, 75), 1))
    for i in range(120):
        p.drawLine(QPointF(0, radius * (0.83 if i % 5 == 0 else 0.90)), QPointF(0, radius * 0.94))
        p.rotate(3)
    p.restore()


def _title(p: QPainter, x: float, h: int, game: str, logo: QImage, caption: str):
    title_height = h * 0.70
    scale = min(title_height / logo.height(), 2.0 * h / logo.width())
    height = logo.height() * scale
    # Smooth downsampling also keeps the small type sharp on high-DPI screens.
    dpr = p.device().devicePixelRatioF()
    reduced = logo.scaledToHeight(round(height * dpr), Qt.TransformationMode.SmoothTransformation)
    reduced.setDevicePixelRatio(dpr)
    if game == "fc":
        # The FC wordmark has dark blue lettering at the very top.
        p.save()
        p.translate(x - h * 0.21, h * 0.105)
        p.scale(1, 0.38)
        halo = QRadialGradient(0, 0, h * 0.72)
        halo.setColorAt(0, QColor(211, 240, 255, 198))
        halo.setColorAt(0.47, QColor(181, 222, 244, 134))
        halo.setColorAt(1, QColor(107, 182, 240, 0))
        p.fillRect(QRectF(-h, -h, 2 * h, 2 * h), halo)
        p.restore()
    p.drawImage(QPointF(x - reduced.width() / (2 * dpr), h * 0.405 - height / 2), reduced)

    text = caption.upper()
    font = QFont("Georgia")
    font.setPixelSize(max(10, round(h * 0.095)))
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, h * 0.015)
    p.setFont(font)
    if p.fontMetrics().horizontalAdvance(text) > 2 * x - 36:
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0)
        p.setFont(font)
    p.setPen(QColor("#ffe3a1"))
    y = h * 0.87
    p.drawText(QRectF(0, y - 16, x * 2, 32), _CENTER, text)
    pad = p.fontMetrics().horizontalAdvance(text) / 2 + 8
    length = min(h * 0.21, x - pad - 5)
    if length <= 2:
        return
    for sign in (-1, 1):
        start = x + sign * pad
        p.setPen(QPen(QColor("#c79a57"), 1))
        p.drawLine(QPointF(start, y), QPointF(start + sign * length, y))
        p.save()
        p.translate(start, y)
        p.rotate(45)
        p.fillRect(QRectF(-2, -2, 4, 4), QColor("#ffdd90"))
        p.restore()


@lru_cache(maxsize=1)
def _background(w: int, h: int, dpr: float, svg: QSvgRenderer) -> QImage:
    # Only the most recent window size is useful across game and language changes.
    canvas = QImage(QSize(w, h) * dpr, QImage.Format.Format_RGB32)
    canvas.setDevicePixelRatio(dpr)
    canvas.fill(QColor("#0f233c"))
    if svg.isValid():
        with QPainter(canvas) as p:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            _landscape(p, w, h, svg)
    return canvas


def render_banner(
    size: QSize, dpr: float, game: str, hero: QImage, logo: QImage, caption: str
) -> QPixmap:
    canvas = QPixmap.fromImage(_background(size.width(), size.height(), dpr, skyline()))
    with QPainter(canvas) as p:
        _paint(p, size, game, hero, logo, caption)
    return canvas


def _paint(p: QPainter, size: QSize, game: str, hero: QImage, logo: QImage, caption: str):
    w, h = size.width(), size.height()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(0, 0, w, h, QColor(5, 23, 52, 94))
    _panorama(p, w, h, game, hero)
    _dial(p, 0, h / 2, h * 0.62)
    _dial(p, w, h / 2, h * 0.62)
    _title(p, w * 0.135, h, game, logo, caption)
    line = QLinearGradient(0, 0, w, 0)
    for stop, color in (
        (0, "#957348"),
        (0.25, "#ffdc8a"),
        (0.5, "#a87a3d"),
        (0.75, "#ffdc8a"),
        (1, "#957348"),
    ):
        line.setColorAt(stop, QColor(color))
    p.fillRect(0, h - 2, w, 1, line)
    p.fillRect(0, h - 1, w, 1, QColor("#352716"))
