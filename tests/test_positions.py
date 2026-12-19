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


# ── Shadbala inputs: MC, latitude, declination ───────────────────────────────

def test_mc_only_with_place():
    with_place = post({"moments": [{"jd": 2451545.0, "lat": 28.6, "lon": 77.2}]}).json()["results"][0]
    without = post({"moments": [{"jd": 2451545.0}]}).json()["results"][0]
    assert 0 <= with_place["mc"] < 360
    assert without["mc"] is None


def test_latitude_and_declination():
    bodies = post({"moments": [{"jd": 2451545.0}]}).json()["results"][0]["bodies"]
    assert bodies["Sun"]["decl"] == pytest.approx(-23.03, abs=0.01)   # early January
    assert abs(bodies["Sun"]["lat"]) < 0.01                           # the Sun is on the ecliptic
    for b in bodies.values():
        assert -90 <= b["decl"] <= 90 and -90 <= b["lat"] <= 90


# ── Sunrise and sunset ────────────────────────────────────────────────────────

DELHI_MIDNIGHT_2000 = 2451544.2708333335   # 2000-01-01 00:00 IST, in UT


def clock(jd):
    minutes = round((jd - DELHI_MIDNIGHT_2000) * 1440)
    return divmod(minutes, 60)


def sun(mode=None, **place):
    body = {"items": [{"jd": DELHI_MIDNIGHT_2000, "lat": 28.6139, "lon": 77.209, **place}]}
    if mode:
        body["mode"] = mode
    return client.post("/v1/sun", json=body)


def test_delhi_sunrise_matches_published_times():
    r = sun("visible").json()
    assert r["mode"] == "visible"
    result = r["results"][0]
    assert clock(result["sunrise"]) in {(7, 13), (7, 14), (7, 15)}
    assert clock(result["sunset"]) in {(17, 34), (17, 35), (17, 36)}


def test_hindu_sunrise_is_default_and_later():
    hindu = sun().json()
    visible = sun("visible").json()["results"][0]
    assert hindu["mode"] == "hindu"
    h = hindu["results"][0]
    assert visible["sunrise"] < h["sunrise"] < visible["sunrise"] + 10 / 1440
    assert visible["sunset"] - 10 / 1440 < h["sunset"] < visible["sunset"]


def test_no_sunrise_in_arctic_summer():
    r = client.post("/v1/sun", json={"items": [{"jd": 2451716.5, "lat": 78.2, "lon": 15.6}]})
    assert r.json()["results"][0] == {"jd": 2451716.5, "sunrise": None, "sunset": None}


@pytest.mark.parametrize("body", [
    {"items": []},
    {"items": [{"jd": 2451545.0, "lat": 10.0}]},
    {"items": [{"jd": 2451545.0, "lat": 10.0, "lon": 10.0}], "mode": "western"},
    {"items": [{"jd": 2451545.0, "lat": 100.0, "lon": 10.0}]},
    {"items": [{"jd": 1.0, "lat": 10.0, "lon": 10.0}]},
])
def test_sun_refuses_bad_input(body):
    assert client.post("/v1/sun", json=body).status_code == 422
