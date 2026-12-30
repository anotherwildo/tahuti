"""Astrological charts: planets, lunar nodes, angles, houses and aspects, each with
its Thoth cards.

Positions come from Astronomy Engine (MIT, tahuti/_vendor), whose authors state an
accuracy of about one minute of arc. They are apparent, geocentric and tropical, on
the ecliptic of date, as astrologers use them.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from ._vendor import astronomy as astro
from .cards import DECK, Card
from .thelemic import SIGN_NAMES, SIGNS, thelemic_date

PLANETS = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn",
           "Uranus", "Neptune", "Pluto"]
GLYPHS = {"Sun": "☉", "Moon": "☽", "Mercury": "☿", "Venus": "♀", "Mars": "♂",
          "Jupiter": "♃", "Saturn": "♄", "Uranus": "♅", "Neptune": "♆", "Pluto": "♇",
          "North Node": "☊", "South Node": "☋", "Ascendant": "Asc", "Midheaven": "MC"}
DECAN_RULERS = ["Mars", "Sun", "Venus", "Mercury", "Moon", "Saturn", "Jupiter"]  # from 0° Aries
HOUSE_SYSTEMS = ["Placidus", "Equal", "Whole sign"]
ASPECTS = [("conjunction", "☌", 0, 8), ("sextile", "⚹", 60, 5), ("square", "□", 90, 7),
           ("trine", "△", 120, 7), ("opposition", "☍", 180, 8)]
# The years checked against another ephemeris; see tests/test_chart.py.
FIRST_YEAR, LAST_YEAR = 1800, 2100

ATU = {c.attribution: c for c in DECK if c.arcana == "major"}
SMALL = {c.attribution: c for c in DECK if " in " in c.attribution}


def decan(lon: float) -> str:
    """The decan holding a longitude, named as the small cards are: "Saturn in Leo"."""
    n = int(lon % 360 // 10)
    return f"{DECAN_RULERS[n % 7]} in {SIGN_NAMES[n // 3]}"


def degrees(lon: float) -> str:
    """12°34′ of a sign. Minutes are cut off, not rounded, so the sign is never wrong."""
    minutes = int(lon % 360 * 60 + 1e-7)
    return f"{minutes // 60 % 30}°{minutes % 60:02d}′"


@dataclass
class Point:
    name: str
    lon: float
    speed: float | None = None   # degrees a day; None for the angles
    house: int | None = None

    @property
    def glyph(self) -> str:
        return GLYPHS[self.name]

    @property
    def sign(self) -> str:
        return SIGN_NAMES[int(self.lon // 30)]

    @property
    def sign_glyph(self) -> str:
        return SIGNS[int(self.lon // 30)]

    @property
    def retrograde(self) -> bool:
        return self.name in PLANETS and self.speed is not None and self.speed < 0

    @property
    def text(self) -> str:
        return f"{degrees(self.lon)} {self.sign}" + (" retrograde" if self.retrograde else "")

    @property
    def cards(self) -> list[tuple[str, Card]]:
        """The Atu of the planet (the seven that have one), of the sign, and the small
        card of the decan."""
        out = [(self.name, ATU[self.name])] if self.name in ATU else []
        d = decan(self.lon)
        return out + [(self.sign, ATU[self.sign]), (d, SMALL[d])]


@dataclass
class Aspect:
    a: str
    b: str
    name: str
    glyph: str
    orb: float


@dataclass
class Chart:
    when: datetime
    points: list[Point]
    aspects: list[Aspect]
    houses: list[float] = field(default_factory=list)   # twelve cusps, or none
    system: str = ""        # the system used, which can differ from the one asked for
    note: str = ""

    def __getitem__(self, name: str) -> Point:
        return next(p for p in self.points if p.name == name)


def _time(when: datetime) -> astro.Time:
    u = when.astimezone(timezone.utc)
    return astro.Time.Make(u.year, u.month, u.day, u.hour, u.minute,
                           u.second + u.microsecond / 1e6)


def longitude(planet: str, when: datetime) -> float:
    t = _time(when)
    v = astro.GeoVector(astro.Body[planet], t, True)
    v = astro.RotateVector(astro.Rotation_EQJ_ECT(t), v)
    return math.degrees(math.atan2(v.y, v.x)) % 360


def mean_node(when: datetime) -> float:
    """The Moon's mean ascending node (Meeus, Astronomical Algorithms, ch. 47)."""
    c = _time(when).tt / 36525
    return (125.0445479 - 1934.1362891 * c + 0.0020754 * c**2 + c**3 / 467441
            - c**4 / 60616000) % 360


def _apart(a: float, b: float) -> float:
    return (a - b + 180) % 360 - 180


def _angles(when: datetime, lat: float, east: float) -> tuple[float, float, float, float]:
    """Ascendant, Midheaven, right ascension of the Midheaven and obliquity, in degrees."""
    t = _time(when)
    ramc = (astro.SiderealTime(t) * 15 + east) % 360
    # The true obliquity is the tilt between the equator and the ecliptic of date.
    pole = astro.RotateVector(astro.Rotation_ECT_EQD(t), astro.Vector(0, 0, 1, t))
    eps = math.atan2(math.hypot(pole.x, pole.y), pole.z)
    r, f = math.radians(ramc), math.radians(lat)
    mc = math.degrees(math.atan2(math.sin(r), math.cos(r) * math.cos(eps))) % 360
    asc = math.degrees(math.atan2(math.cos(r), -(math.sin(r) * math.cos(eps)
                                                 + math.tan(f) * math.sin(eps)))) % 360
    return asc, mc, ramc, math.degrees(eps)


