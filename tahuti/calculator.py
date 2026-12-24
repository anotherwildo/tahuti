"""Thelemic date calculator: the Thelemic date of any moment, in any time zone."""
from __future__ import annotations

import html
import os
from datetime import datetime
from zoneinfo import ZoneInfo, available_timezones

from PySide6.QtCore import QDateTime, Qt, QTimeZone
from PySide6.QtWidgets import (QApplication, QComboBox, QDateTimeEdit, QDialog,
                               QDialogButtonBox, QFormLayout, QLabel,
                               QPushButton, QVBoxLayout)

from .thelemic import thelemic_date

GOLD = "#d9b44a"


def local_zone_name() -> str:
    """This computer's IANA time zone name, e.g. "America/New_York"."""
    tz = os.environ.get("TZ", "").lstrip(":")
    if tz in available_timezones():
        return tz
    real = os.path.realpath("/etc/localtime")
    if "zoneinfo/" in real:
        name = real.split("zoneinfo/", 1)[1]
        if name in available_timezones():
            return name
    name = bytes(QTimeZone.systemTimeZoneId().data()).decode()      # Windows
    return name if name in available_timezones() else "UTC"


def date_in_zone(naive: datetime, zone: str) -> tuple[str, str]:
    """Thelemic date of a wall-clock time in the given zone."""
    return thelemic_date(naive.replace(tzinfo=ZoneInfo(zone)))


class CalculatorDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Thelemic Date Calculator")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        intro = QLabel("The Thelemic date of any moment: a birthday, an anniversary, "
                       "or the date of a ritual or a letter.")
        intro.setWordWrap(True)
        lay.addWidget(intro)

        form = QFormLayout()
        self.when = QDateTimeEdit(QDateTime.currentDateTime())
        self.when.setCalendarPopup(True)
        self.when.setDisplayFormat("d MMMM yyyy  HH:mm")
        self.when.setMinimumDateTime(QDateTime.fromString("1800-01-01T00:00", "yyyy-MM-ddTHH:mm"))
        form.addRow("Date and time", self.when)
        self.zone = QComboBox()
        self.zone.setEditable(True)  # type to jump to a zone
        zones = sorted(available_timezones())
        self.zone.addItems(zones)
        self.zone.setCurrentText(local_zone_name())
        form.addRow("Time zone", self.zone)
        lay.addLayout(form)

        self.out = QLabel()
        self.out.setWordWrap(True)
        self.out.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.out)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        now = QPushButton("Now")
        copy = QPushButton("Copy the Date")
        buttons.addButton(now, QDialogButtonBox.ActionRole)
        buttons.addButton(copy, QDialogButtonBox.ActionRole)
        buttons.rejected.connect(self.reject)
        now.clicked.connect(self._now)
        copy.clicked.connect(self._copy)
        lay.addWidget(buttons)

        self.when.dateTimeChanged.connect(self._calc)
        self.zone.currentTextChanged.connect(self._calc)
        self.short = ""
        self._calc()

    def _now(self):
        self.zone.setCurrentText(local_zone_name())
        self.when.setDateTime(QDateTime.currentDateTime())

    def _copy(self):
        if self.short:
            QApplication.clipboard().setText(self.short)

    def _calc(self, *_):
        zone = self.zone.currentText()
        try:
            ZoneInfo(zone)
        except Exception:
            self.out.setText("<p style='color:#c0504d'>Pick a time zone from the list.</p>")
            self.short = ""
            return
        naive = self.when.dateTime().toPython().replace(tzinfo=None, second=0, microsecond=0)
        self.short, long = date_in_zone(naive, zone)
        e = html.escape
        note = ("" if "Anno" in self.short else
                "<p style='color:#8a8496'>This is before the spring equinox of 1904 e.v., "
                "when Anno 0 of the New Aeon began, so it has no Anno.</p>")
        self.out.setText(f"<p style='font-size:17pt;color:{GOLD}'>{e(self.short)}</p>"
                         f"<p style='color:#8a8496'>{e(long)}</p>{note}")
