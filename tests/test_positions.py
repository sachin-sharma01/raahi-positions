import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from positions.main import MAX_MOMENTS, app

# Different CPUs round the last digits differently (about 1e-12 degrees),
# so "same as the engine" means within a billionth of a degree.
TOLERANCE = 1e-9

client = TestClient(app)
GOLDEN = json.loads((Path(__file__).parent / "golden.json").read_text())


def post(body):
    return client.post("/v1/positions", json=body)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"ok": True}


@pytest.mark.parametrize("field", ["utc", "jd"])
def test_matches_engine_exactly(field):
    """Same numbers as jyotish-api's engine (tests/golden.json)."""
    moments = [{field: c[field], "lat": c["lat"], "lon": c["lon"]} for c in GOLDEN]
    r = post({"moments": moments})
    assert r.status_code == 200
    data = r.json()
    assert data["ayanamsa_mode"] == "lahiri"
    for case, got in zip(GOLDEN, data["results"]):
        assert got["jd"] == case["jd"]
        assert got["ayanamsa"] == pytest.approx(case["ayanamsa"], abs=TOLERANCE)
        assert got["ascendant"] == pytest.approx(case["ascendant"], abs=TOLERANCE)
        for name, lon in case["bodies"].items():
            assert got["bodies"][name]["lon"] == pytest.approx(lon, abs=TOLERANCE), (case["utc"], name)


def test_no_place_means_no_ascendant():
    r = post({"moments": [{"jd": 2451545.0}]})
    assert r.status_code == 200
    assert r.json()["results"][0]["ascendant"] is None


def test_speed_shows_retrograde():
    # Rahu (mean node) always moves backwards; the Sun never does.
    bodies = post({"moments": [{"jd": 2451545.0}]}).json()["results"][0]["bodies"]
    assert bodies["Rahu"]["speed"] < 0
    assert bodies["Sun"]["speed"] > 0
    assert "Ketu" not in bodies


def test_ephemeris_is_reported():
    assert post({"moments": [{"jd": 2451545.0}]}).json()["ephemeris"] in {"moshier", "swiss"}


@pytest.mark.parametrize("moment", [
    {},                                              # no time
    {"jd": 2451545.0, "utc": "2000-01-01T12:00:00Z"},  # both
    {"jd": 1.0},                                     # before 1800
    {"jd": 9e9},                                     # after 2400
    {"utc": "2000-01-01T12:00:00"},                  # no timezone
    {"utc": "2000-01-01T12:00:00+05:30"},            # not UTC
    {"utc": "1700-01-01T00:00:00Z"},                 # before 1800
    {"jd": 2451545.0, "lat": 10.0},                  # lat without lon
    {"jd": 2451545.0, "lat": 91.0, "lon": 0.0},      # bad lat
    {"jd": 2451545.0, "lat": 0.0, "lon": 181.0},     # bad lon
    {"jd": 2451545.0, "name": "x"},                  # unknown field
    {"jd": "abc"},                                   # not a number
])
def test_refuses_bad_moments(moment):
    r = post({"moments": [moment]})
    assert r.status_code == 422
    assert r.json()["error"] == "invalid request"


def test_refuses_too_many_or_none():
    assert post({"moments": []}).status_code == 422
    assert post({"moments": [{"jd": 2451545.0}] * (MAX_MOMENTS + 1)}).status_code == 422
    assert post({"moments": [{"jd": 2451545.0}], "extra": 1}).status_code == 422


def test_refuses_big_body():
    r = client.post("/v1/positions", content=b"x" * (70 * 1024),
                    headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_no_docs_and_plain_errors():
    for path in ["/docs", "/redoc", "/openapi.json", "/nope"]:
        r = client.get(path)
        assert r.status_code == 404
        assert r.json() == {"error": "not found"}
    r = client.get("/v1/positions")
    assert r.status_code == 405 and r.json() == {"error": "request refused"}
