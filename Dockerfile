# syntax=docker/dockerfile:1
#
# Multi-stage build for the Cynify report engine. Produces a non-root,
# read-only-root-filesystem-compatible image that can run either the
# internal API (default) or the worker loop (override CMD).
#
# NOTE on the pinned digest below: this development sandbox has neither
# Docker nor outbound network access, so the exact current digest for
# python:3.12-slim could not be resolved or verified here. Before using
# this Dockerfile for a real build, resolve and pin it explicitly:
#   docker pull python:3.12-slim
#   docker inspect --format='{{index .RepoDigests 0}}' python:3.12-slim
# and replace BASE_IMAGE_DIGEST_PLACEHOLDER below with that value. Do not
# ship this file with the placeholder still in place.
ARG BASE_IMAGE=python:3.12-slim@sha256:BASE_IMAGE_DIGEST_PLACEHOLDER

# ---------------------------------------------------------------------------
# Stage 1: builder -- installs dependencies into an isolated prefix so the
# runtime stage never contains pip, build tools, or the lockfile itself.
# ---------------------------------------------------------------------------
FROM ${BASE_IMAGE} AS builder

WORKDIR /build

COPY requirements-lock.txt pyproject.toml README.md ./
COPY src/ ./src/

RUN pip install --no-cache-dir --prefix=/install -r requirements-lock.txt \
    && pip install --no-cache-dir --prefix=/install --no-deps .

# ---------------------------------------------------------------------------
# Stage 2: runtime -- minimal, non-root, no build tools, no lockfile.
# ---------------------------------------------------------------------------
FROM ${BASE_IMAGE} AS runtime

RUN groupadd --gid 10001 cynify \
    && useradd --uid 10001 --gid cynify --no-create-home --shell /usr/sbin/nologin cynify \
    && mkdir -p /tmp/cynify /app \
    && chown -R cynify:cynify /tmp/cynify /app

COPY --from=builder /install /usr/local
COPY --chown=cynify:cynify src/ /app/src/
COPY --chown=cynify:cynify assets/ /app/assets/

WORKDIR /app
USER cynify

# Read-only-root-filesystem support: every writable path the engine ever
# touches (temp job workdirs in jobs.py, matplotlib's font/config cache,
# diagnostic dumps when explicitly enabled) is redirected under this one
# directory, which the orchestrator mounts as a writable volume/tmpfs even
# when the rest of the filesystem is read-only (e.g. `docker run --read-only
# --tmpfs /tmp/cynify:uid=10001,gid=10001 ...`).
ENV TMPDIR=/tmp/cynify \
    MPLCONFIGDIR=/tmp/cynify/mplconfig \
    CYNIFY_DIAGNOSTIC_DIR=/tmp/cynify/diagnostics \
    PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    ENABLE_DIAGNOSTIC_DUMPS=false

EXPOSE 8000

# Liveness check for the API service (the default CMD). If this image is
# run as the worker instead (CMD python -m worker.main), override or
# disable this HEALTHCHECK at the orchestration level -- the worker has no
# HTTP listener to probe, and its liveness should be judged by whether it
# is still consuming from its queue.
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]

CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
