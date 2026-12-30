"""Tools › Astrological Chart: the wheel, the positions and their Thoth cards."""
from __future__ import annotations

import html
import math
from zoneinfo import ZoneInfo, available_timezones

from PySide6.QtCore import QDateTime, QPointF, QRectF, QSettings, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDateTimeEdit, QDialog,
                               QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout,
                               QLabel, QPushButton, QTextBrowser, QVBoxLayout, QWidget)

from .calculator import local_zone_name
from .chart import FIRST_YEAR, HOUSE_SYSTEMS, LAST_YEAR, Chart, as_text, cast, degrees
from .thelemic import SIGN_NAMES, SIGNS, thelemic_date

GOLD, DIM, INK = "#d9b44a", "#4a4558", "#efeae0"
ELEMENT = ["#d9604a", "#7fa05a", "#d8c25a", "#5a8fc8"]      # Fire, Earth, Air, Water
ASPECT = {"conjunction": GOLD, "sextile": "#5a8fc8", "trine": "#5a8fc8",
          "square": "#d9604a", "opposition": "#d9604a"}
TEXT = "\ufe0e"     # plain-text glyphs, not emoji


def spread_out(lons: list[float], gap: float = 7) -> list[float]:
    """Move glyphs that would overlap apart, keeping their order around the wheel."""
    n = len(lons)
    if n < 2:
        return list(lons)
    order = sorted(range(n), key=lambda i: lons[i])
    # Start after the widest gap, so nothing has to be pushed across the start.
    widest = max(range(n), key=lambda k: (lons[order[k]] - lons[order[k - 1]]) % 360)
    order = order[widest:] + order[:widest]
    start = lons[order[0]]
    pos = [(lons[i] - start) % 360 for i in order]
    for _ in range(200):
        moved = False
        for k in range(1, n):
            short = gap - (pos[k] - pos[k - 1])
            if short > 1e-6:
                pos[k - 1] -= short / 2
                pos[k] += short / 2
                moved = True
        if not moved:
            break
    out = [0.0] * n
    for i, x in zip(order, pos):
        out[i] = (start + x) % 360
    return out


class Wheel(QWidget):
    def __init__(self):
        super().__init__()
        self.chart: Chart | None = None
        self.setMinimumSize(420, 420)

    def set_chart(self, chart: Chart | None):
        self.chart = chart
        self.update()

    def paintEvent(self, _):
        if not self.chart:
            return
        ch = self.chart
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        mid = QPointF(self.width() / 2, self.height() / 2)
        big = min(self.width(), self.height()) / 2 - 22
        # The Ascendant goes on the left; without a place, 0° Aries does.
        left = ch.houses and ch["Ascendant"].lon or 0.0

        def at(lon: float, r: float) -> QPointF:
            a = math.radians(180 + lon - left)
            return QPointF(mid.x() + r * big * math.cos(a), mid.y() - r * big * math.sin(a))

        def text(lon: float, r: float, s: str, size: float, colour: str):
            f = QFont(self.font())
            f.setPixelSize(max(8, int(big * size)))
            p.setFont(f)
            p.setPen(QColor(colour))
            c, h = at(lon, r), big * 0.14
            p.drawText(QRectF(c.x() - h, c.y() - h, 2 * h, 2 * h), Qt.AlignCenter, s)

        p.setPen(QPen(QColor(DIM), 1.5))
        for r in (1.0, 0.84, 0.50):
            p.drawEllipse(mid, r * big, r * big)
        for i in range(36):
            p.setPen(QPen(QColor(DIM), 1.5 if i % 3 == 0 else 0.7))
            p.drawLine(at(i * 10, 0.84), at(i * 10, 1.0 if i % 3 == 0 else 0.875))
        for i in range(12):
            text(i * 30 + 15, 0.93, SIGNS[i] + TEXT, 0.10, ELEMENT[i % 4])
        for i, cusp in enumerate(ch.houses):
            p.setPen(QPen(QColor(GOLD if i in (0, 3, 6, 9) and ch.system == "Placidus"
                                 else DIM), 1))
            p.drawLine(at(cusp, 0.50), at(cusp, 0.84))
            wide = (ch.houses[(i + 1) % 12] - cusp) % 360
            text(cusp + wide / 2, 0.545, str(i + 1), 0.045, "#8a8496")
        for a in ch.aspects:
            if a.name != "conjunction":
                p.setPen(QPen(QColor(ASPECT[a.name]), 1.6 if a.orb < 2 else 0.8))
                p.drawLine(at(ch[a.a].lon, 0.50), at(ch[a.b].lon, 0.50))
        for name in ("Ascendant", "Midheaven") if ch.houses else ():
            q = ch[name]
            p.setPen(QPen(QColor(GOLD), 2))
            p.drawLine(at(q.lon, 0.84), at(q.lon, 1.02))
            text(q.lon, 1.07, q.glyph, 0.05, GOLD)
        bodies = [q for q in ch.points if q.name not in ("Ascendant", "Midheaven")]
        for q, lon in zip(bodies, spread_out([b.lon for b in bodies])):
            p.setPen(QPen(QColor(GOLD), 1))
            p.drawLine(at(q.lon, 0.84), at(lon, 0.79))
            text(lon, 0.73, q.glyph + TEXT, 0.095, INK)
            text(lon, 0.63, degrees(q.lon).split("°")[0] + "°" + ("℞" if q.retrograde else ""),
                 0.045, "#b8b0c4")


