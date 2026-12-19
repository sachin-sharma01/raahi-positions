"""Write tests/golden.json from jyotish-api's own ephemeris code.

Run once, from this repo, with the engine on the path:
    ENGINE=../jyotish-api/engine uv run python scripts/make_golden.py
The moments and places are made up: no real person's birth details.
"""

import json
import os
import random
import sys

sys.path.insert(0, os.environ["ENGINE"])
from jyotish_engine import ephemeris as eng  # noqa: E402

rng = random.Random(20261219)
places = [(23.34, 85.31), (19.08, 72.88), (51.51, -0.13), (40.71, -74.01),
          (-33.87, 151.21), (64.15, -21.94), (0.0, 0.0), (-54.8, -68.3)]
cases = []
for i in range(120):
    year = rng.randint(1800, 2399)
    month = rng.randint(1, 12)
    day = rng.randint(1, 28)
    hour, minute = rng.randint(0, 23), rng.randint(0, 59)
    lat, lon = places[i % len(places)]
    jd = eng.get_julian_day(f"{year:04d}-{month:02d}-{day:02d}", f"{hour:02d}:{minute:02d}", 0.0)
    eng.swe.set_sid_mode(eng.swe.SIDM_LAHIRI)  # as get_all_positions does first
    cases.append({
        "utc": f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:00Z",
        "lat": lat, "lon": lon, "jd": jd,
        "ayanamsa": eng.swe.get_ayanamsa(jd),
        "ascendant": eng.get_ascendant(jd, lat, lon),
        "bodies": {n: eng.get_sidereal_longitude(jd, pid) for n, pid in eng.PLANET_IDS.items()},
    })
json.dump(cases, open("tests/golden.json", "w"), indent=1)
print(len(cases), "cases")
