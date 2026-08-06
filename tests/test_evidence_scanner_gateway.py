from __future__ import annotations

import hashlib
from uuid import uuid4

import httpx

from evidence_scanner.supabase_gateway import SupabaseScannerGateway


def _claim_payload():
    organization_id = str(uuid4())
    evidence_id = str(uuid4())
    return {
        "job_id": str(uuid4()),
        "lease_token": str(uuid4()),
        "evidence_id": evidence_id,
        "organization_id": organization_id,
        "storage_bucket": "evidence",
        "storage_path": f"{organization_id}/{evidence_id}/evidence.pdf",
        "original_name": "policy.pdf",
        "declared_mime_type": "application/pdf",
        "expected_size_bytes": 3,
        "attempt": 1,
        "max_attempts": 5,
    }


def test_claim_uses_service_role_headers_and_parses_job():
    payload = _claim_payload()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["apikey"] == "service-role-test-key-123456789"
        assert request.headers["authorization"] == "Bearer service-role-test-key-123456789"
        assert request.url.path.endswith("/rpc/claim_next_evidence_scan_job")
        return httpx.Response(200, json=payload)

    gateway = SupabaseScannerGateway(
        supabase_url="https://example.supabase.co",
        service_role_key="service-role-test-key-123456789",
        transport=httpx.MockTransport(handler),
    )
    try:
        job = gateway.claim_next("scanner:1", 120)
    finally:
        gateway.close()

    assert job is not None
    assert job.evidence_id == payload["evidence_id"]


def test_download_streams_to_disk_and_hashes(tmp_path):
    payload = _claim_payload()

    def handler(request: httpx.Request) -> httpx.Response:
        assert "/storage/v1/object/authenticated/evidence/" in str(request.url)
        return httpx.Response(200, content=b"abc")

    gateway = SupabaseScannerGateway(
        supabase_url="https://example.supabase.co",
        service_role_key="service-role-test-key-123456789",
        transport=httpx.MockTransport(handler),
    )
    target = tmp_path / "download.bin"
    try:
        job = __import__("evidence_scanner.models", fromlist=["ScanJob"]).ScanJob.from_payload(payload)
        result = gateway.download_to_file(job, target, max_size_bytes=1024)
    finally:
        gateway.close()

    assert target.read_bytes() == b"abc"
    assert result.sha256 == hashlib.sha256(b"abc").hexdigest()
