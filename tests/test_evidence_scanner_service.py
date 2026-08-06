from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from evidence_scanner.clamd import ClamDScanResult
from evidence_scanner.config import ScannerConfig
from evidence_scanner.models import ScanJob
from evidence_scanner.service import EvidenceScanner
from evidence_scanner.supabase_gateway import DownloadedObject


class FakeGateway:
    def __init__(self, job: ScanJob):
        self.job = job
        self.claimed = False
        self.completed = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return None

    def close(self):
        return None

    def claim_next(self, worker_id, lease_seconds):
        if self.claimed:
            return None
        self.claimed = True
        return self.job

    def renew_lease(self, job, lease_seconds):
        return "2099-01-01T00:00:00Z"

    def download_to_file(self, job, target_path, *, max_size_bytes):
        data = b"%PDF-1.7\n%%EOF\n"
        Path(target_path).write_bytes(data)
        import hashlib
        return DownloadedObject(len(data), hashlib.sha256(data).hexdigest())

    def complete(self, job, result):
        self.completed.append(result)
        return {"job_status": "completed"}


class FakeClamD:
    def scan_file(self, path):
        return ClamDScanResult(status="clean")


def _job() -> ScanJob:
    organization_id = str(uuid4())
    evidence_id = str(uuid4())
    data = b"%PDF-1.7\n%%EOF\n"
    return ScanJob.from_payload(
        {
            "job_id": str(uuid4()),
            "lease_token": str(uuid4()),
            "evidence_id": evidence_id,
            "organization_id": organization_id,
            "storage_bucket": "evidence",
            "storage_path": f"{organization_id}/{evidence_id}/evidence.pdf",
            "original_name": "policy.pdf",
            "declared_mime_type": "application/pdf",
            "expected_size_bytes": len(data),
            "attempt": 1,
            "max_attempts": 5,
        }
    )


def test_clean_file_is_completed_clean(tmp_path):
    job = _job()
    gateway = FakeGateway(job)
    config = ScannerConfig(
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="service-role-test-key-123456789",
        worker_id="scanner:1",
        lease_seconds=60,
        heartbeat_seconds=20,
        temp_root=tmp_path / "scanner-temp",
    )
    scanner = EvidenceScanner(
        config=config,
        gateway_factory=lambda: gateway,
        clamd_client=FakeClamD(),
        scanner_version="ClamAV test",
    )

    assert scanner.run_once() is True
    assert gateway.completed[0].outcome == "clean"
    assert gateway.completed[0].detected_mime_type == "application/pdf"
