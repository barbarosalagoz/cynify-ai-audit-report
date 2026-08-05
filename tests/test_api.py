"""api/main.py HMAC authentication tests: valid/invalid signatures,
replay protection, timestamp freshness, and idempotent enqueue."""
from __future__ import annotations

import hashlib
import hmac
import importlib
import json
import os
import sys
import time
from pathlib import Path

import pytest

SRC_DIR = Path(__file__).resolve().parent.parent / "src"


@pytest.fixture
def api_client(monkeypatch):
    monkeypatch.setenv("CYNIFY_INTERNAL_HMAC_SECRET", "test-secret-do-not-use-in-prod")
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    # Force a fresh module import so app.state.cynify picks up the env var
    # set above, even if a prior test already imported api.main.
    sys.modules.pop("api.main", None)
    api_main = importlib.import_module("api.main")

    from fastapi.testclient import TestClient

    return TestClient(api_main.app)


def _sign(secret: bytes, body: bytes, timestamp: str, nonce: str) -> str:
    signing_input = f"{timestamp}.{nonce}.".encode("utf-8") + body
    return hmac.new(secret, signing_input, hashlib.sha256).hexdigest()


def _headers(body: bytes, nonce: str, timestamp: str | None = None) -> dict:
    secret = os.environ["CYNIFY_INTERNAL_HMAC_SECRET"].encode()
    ts = timestamp or str(time.time())
    return {
        "X-Cynify-Timestamp": ts,
        "X-Cynify-Nonce": nonce,
        "X-Cynify-Signature": _sign(secret, body, ts, nonce),
    }


def _job_body(idempotency_key: str) -> bytes:
    return json.dumps(
        {"org_id": "org_test", "assessment_id": "assess_001", "report_id": "report_001", "locale": "en", "idempotency_key": idempotency_key}
    ).encode()


def test_healthz_is_unauthenticated(api_client):
    r = api_client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_missing_auth_headers_rejected(api_client):
    r = api_client.post("/internal/report-jobs", content=_job_body("k1"))
    assert r.status_code == 401


def test_valid_signature_accepted_and_enqueued(api_client):
    body = _job_body("k2")
    r = api_client.post("/internal/report-jobs", content=body, headers=_headers(body, "n2"))
    assert r.status_code == 202
    assert r.json()["status"] == "queued"


def test_exact_replay_rejected(api_client):
    body = _job_body("k3")
    headers = _headers(body, "n3")
    r1 = api_client.post("/internal/report-jobs", content=body, headers=headers)
    assert r1.status_code == 202
    r2 = api_client.post("/internal/report-jobs", content=body, headers=headers)
    assert r2.status_code == 401


def test_same_idempotency_key_fresh_nonce_deduplicated(api_client):
    body = _job_body("k4")
    r1 = api_client.post("/internal/report-jobs", content=body, headers=_headers(body, "n4a"))
    r2 = api_client.post("/internal/report-jobs", content=body, headers=_headers(body, "n4b"))
    assert r1.status_code == 202 and r2.status_code == 202
    assert r1.json()["job_id"] == r2.json()["job_id"]


def test_tampered_body_rejected(api_client):
    body = _job_body("k5")
    headers = _headers(body, "n5")  # signature computed for the ORIGINAL body
    tampered = body.replace(b"assess_001", b"assess_002")
    r = api_client.post("/internal/report-jobs", content=tampered, headers=headers)
    assert r.status_code == 401


def test_expired_timestamp_rejected(api_client):
    body = _job_body("k6")
    old_ts = str(time.time() - 600)
    r = api_client.post("/internal/report-jobs", content=body, headers=_headers(body, "n6", timestamp=old_ts))
    assert r.status_code == 401


def test_future_timestamp_rejected(api_client):
    body = _job_body("k7")
    future_ts = str(time.time() + 600)
    r = api_client.post("/internal/report-jobs", content=body, headers=_headers(body, "n7", timestamp=future_ts))
    assert r.status_code == 401


def test_job_status_lookup_requires_auth(api_client):
    body = _job_body("k8")
    r = api_client.post("/internal/report-jobs", content=body, headers=_headers(body, "n8"))
    job_id = r.json()["job_id"]

    unauth = api_client.get(f"/internal/report-jobs/{job_id}")
    assert unauth.status_code == 401

    status_body = b""
    auth = api_client.get(f"/internal/report-jobs/{job_id}", headers=_headers(status_body, "n8-status"))
    assert auth.status_code == 200
    assert auth.json()["job_id"] == job_id


def test_app_refuses_to_start_without_hmac_secret(monkeypatch):
    monkeypatch.delenv("CYNIFY_INTERNAL_HMAC_SECRET", raising=False)
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    sys.modules.pop("api.main", None)
    with pytest.raises(RuntimeError, match="CYNIFY_INTERNAL_HMAC_SECRET"):
        importlib.import_module("api.main")
