"""Original card faces drawn from each card's correspondences (no artwork
from the published deck is used). If you choose a folder of your own card
pictures, those are drawn instead (see deckimages.py)."""
from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QPolygonF)

from . import deckimages

from .cards import KING_COLOURS, Card

GOLD = QColor("#d9b44a")


def _lum(c: QColor) -> float:
    return 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()


def element_triangle(p: QPainter, centre: QPointF, size: float, element: str, colour: QColor):
    """Fire ▲, Water ▼, Air ▲ with a bar, Earth ▼ with a bar."""
    up = element in ("Fire", "Air")
    h = size * math.sqrt(3) / 2
    cx, cy = centre.x(), centre.y()
    if up:
        pts = [QPointF(cx, cy - h * 2 / 3), QPointF(cx - size / 2, cy + h / 3),
               QPointF(cx + size / 2, cy + h / 3)]
    else:
        pts = [QPointF(cx, cy + h * 2 / 3), QPointF(cx - size / 2, cy - h / 3),
               QPointF(cx + size / 2, cy - h / 3)]
    pen = QPen(colour, max(1.5, size / 12))
    pen.setJoinStyle(Qt.MiterJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPolygon(QPolygonF(pts))
    if element in ("Air", "Earth"):
        y = cy + (h / 12 if up else -h / 12)
        p.drawLine(QPointF(cx - size * 0.42, y), QPointF(cx + size * 0.42, y))


def paint_back(p: QPainter, r: QRectF):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(r, r.width() * 0.06, r.width() * 0.06)
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor("#1b1440"))
    g.setColorAt(1, QColor("#3a1030"))
    p.fillPath(path, g)
    p.setPen(QPen(GOLD, max(1, r.width() / 90)))
    p.drawPath(path)
    inner = r.adjusted(r.width() * 0.07, r.width() * 0.07, -r.width() * 0.07, -r.width() * 0.07)
    p.drawRoundedRect(inner, r.width() * 0.04, r.width() * 0.04)
    c = r.center()
    rad = r.width() * 0.3
    p.drawEllipse(c, rad, rad)
    for k in range(2):  # hexagram
        pts = [QPointF(c.x() + rad * math.sin(math.radians(a + 180 * k)),
                       c.y() - rad * math.cos(math.radians(a + 180 * k))) for a in (0, 120, 240)]
        p.drawPolygon(QPolygonF(pts))
    p.setBrush(GOLD)
    p.drawEllipse(c, rad * 0.12, rad * 0.12)
    p.restore()


