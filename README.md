# raahi-positions

Small open-source service that returns sidereal planet positions, Lahiri ayanamsa and the ascendant using Swiss Ephemeris (AGPL-3.0). It holds no astrology rules.

## Why it is separate and open

Swiss Ephemeris is free under the AGPL: a program that uses it on a server must share its source. This service is the only part of Raahi that uses Swiss Ephemeris, and its full source is here. The Raahi backend and its Jyotish rules are separate programs that only ask this service for numbers over HTTP.

The service itself is private: on Cloud Run only the Raahi backend's account may call it.

## API

### `POST /v1/positions`

Up to 500 moments per call. Each moment is a Julian Day (UT) **or** a UTC time, with an optional place.

```json
{"moments": [
  {"utc": "2000-01-01T12:00:00Z", "lat": 23.34, "lon": 85.31},
  {"jd": 2451545.0}
]}
```

Answer:

```json
{"ayanamsa_mode": "lahiri", "ephemeris": "moshier", "results": [
  {"jd": 2451545.0, "ayanamsa": 23.857,
   "bodies": {"Sun": {"lon": 256.516, "speed": 1.019}, "...": {}},
   "ascendant": 12.34}
]}
```

- `lon`: sidereal longitude in degrees (0 to 360). `speed`: degrees per day; negative means retrograde.
- Bodies: Sun, Moon, Mars, Mercury, Jupiter, Venus, Saturn, Rahu (mean node). Ketu is Rahu + 180.
- `ascendant`: sidereal, only when `lat` and `lon` are given; otherwise `null`.
- `ephemeris`: `moshier` means Swiss Ephemeris's built-in model (no data files ship with this service), accurate to about 1 arcsecond.
- Limits: dates from 1800 to 2400, latitude -90 to 90, longitude -180 to 180, request body up to 64 KB. Anything else gets `422` with the reason.

### `GET /health`

`{"ok": true}`

## Work on it

Needs [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run uvicorn positions.main:app --reload
```

`tests/golden.json` holds answers computed by the original Raahi engine code for made-up moments and places (no real person's data), and the tests demand the same numbers to within a billionth of a degree (different CPUs round the last digits differently). `scripts/make_golden.py` rebuilds it.

After changing packages, refresh the Docker requirements:

```bash
uv lock
uv export --no-dev --frozen --no-header --format requirements-txt -o requirements.txt
```

## Checks (every PR)

Tests, `pip-audit`, Semgrep, gitleaks and a Docker build that must answer. GitHub Actions are pinned to exact commits, the Docker base image to a digest, and packages to hashes. New package versions are used only after 7 days.

## Deploy

Merging to `main` deploys to Cloud Run in Mumbai (`asia-south1`), private (`--no-allow-unauthenticated`). It stays off until the repo variables listed in `.github/workflows/deploy.yml` are set. GitHub signs in to Google through Workload Identity Federation, so no key file exists.

## Licence

AGPL-3.0. See `LICENSE`. Swiss Ephemeris is by Astrodienst AG.