def chart_html(ch: Chart) -> str:
    e = html.escape
    short, long = thelemic_date(ch.when)
    out = [f"<p style='font-size:14pt;color:{GOLD}'>{e(short)}</p>"
           f"<p style='color:#8a8496'>{e(long)}</p>"]
    if ch.note:
        out.append(f"<p style='color:#c98f4a'>{e(ch.note)}</p>")
    out.append("<table cellpadding='4' width='100%'><tr style='color:#8a8496'><td></td>"
               "<td>Position</td>" + ("<td>House</td>" if ch.houses else "") + "<td>Cards</td></tr>")
    for q in ch.points:
        cards = " · ".join(f"<a href='card:{c.id}' title='{e(why)}'>{e(c.name)}</a>"
                           for why, c in q.cards)
        out.append(f"<tr><td><b>{q.glyph}{TEXT if len(q.glyph) == 1 else ''}</b> {q.name}</td>"
                   f"<td>{degrees(q.lon)} {q.sign}{' ℞' if q.retrograde else ''}</td>"
                   + (f"<td>{q.house or ''}</td>" if ch.houses else "") + f"<td>{cards}</td></tr>")
    out.append("</table>")
    if ch.houses:
        out.append(f"<h3>{ch.system} houses</h3><p>" + " · ".join(
            f"{i + 1}: {degrees(c)} {SIGN_NAMES[int(c // 30)]}"
            for i, c in enumerate(ch.houses)) + "</p>")
    out.append("<h3>Aspects</h3><p>" + ("<br>".join(
        f"{a.a} <span style='color:{ASPECT[a.name]}'>{a.glyph} {a.name}</span> {a.b} "
        f"<span style='color:#8a8496'>orb {a.orb:.1f}°</span>" for a in ch.aspects)
        or "None within the usual orbs.") + "</p>")
    return "".join(out)