def paint_card(p: QPainter, r: QRectF, card: Card, selected: bool = False):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    w = r.width()
    base = QColor(card.colour)
    path = QPainterPath()
    path.addRoundedRect(r, w * 0.06, w * 0.06)
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, base.lighter(115))
    g.setColorAt(0.55, base)
    g.setColorAt(1, base.darker(190))
    p.fillPath(path, g)
    ink = QColor("#15121c") if _lum(base) > 0.55 else QColor("#fbf6e9")
    soft = QColor(ink)
    soft.setAlphaF(0.75)

    # frame
    p.setPen(QPen(QColor("#e8c25a") if selected else QColor(0, 0, 0, 160),
                  max(1.5, w / 40) if selected else max(1, w / 110)))
    p.drawPath(path)
    inner = r.adjusted(w * 0.06, w * 0.06, -w * 0.06, -w * 0.06)
    p.setPen(QPen(soft, max(1, w / 160)))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(inner, w * 0.035, w * 0.035)

    def text(rect: QRectF, s: str, size: float, bold=False, flags=Qt.AlignCenter, colour=ink,
             family=None):
        f = QFont(family) if family else QFont(p.font())
        f.setPixelSize(max(6, int(size)))
        f.setBold(bold)
        p.setFont(f)
        p.setPen(colour)
        p.drawText(rect, flags | Qt.TextWordWrap, s)

    top = QRectF(inner.left(), inner.top() + w * 0.02, inner.width(), w * 0.16)
    band_h = w * 0.24
    bottom = QRectF(inner.left(), inner.bottom() - band_h, inner.width(), band_h)
    # bottom band
    band = QColor(0, 0, 0, 70) if ink.lightness() > 128 else QColor(255, 255, 255, 80)
    p.fillRect(bottom.adjusted(1, 0, -1, -1), band)
    mid = QRectF(inner.left(), top.bottom(), inner.width(), bottom.top() - top.bottom())

    if card.arcana == "major":
        text(top, card.number, w * 0.12, bold=True)
        text(QRectF(mid.left(), mid.top(), mid.width(), mid.height() * 0.68),
             card.hebrew, w * 0.42, family="Noto Sans Hebrew")
        low = QRectF(mid.left(), mid.top() + mid.height() * 0.66, mid.width(), mid.height() * 0.3)
        if card.attribution in ("Air", "Water", "Fire"):
            element_triangle(p, low.center(), w * 0.14, card.attribution, ink)
        else:
            text(low, card.glyph, w * 0.15)
        text(bottom, card.name.replace("The ", "").upper(), w * 0.095, bold=True)
    elif card.number in ("Knight", "Queen", "Prince", "Princess"):
        text(top, card.number.upper(), w * 0.085, bold=True)
        sub = card.title.split(" of ")[0]
        c = mid.center()
        element_triangle(p, QPointF(c.x(), c.y() - w * 0.12), w * 0.26, sub, ink)
        element_triangle(p, QPointF(c.x(), c.y() + w * 0.16), w * 0.26, card.element, soft)
        text(bottom, f"{card.number} of {card.suit}", w * 0.082, bold=True)
    else:
        num = "ACE" if card.number == "Ace" else card.number
        text(QRectF(inner.left() + w * 0.03, top.top(), w * 0.3, top.height()), num,
             w * 0.12, bold=True, flags=Qt.AlignLeft | Qt.AlignVCenter)
        element_triangle(p, QPointF(inner.right() - w * 0.11, top.center().y()), w * 0.1,
                         card.element, ink)
        if card.number == "Ace":
            element_triangle(p, mid.center(), w * 0.42, card.element, ink)
            text(bottom, f"Ace of {card.suit}", w * 0.085, bold=True)
        else:
            text(QRectF(mid.left(), mid.top(), mid.width(), mid.height() * 0.55),
                 card.glyph, w * 0.17)
            text(QRectF(mid.left(), mid.top() + mid.height() * 0.5, mid.width(),
                        mid.height() * 0.45), card.title.upper(), w * 0.1, bold=True)
            text(bottom, card.name, w * 0.08)
    p.restore()


def element_colour(element: str) -> QColor:
    return QColor(KING_COLOURS.get(element, "#888"))


# ------------------------------------------------------- your own pictures
class Deck:
    """Card pictures from a folder you chose; None means the symbolic faces."""

    def __init__(self):
        self.settings = deckimages.load()
        self._cache: dict[str, QPixmap | None] = {}

    @property
    def active(self) -> bool:
        return bool(self.settings.get("files"))

    @property
    def count(self) -> int:
        return len([k for k in self.settings.get("files", {}) if k != "back"])

    def use_folder(self, folder: str | None) -> int:
        self.settings = deckimages.save(folder)
        self._cache.clear()
        return self.count

    def pixmap(self, key: str) -> QPixmap | None:
        if key not in self._cache:
            name = self.settings.get("files", {}).get(key)
            pm = QPixmap(str(Path(self.settings["folder"]) / name)) if name else None
            self._cache[key] = pm if pm is not None and not pm.isNull() else None
        return self._cache[key]


DECK_IMAGES = Deck()


def _draw_picture(p: QPainter, r: QRectF, pm: QPixmap, selected: bool = False):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    path = QPainterPath()
    path.addRoundedRect(r, r.width() * 0.05, r.width() * 0.05)
    p.setClipPath(path)
    p.fillPath(path, QColor("#111"))
    # keep the picture's proportions; centre it in the card's rectangle
    s = min(r.width() / pm.width(), r.height() / pm.height())
    w, h = pm.width() * s, pm.height() * s
    p.drawPixmap(QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h), pm,
                 QRectF(pm.rect()))
    p.setClipping(False)
    p.setPen(QPen(QColor("#e8c25a") if selected else QColor(0, 0, 0, 160),
                  max(1.5, r.width() / 40) if selected else max(1, r.width() / 110)))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.restore()


def draw_card(p: QPainter, r: QRectF, card: Card, selected: bool = False):
    """Your picture of the card if you chose a deck folder, else the symbolic face."""
    pm = DECK_IMAGES.pixmap(card.id) if DECK_IMAGES.active else None
    if pm is not None:
        _draw_picture(p, r, pm, selected)
    else:
        paint_card(p, r, card, selected)


def draw_back(p: QPainter, r: QRectF):
    pm = DECK_IMAGES.pixmap("back") if DECK_IMAGES.active else None
    if pm is not None:
        _draw_picture(p, r, pm)
    else:
        paint_back(p, r)