def _placidus(asc: float, mc: float, ramc: float, eps: float, lat: float) -> list[float] | None:
    """Placidus cusps, or None inside the polar circles, where they don't exist."""
    if abs(lat) >= 90 - eps:
        return None
    e, f = math.radians(eps), math.radians(lat)

    def cusp(offset: float, share: float, below: bool) -> float | None:
        ra = math.radians(ramc + offset)
        for _ in range(100):
            dec = math.atan(math.sin(ra) * math.tan(e))
            x = math.tan(f) * math.tan(dec)
            if abs(x) > 1:
                return None
            semi = 90 + math.degrees(math.asin(x))      # half the time above the horizon
            new = math.radians(ramc + 180 - (180 - semi) * share if below
                               else ramc + semi * share)
            moved = abs(math.sin((new - ra) / 2))
            ra = new
            if moved < 1e-10:
                break
        return math.degrees(math.atan2(math.sin(ra), math.cos(ra) * math.cos(e))) % 360

    c11, c12 = cusp(30, 1 / 3, False), cusp(60, 2 / 3, False)
    c2, c3 = cusp(120, 2 / 3, True), cusp(150, 1 / 3, True)
    if None in (c11, c12, c2, c3):
        return None
    half = [asc, c2, c3, (mc + 180) % 360, (c11 + 180) % 360, (c12 + 180) % 360]
    return half + [(x + 180) % 360 for x in half]


def _house_of(lon: float, cusps: list[float]) -> int:
    for i in range(12):
        if (lon - cusps[i]) % 360 < (cusps[(i + 1) % 12] - cusps[i]) % 360:
            return i + 1
    return 12


def cast(when: datetime, lat: float | None = None, east: float | None = None,
         system: str = "Placidus") -> Chart:
    """The chart of a moment. Give a latitude and a longitude (degrees, north and east
    positive) for the Ascendant, Midheaven and houses."""
    if when.tzinfo is None:
        when = when.astimezone()
    if not FIRST_YEAR <= when.year <= LAST_YEAR:
        raise ValueError(f"Charts cover the years {FIRST_YEAR} to {LAST_YEAR}.")
    if system not in HOUSE_SYSTEMS:
        raise ValueError(f"Unknown house system: {system}")
    step = timedelta(hours=1)
    points = [Point(p, longitude(p, when),
                    _apart(longitude(p, when + step), longitude(p, when - step)) * 12)
              for p in PLANETS]
    node = mean_node(when)
    points += [Point("North Node", node, -0.053), Point("South Node", (node + 180) % 360, -0.053)]
    aspects = []
    for i, a in enumerate(points[:10]):
        for b in points[i + 1:10]:
            gap = abs(_apart(a.lon, b.lon))
            for name, glyph, angle, orb in ASPECTS:
                if abs(gap - angle) <= orb:
                    aspects.append(Aspect(a.name, b.name, name, glyph, abs(gap - angle)))
    aspects.sort(key=lambda x: x.orb)
    chart = Chart(when, points, aspects)
    if lat is None or east is None:
        return chart
    if not (-90 < lat < 90 and -180 <= east <= 180):
        raise ValueError("Latitude must be between -90 and 90, longitude between -180 and 180.")
    asc, mc, ramc, eps = _angles(when, lat, east)
    if system == "Placidus":
        cusps = _placidus(asc, mc, ramc, eps, lat)
        if cusps is None:
            system = "Equal"
            chart.note = "Placidus houses don't exist this near the pole, so these are Equal houses."
    if system == "Equal":
        cusps = [(asc + 30 * i) % 360 for i in range(12)]
    elif system == "Whole sign":
        cusps = [(asc // 30 * 30 + 30 * i) % 360 for i in range(12)]
    chart.houses, chart.system = cusps, system
    for p in points:
        p.house = _house_of(p.lon, cusps)
    points += [Point("Ascendant", asc), Point("Midheaven", mc)]
    return chart


def as_text(chart: Chart) -> str:
    """The chart as plain text, for the clipboard."""
    lines = [thelemic_date(chart.when)[0], chart.when.strftime("%Y-%m-%d %H:%M %Z"), ""]
    for p in chart.points:
        cards = ", ".join(c.name for _, c in p.cards)
        house = f", house {p.house}" if p.house else ""
        lines.append(f"{p.name}: {p.text}{house} ({cards})")
    if chart.houses:
        lines += ["", f"{chart.system} houses: "
                  + ", ".join(f"{i + 1} {degrees(c)} {SIGN_NAMES[int(c // 30)]}"
                              for i, c in enumerate(chart.houses))]
    lines += [""] + [f"{a.a} {a.name} {a.b} (orb {a.orb:.1f}°)" for a in chart.aspects]
    return "\n".join(lines)
