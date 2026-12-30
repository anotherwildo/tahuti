"""Charts. The expected positions are from Swiss Ephemeris 2.10.03 (its built-in
Moshier model); 600 random charts between 1800 and 2100 agreed to about 1 minute of arc."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from tahuti.chart import HOUSE_SYSTEMS, PLANETS, as_text, cast, decan, degrees

CASES = [
    ("1875-10-12T23:40:00+00:00", 52.28, -1.53,
     [199.234, 352.785, 223.358, 204.407, 292.881, 217.128, 319.517, 139.127, 31.996, 53.243],
     [127.627, 144.289, 165.892, 195.855, 235.875, 276.568, 307.627, 324.289, 345.892, 15.855, 55.875, 96.568]),
    ("1904-04-08T10:00:00+00:00", 30.05, 31.24,
     [18.141, 295.598, 31.189, 354.204, 31.233, 9.209, 318.771, 269.949, 93.31, 78.916],
     [117.929, 140.837, 167.425, 198.938, 233.62, 267.384, 297.929, 320.837, 347.425, 18.938, 53.62, 87.384]),
    ("2000-01-01T12:00:00+00:00", 33.7, -84.1,
     [280.369, 223.324, 271.889, 241.566, 327.963, 25.253, 40.396, 314.809, 303.193, 251.455],
     [269.589, 305.165, 343.633, 17.739, 45.06, 67.908, 89.589, 125.165, 163.633, 197.739, 225.06, 247.908]),
    ("2026-12-30T19:57:00+00:00", -33.87, 151.21,
     [279.129, 189.609, 278.031, 232.327, 159.73, 146.511, 8.289, 62.338, 1.706, 304.317],
     [293.183, 314.853, 339.963, 10.589, 46.057, 81.606, 113.183, 134.853, 159.963, 190.589, 226.057, 261.606]),
]


def apart(a, b):
    return abs((a - b + 180) % 360 - 180)


@pytest.mark.parametrize("when, lat, east, planets, cusps", CASES)
def test_positions_and_houses_match_swiss_ephemeris(when, lat, east, planets, cusps):
    c = cast(datetime.fromisoformat(when), lat, east)
    for name, lon in zip(PLANETS, planets):
        assert apart(c[name].lon, lon) < 0.025, name
    assert c.system == "Placidus"
    for got, want in zip(c.houses, cusps):
        assert apart(got, want) < 0.01
    assert c["Ascendant"].lon == c.houses[0]
    assert apart(c["Midheaven"].lon, c.houses[9]) < 1e-6


def test_decans_are_the_small_cards():
    assert decan(0) == "Mars in Aries"
    assert decan(120) == "Saturn in Leo"
    assert decan(359.99) == "Mars in Pisces"
    for lon in range(0, 360, 10):
        assert decan(lon + 5)
    c = cast(datetime(2000, 1, 1, 12, tzinfo=timezone.utc))
    assert [k.id for _, k in c["Sun"].cards] == ["atu-19", "atu-15", "disks-3"]
    assert len(c["Pluto"].cards) == 2       # no Atu of its own


def test_degrees_never_round_into_the_next_sign():
    assert degrees(29.9999) == "29°59′"
    assert degrees(30) == "0°00′"


def test_without_a_place_there_are_no_houses():
    c = cast(datetime(2026, 12, 30, 12, tzinfo=timezone.utc))
    assert not c.houses and all(p.house is None for p in c.points)
    assert "houses" not in as_text(c)


def test_every_system_places_every_planet():
    when = datetime(1875, 10, 12, 23, 40, tzinfo=timezone.utc)
    for system in HOUSE_SYSTEMS:
        c = cast(when, 52.28, -1.53, system)
        assert c.system == system and len(c.houses) == 12
        assert all(1 <= c[p].house <= 12 for p in PLANETS)


def test_placidus_gives_way_near_the_pole():
    c = cast(datetime(2026, 6, 21, 12, tzinfo=timezone.utc), 78.2, 15.6)
    assert c.system == "Equal" and "pole" in c.note


def test_years_outside_the_checked_range_are_refused():
    with pytest.raises(ValueError):
        cast(datetime(1500, 1, 1, tzinfo=timezone.utc))


def test_chart_window(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QDateTime, QSettings, QUrl
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    QSettings.setPath(QSettings.NativeFormat, QSettings.UserScope, str(tmp_path))
    from tahuti.chartview import ChartDialog, spread_out
    d = ChartDialog()
    chosen = []
    d.card_chosen.connect(chosen.append)
    d.zone.setCurrentText("UTC")
    d.when.setDateTime(QDateTime(2000, 1, 1, 12, 0, 0))
    d.placed.setChecked(True)
    d.lat.setValue(33.7)
    d.east.setValue(-84.1)
    assert d.chart.when == datetime(2000, 1, 1, 12, tzinfo=ZoneInfo("UTC"))
    assert "Placidus houses" in d.out.toPlainText()
    assert not d.grab().isNull()
    d._link(QUrl("card:atu-19"))
    assert chosen == ["atu-19"]
    d.zone.setCurrentText("Nowhere")
    assert d.chart is None
    d.close()
    app.processEvents()
    near = spread_out([10, 11, 12, 200])
    assert near[1] - near[0] > 6.9 and near[2] - near[1] > 6.9
