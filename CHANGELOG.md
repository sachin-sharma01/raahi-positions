# Changelog

Newest first. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Added

- `POST /v1/positions`: sidereal longitudes and speeds of 9 bodies, Lahiri ayanamsa and the ascendant, for up to 500 moments per call. `GET /health`.
- Tests that demand the original Raahi engine's numbers (to within a billionth of a degree), plus input checks.
- Docker image (pinned base, hashed packages, runs without admin rights).
- Deploy builds with a small `builder` account (build rights only), not Google's default compute account.
- CI: tests, pip-audit, Semgrep, gitleaks, Docker build. Deploy to Cloud Run (Mumbai, private), off until Google Cloud is set up.
