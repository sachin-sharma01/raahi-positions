"""Swiss Ephemeris calls. Numbers in, numbers out: no astrology rules.

The calls match jyotish-api's engine (Lahiri ayanamsa, sidereal positions,
mean node for Rahu, ascendant from swe.houses), so its results stay the same.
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

# The engine's flags. The longitude always comes from these, so it matches
# the engine bit for bit.
_FLAGS = swe.FLG_SWIEPH | swe.FLG_SIDEREAL
# Speed (degrees per day, negative = retrograde) needs FLG_SPEED, which can
# change the longitude's last digit, so it is a second call.
_SPEED_FLAGS = _FLAGS | swe.FLG_SPEED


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
            position, _ = swe.calc_ut(jd, body_id, _FLAGS)
            motion, _ = swe.calc_ut(jd, body_id, _SPEED_FLAGS)
            bodies[name] = {"lon": position[0], "speed": motion[3]}
        ascendant = None
        if lat is not None and lon is not None:
            # The house system does not change the ascendant; "P" matches the engine.
            _, ascmc = swe.houses(jd, lat, lon, b"P")
            ascendant = (ascmc[0] - ayanamsa) % 360
    return {"jd": jd, "ayanamsa": ayanamsa, "bodies": bodies, "ascendant": ascendant}
