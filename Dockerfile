# python:3.12-slim, pinned by digest so the build never changes under us.
FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS build
RUN apt-get update && apt-get install -y --no-install-recommends gcc g++ libc6-dev \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
# requirements.txt comes from uv.lock with hashes: any changed package fails the build.
RUN pip install --no-cache-dir --require-hashes --prefix=/install -r requirements.txt

FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=build /install /usr/local
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /srv
COPY positions/ positions/
USER 10001
# Cloud Run sets PORT. One process: Swiss Ephemeris calls run one at a time anyway.
CMD ["sh", "-c", "exec uvicorn positions.main:app --host 0.0.0.0 --port ${PORT:-8080} --no-server-header"]