class ChartDialog(QDialog):
    card_chosen = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Astrological Chart")
        self.resize(1080, 720)
        self.settings = QSettings("tahuti", "tahuti")
        self.chart: Chart | None = None

        form = QFormLayout()
        self.when = QDateTimeEdit(QDateTime.currentDateTime())
        self.when.setCalendarPopup(True)
        self.when.setDisplayFormat("d MMMM yyyy  HH:mm")
        self.when.setDateTimeRange(
            QDateTime.fromString(f"{FIRST_YEAR}-01-02T00:00", "yyyy-MM-ddTHH:mm"),
            QDateTime.fromString(f"{LAST_YEAR}-12-30T23:59", "yyyy-MM-ddTHH:mm"))
        form.addRow("Date and time", self.when)
        self.zone = QComboBox()
        self.zone.setEditable(True)
        self.zone.addItems(sorted(available_timezones()))
        self.zone.setCurrentText(local_zone_name())
        form.addRow("Time zone", self.zone)
        self.placed = QCheckBox("Use a place, for the Ascendant and houses")
        self.placed.setChecked(self.settings.value("chart/placed", False, bool))
        form.addRow("", self.placed)
        self.lat, self.east = QDoubleSpinBox(), QDoubleSpinBox()
        for box, limit, key, tip in ((self.lat, 89.9, "lat", "South is negative"),
                                     (self.east, 180, "east", "West is negative")):
            box.setDecimals(4)
            box.setRange(-limit, limit)
            box.setSuffix("°")
            box.setToolTip(tip)
            box.setValue(self.settings.value(f"chart/{key}", 0.0, float))
        form.addRow("Latitude (south −)", self.lat)
        form.addRow("Longitude (west −)", self.east)
        self.system = QComboBox()
        self.system.addItems(HOUSE_SYSTEMS)
        self.system.setCurrentText(str(self.settings.value("chart/system", HOUSE_SYSTEMS[0])))
        form.addRow("Houses", self.system)

        self.wheel = Wheel()
        self.out = QTextBrowser()
        self.out.setOpenLinks(False)
        self.out.anchorClicked.connect(self._link)
        left = QVBoxLayout()
        left.addLayout(form)
        left.addWidget(self.wheel, 1)
        row = QHBoxLayout()
        row.addLayout(left, 1)
        row.addWidget(self.out, 1)
        lay = QVBoxLayout(self)
        lay.addLayout(row, 1)
        self.hint = QLabel("Click a card's name to open it in the Cards tab.")
        lay.addWidget(self.hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        now, copy = QPushButton("Now"), QPushButton("Copy as Text")
        buttons.addButton(now, QDialogButtonBox.ActionRole)
        buttons.addButton(copy, QDialogButtonBox.ActionRole)
        buttons.rejected.connect(self.reject)
        now.clicked.connect(self._now)
        copy.clicked.connect(self._copy)
        lay.addWidget(buttons)

        self.when.dateTimeChanged.connect(self._calc)
        self.zone.currentTextChanged.connect(self._calc)
        self.placed.toggled.connect(self._calc)
        self.lat.valueChanged.connect(self._calc)
        self.east.valueChanged.connect(self._calc)
        self.system.currentTextChanged.connect(self._calc)
        self._calc()

    def _link(self, url: QUrl):
        kind, _, card = url.toString().partition(":")
        if kind == "card":
            self.card_chosen.emit(card)

    def _now(self):
        self.zone.setCurrentText(local_zone_name())
        self.when.setDateTime(QDateTime.currentDateTime())

    def _copy(self):
        if self.chart:
            QApplication.clipboard().setText(as_text(self.chart))

    def _calc(self, *_):
        on = self.placed.isChecked()
        for w in (self.lat, self.east, self.system):
            w.setEnabled(on)
        try:
            zone = ZoneInfo(self.zone.currentText())
        except Exception:
            self.chart = None
            self.wheel.set_chart(None)
            self.out.setHtml("<p style='color:#c0504d'>Pick a time zone from the list.</p>")
            return
        naive = self.when.dateTime().toPython().replace(tzinfo=None, second=0, microsecond=0)
        place = (self.lat.value(), self.east.value()) if on else (None, None)
        self.chart = cast(naive.replace(tzinfo=zone), *place, self.system.currentText())
        self.wheel.set_chart(self.chart)
        self.out.setHtml(chart_html(self.chart))

    def done(self, result: int):
        for key, value in (("placed", self.placed.isChecked()), ("lat", self.lat.value()),
                           ("east", self.east.value()), ("system", self.system.currentText())):
            self.settings.setValue(f"chart/{key}", value)
        super().done(result)
