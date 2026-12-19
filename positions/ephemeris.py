"""Swiss Ephemeris calls. Numbers in, numbers out: no astrology rules.

The calls match jyotish-api's engine (Lahiri ayanamsa, sidereal positions,
mean node for Rahu, ascendant from swe.houses), so its results stay the same (to within a billionth of a degree).
"""

from __future__ import annotations

import functools
import threading

import swisseph as swe

# The Swiss Ephemeris C library keeps global state, so one call at a time.
_LOCK = threading.Lock()

BODIES: dict[str, int] = {
    "Sun": swe.SUN,
    "Moon": swe.MOON,
    "Mars": swe.MARS,
    "Mercury": swe.MERCURY,
    "Jupiter": swe.JUPITER,
    "Venus": swe.VENUS,
    "Saturn": swe.SATURN,
    "Rahu": swe.MEAN_NODE,
}

# The engine's flags plus FLG_SPEED, for daily motion (negative = retrograde).
# FLG_SPEED can move the longitude's last digits (about 1e-14 degrees).
_FLAGS = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED


def julian_day(year: int, month: int, day: int, hour: float) -> float:
    """Julian Day (UT) for a Gregorian calendar date and decimal hour."""
    return swe.julday(year, month, day, hour)


@functools.cache
def ephemeris_used() -> str:
    """Which ephemeris Swiss Ephemeris really uses.

    No ephemeris files ship with this service (the engine has none either),
    so Swiss Ephemeris falls back to its built-in Moshier model.
    """
    with _LOCK:
        swe.set_sid_mode(swe.SIDM_LAHIRI)
        _, retflag = swe.calc_ut(2451545.0, swe.SUN, _FLAGS)
    return "moshier" if retflag & swe.FLG_MOSEPH else "swiss"


def positions(jd: float, lat: float | None, lon: float | None) -> dict:
    """Sidereal positions at one moment.

    Returns the Lahiri ayanamsa, each body's longitude and speed (degrees
    and degrees per day), and the sidereal ascendant when a place is given.
    Ketu is not returned: it is always Rahu + 180.
    """
    with _LOCK:
        swe.set_sid_mode(swe.SIDM_LAHIRI)
        ayanamsa = swe.get_ayanamsa(jd)
        bodies = {}
        for name, body_id in BODIES.items():
            values, _ = swe.calc_ut(jd, body_id, _FLAGS)
            bodies[name] = {"lon": values[0], "speed": values[3]}
        ascendant = None
        if lat is not None and lon is not None:
            # The house system does not change the ascendant; "P" matches the engine.
            _, ascmc = swe.houses(jd, lat, lon, b"P")
            ascendant = (ascmc[0] - ayanamsa) % 360
    return {"jd": jd, "ayanamsa": ayanamsa, "bodies": bodies, "ascendant": ascendant}
