"""HTTP API: POST /v1/positions, POST /v1/sun and GET /health."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import ephemeris

MAX_MOMENTS = 500
MAX_BODY_BYTES = 64 * 1024
# 1 Jan 1800 to 1 Jan 2400, 00:00 UT.
JD_MIN = 2378496.5
JD_MAX = 2597641.5

app = FastAPI(
    title="raahi-positions",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


class Moment(BaseModel):
    """One moment, as a Julian Day (UT) or a UTC time, with an optional place."""

    model_config = ConfigDict(extra="forbid")

    jd: Annotated[float, Field(ge=JD_MIN, le=JD_MAX)] | None = None
    utc: datetime | None = None
    lat: Annotated[float, Field(ge=-90, le=90)] | None = None
    lon: Annotated[float, Field(ge=-180, le=180)] | None = None

    @model_validator(mode="after")
    def check(self) -> "Moment":
        if (self.jd is None) == (self.utc is None):
            raise ValueError("give exactly one of jd or utc")
        if (self.lat is None) != (self.lon is None):
            raise ValueError("give both lat and lon, or neither")
        if self.utc is not None:
            if self.utc.tzinfo is None or self.utc.utcoffset() != timezone.utc.utcoffset(None):
                raise ValueError("utc must end in Z or +00:00")
            if not 1800 <= self.utc.year < 2400:
                raise ValueError("utc must be between 1800 and 2400")
        return self

    def to_jd(self) -> float:
        if self.jd is not None:
            return self.jd
        t = self.utc
        assert t is not None
        hour = t.hour + t.minute / 60.0 + (t.second + t.microsecond / 1e6) / 3600.0
        return ephemeris.julian_day(t.year, t.month, t.day, hour)


class Place(BaseModel):
    """A moment (Julian Day, UT) and a place, for sunrise and sunset."""

    model_config = ConfigDict(extra="forbid")

    jd: Annotated[float, Field(ge=JD_MIN, le=JD_MAX)]
    lat: Annotated[float, Field(ge=-90, le=90)]
    lon: Annotated[float, Field(ge=-180, le=180)]


class SunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["hindu", "visible"] = "hindu"
    items: Annotated[list[Place], Field(min_length=1, max_length=MAX_MOMENTS)]


class PositionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    moments: Annotated[list[Moment], Field(min_length=1, max_length=MAX_MOMENTS)]


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    length = request.headers.get("content-length")
    if length is not None and (not length.isdigit() or int(length) > MAX_BODY_BYTES):
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Say what was wrong with the input, never anything about the code.
    problems = [
        {"where": ".".join(str(p) for p in e["loc"][1:]), "problem": e["msg"]}
        for e in exc.errors()[:10]
    ]
    return JSONResponse({"error": "invalid request", "problems": problems}, status_code=422)


@app.exception_handler(StarletteHTTPException)
async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse({"error": "not found" if exc.status_code == 404 else "request refused"},
                        status_code=exc.status_code)


@app.exception_handler(Exception)
async def server_error(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse({"error": "server error"}, status_code=500)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/v1/positions")
def get_positions(body: PositionsRequest) -> dict:
    results = [ephemeris.positions(m.to_jd(), m.lat, m.lon) for m in body.moments]
    return {
        "ayanamsa_mode": "lahiri",
        "ephemeris": ephemeris.ephemeris_used(),
        "results": results,
    }


@app.post("/v1/sun")
def get_sun(body: SunRequest) -> dict:
    """The first sunrise and sunset after each moment, at its place."""
    results = [ephemeris.sun_rise_set(i.jd, i.lat, i.lon, body.mode) for i in body.items]
    return {"mode": body.mode, "ephemeris": ephemeris.ephemeris_used(), "results": results}
