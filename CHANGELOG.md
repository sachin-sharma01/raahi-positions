# Changelog

Newest first. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Added

- For Shadbala: MC (10th-house point), each body's ecliptic latitude and declination in `POST /v1/positions`, and `POST /v1/sun` for sunrise and sunset (Hindu or visible convention).

- `POST /v1/positions`: sidereal longitudes and speeds of 9 bodies, Lahiri ayanamsa and the ascendant, for up to 500 moments per call. `GET /health`.
- Tests that demand the original Raahi engine's numbers (to within a billionth of a degree), plus input checks.
- Docker image (pinned base, hashed packages, runs without admin rights).
- Deploy builds with a small `builder` account (build rights only), not Google's default compute account.
- CI: tests, pip-audit, Semgrep, gitleaks, Docker build. Deploy to Cloud Run (Mumbai, private), off until Google Cloud is set up.
