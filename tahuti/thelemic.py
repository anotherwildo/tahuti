"""Thelemic date, e.g. "☉ in 12° ♐ · ☽ in 24° ♓ · Dies Veneris · Anno Vxii".

Sun and Moon from the usual low-precision formulas (Meeus), good to well
under a degree. The year begins at the spring equinox; Anno 0 began in 1904.
Same method as the date in the footer of williammaitland.net.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone

SIGNS = "♈♉♊♋♌♍♎♏♐♑♒♓"
SIGN_NAMES = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio",
              "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
DAYS = ["Lunae", "Martis", "Mercurii", "Jovis", "Veneris", "Saturni", "Solis"]  # Mon..Sun
R = math.pi / 180


def _norm(a: float) -> float:
    return a % 360


def sun_longitude(d: float) -> float:
    g = _norm(357.529 + 0.98560028 * d) * R
    q = _norm(280.459 + 0.98564736 * d)
    return _norm(q + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))


def moon_longitude(d: float) -> float:
    L = 218.3164477 + 13.17639648 * d
    D = _norm(297.8501921 + 12.19074912 * d) * R
    M = _norm(357.5291092 + 0.98560028 * d) * R
    Mp = _norm(134.9633964 + 13.06499295 * d) * R
    F = _norm(93.2720950 + 13.22935024 * d) * R
    lon = (L + 6.288774 * math.sin(Mp) + 1.274027 * math.sin(2 * D - Mp)
           + 0.658314 * math.sin(2 * D) + 0.213618 * math.sin(2 * Mp)
           - 0.185116 * math.sin(M) - 0.114332 * math.sin(2 * F)
           + 0.058793 * math.sin(2 * D - 2 * Mp) + 0.057066 * math.sin(2 * D - M - Mp)
           + 0.053322 * math.sin(2 * D + Mp) + 0.045758 * math.sin(2 * D - M)
           - 0.040923 * math.sin(M - Mp) - 0.034720 * math.sin(D)
           - 0.030383 * math.sin(M + Mp))
    return _norm(lon)


def roman(n: int, lower: bool = False) -> str:
    if n == 0:
        return "0"
    out = ""
    for v, s in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
                 (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            out += s
            n -= v
    return out.lower() if lower else out


def thelemic_date(now: datetime | None = None) -> tuple[str, str]:
    """Return (short text with glyphs, long text with names).

    The day of the week is taken in the time zone of `now`; dates before the
    spring equinox of 1904 get no Anno.
    """
    now = now or datetime.now().astimezone()
    if now.tzinfo is None:
        now = now.astimezone()
    utc = now.astimezone(timezone.utc)
    d = utc.timestamp() / 86400 + 2440587.5 - 2451545.0
    sun, moon = sun_longitude(d), moon_longitude(d)
    before_equinox = utc.month < 3 or (utc.month == 3 and sun > 180)
    n = utc.year - 1904 - (1 if before_equinox else 0)
    anno = anno_text(n)
    ss, ms = int(sun // 30), int(moon // 30)
    sd, md = int(sun - ss * 30), int(moon - ms * 30)
    day = DAYS[now.weekday()]
    t = "\ufe0e"  # plain-text glyphs, not emoji
    short = f"☉{t} in {sd}° {SIGNS[ss]}{t} · ☽{t} in {md}° {SIGNS[ms]}{t} · Dies {day}"
    long = f"Sun in {sd}° {SIGN_NAMES[ss]}, Moon in {md}° {SIGN_NAMES[ms]}, Dies {day}"
    if anno is None:  # before the equinox of 1904: no Anno of the New Aeon
        return short, long
    return short + f" · Anno {anno}", long + f", Anno {anno}"


def anno_text(n: int) -> str | None:
    """Year n of the Aeon (0 = from the equinox of 1904) as e.g. "Vxii"; None before it."""
    if n < 0:
        return None
    if n == 0:
        return "0"
    return roman(n // 22) + (roman(n % 22, True) if n % 22 else "0")
