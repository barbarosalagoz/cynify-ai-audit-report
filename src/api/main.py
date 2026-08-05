"""Internal job-submission API.

This is deliberately NOT a public "generate report" endpoint. It is meant
to sit behind an internal network boundary and is protected by
HMAC-signed-request authentication (the *acceptable* pattern from the
worker-authentication spec; the *preferred* pattern -- a private polling
worker with no inbound endpoint at all -- lives in worker/main.py). Every
mutating route requires:
  - X-Cynify-Timestamp: unix seconds, rejected if outside a 5-minute window
  - X-Cynify-Nonce: single-use per request, rejected on replay
  - X-Cynify-Signature: hex HMAC-SHA256 over "{timestamp}.{nonce}.{body}",
    compared with hmac.compare_digest (constant-time)
  - a request-body idempotency_key, passed through to JobStore.claim so a
    retried submission never produces two report generations

A valid, authenticated request only enqueues a job and returns
immediately (202) -- it never calls Claude or renders a PDF inline in the
request/response cycle. The HMAC secret is read once from
CYNIFY_INTERNAL_HMAC_SECRET at import time; if it is not set, the module
raises rather than starting an unauthenticated app.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Request, status
from pydantic import BaseModel, Field

from cynify_engine.jobs import InMemoryJobStore
from cynify_engine.models import ReportJobStatus, ReportType, SUPPORTED_LOCALES
from cynify_engine.telemetry import get_logger, log_event, new_correlation_id
from worker.main import InMemoryJobQueue

logger = get_logger("cynify_api")

REPLAY_WINDOW_SECONDS = 300  # 5 minutes


def _load_hmac_secret() -> bytes:
    secret = os.environ.get("CYNIFY_INTERNAL_HMAC_SECRET")
    if not secret:
        raise RuntimeError(
            "CYNIFY_INTERNAL_HMAC_SECRET is not set. Refusing to start api.main without an "
            "authentication secret configured -- there must never be an unauthenticated path to "
            "job submission."
        )
    return secret.encode("utf-8")


class NonceStore:
    """In-memory, single-use-per-window nonce tracker. A multi-process
    deployment needs a shared store (Redis SETNX with a TTL is the usual
    choice) behind this same interface -- see InMemoryQuotaTracker in
    telemetry.py for the equivalent, already-accepted pattern."""

    def __init__(self, ttl_seconds: float = REPLAY_WINDOW_SECONDS * 2):
        self._ttl = ttl_seconds
        self._seen: dict[str, float] = {}
        self._lock = threading.Lock()

    def check_and_record(self, nonce: str) -> bool:
        """Returns True and records the nonce if it hasn't been seen
        within the TTL window; returns False (replay) otherwise."""
        now = time.time()
        with self._lock:
            self._seen = {n: exp for n, exp in self._seen.items() if exp > now}
            if nonce in self._seen:
                return False
            self._seen[nonce] = now + self._ttl
            return True


@dataclass
class AppState:
    job_store: InMemoryJobStore = field(default_factory=InMemoryJobStore)
    job_queue: InMemoryJobQueue = field(default_factory=InMemoryJobQueue)
    nonce_store: NonceStore = field(default_factory=NonceStore)
    hmac_secret: bytes = field(default_factory=_load_hmac_secret)


app = FastAPI(title="Cynify Internal Report API", docs_url=None, redoc_url=None)
app.state.cynify = AppState()


async def verify_hmac_signature(request: Request) -> bytes:
    """FastAPI dependency: validates the HMAC signature, timestamp
    freshness, and nonce uniqueness, then returns the raw (already-read)
    body bytes for the route to parse. Raises 401 on any failure, with a
    single generic message regardless of which check failed."""
    state: AppState = request.app.state.cynify
    timestamp = request.headers.get("X-Cynify-Timestamp")
    nonce = request.headers.get("X-Cynify-Nonce")
    signature = request.headers.get("X-Cynify-Signature")
    body = await request.body()

    auth_failed = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="authentication failed")

    if not timestamp or not nonce or not signature:
        raise auth_failed
    try:
        ts_value = float(timestamp)
    except ValueError:
        raise auth_failed
    if abs(time.time() - ts_value) > REPLAY_WINDOW_SECONDS:
        raise auth_failed

    signing_input = f"{timestamp}.{nonce}.".encode("utf-8") + body
    expected_signature = hmac.new(state.hmac_secret, signing_input, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_signature, signature):
        raise auth_failed

    if not state.nonce_store.check_and_record(nonce):
        raise auth_failed

    return body


class ReportJobRequest(BaseModel):
    org_id: str = Field(min_length=1, max_length=64)
    assessment_id: str = Field(min_length=1, max_length=64)
    report_id: str = Field(min_length=1, max_length=64)
    locale: str
    idempotency_key: str = Field(min_length=1, max_length=200)

    def _check_locale(self) -> None:
        if self.locale not in SUPPORTED_LOCALES:
            raise ValueError(f"unsupported locale '{self.locale}'")


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@app.post("/internal/report-jobs", status_code=status.HTTP_202_ACCEPTED)
async def submit_report_job(request: Request, body: bytes = Depends(verify_hmac_signature)) -> dict:
    import json

    from datetime import datetime, timezone

    from cynify_engine.models import ReportJob

    try:
        payload = ReportJobRequest.model_validate(json.loads(body))
        payload._check_locale()
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid request body") from exc

    state: AppState = request.app.state.cynify
    now = datetime.now(timezone.utc)
    job = ReportJob(
        job_id=f"job_{payload.idempotency_key}",
        org_id=payload.org_id,
        assessment_id=payload.assessment_id,
        report_id=payload.report_id,
        report_type=ReportType.AI_USAGE_RISK_AUDIT,
        locale=payload.locale,
        idempotency_key=payload.idempotency_key,
        status=ReportJobStatus.QUEUED,
        correlation_id=new_correlation_id(),
        created_at=now,
        updated_at=now,
    )

    claimed_job, is_new = state.job_store.claim(job)
    if is_new:
        state.job_queue.enqueue(claimed_job)
        log_event(
            logger, logging.INFO, "job_enqueued",
            correlation_id=claimed_job.correlation_id, org_id=claimed_job.org_id, job_id=claimed_job.job_id,
        )
    else:
        log_event(
            logger, logging.INFO, "job_submission_deduplicated",
            correlation_id=claimed_job.correlation_id, org_id=claimed_job.org_id, job_id=claimed_job.job_id,
        )

    return {"job_id": claimed_job.job_id, "status": claimed_job.status.value}


@app.get("/internal/report-jobs/{job_id}")
async def get_report_job(job_id: str, request: Request, body: bytes = Depends(verify_hmac_signature)) -> dict:
    state: AppState = request.app.state.cynify
    job = state.job_store.get(job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="job not found")

    result = {"job_id": job.job_id, "status": job.status.value, "error_code": job.error_code}
    artifact = state.job_store.get_artifact(job_id)
    if artifact is not None:
        result["artifact"] = {
            "storage_path": artifact.storage_path,
            "sha256": artifact.sha256,
            "page_count": artifact.page_count,
            "byte_size": artifact.byte_size,
        }
    return result
