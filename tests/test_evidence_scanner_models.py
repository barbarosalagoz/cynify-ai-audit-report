from __future__ import annotations

from uuid import uuid4

import pytest

from evidence_scanner.models import InvalidScanJob, ScanJob


def _payload(*, mime_type: str, storage_extension: str) -> dict:
    organization_id = str(uuid4())
    evidence_id = str(uuid4())
    return {
        "job_id": str(uuid4()),
        "lease_token": str(uuid4()),
        "evidence_id": evidence_id,
        "organization_id": organization_id,
        "storage_bucket": "evidence",
        "storage_path": (
            f"{organization_id}/{evidence_id}/"
            f"evidence.{storage_extension}"
        ),
        "original_name": f"policy.{storage_extension}",
        "declared_mime_type": mime_type,
        "expected_size_bytes": 1,
        "attempt": 1,
        "max_attempts": 5,
    }


@pytest.mark.parametrize(
    ("mime_type", "storage_extension"),
    [
        ("application/pdf", "pdf"),
        ("image/png", "png"),
        ("image/jpeg", "jpg"),
        ("text/plain", "txt"),
        ("text/csv", "csv"),
        (
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document",
            "docx",
        ),
        (
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet",
            "xlsx",
        ),
    ],
)
def test_expected_storage_path_uses_database_mime_extension(
    mime_type,
    storage_extension,
):
    job = ScanJob.from_payload(
        _payload(
            mime_type=mime_type,
            storage_extension=storage_extension,
        )
    )

    assert job.storage_path == job.expected_storage_path


def test_expected_storage_path_rejects_wrong_extension_by_comparison():
    job = ScanJob.from_payload(
        _payload(
            mime_type="text/plain",
            storage_extension="pdf",
        )
    )

    assert job.storage_path != job.expected_storage_path
    assert job.expected_storage_path.endswith("/evidence.txt")


def test_claim_payload_rejects_unsupported_declared_mime():
    payload = _payload(
        mime_type="application/x-msdownload",
        storage_extension="exe",
    )

    with pytest.raises(
        InvalidScanJob,
        match="declared_mime_type is unsupported",
    ):
        ScanJob.from_payload(payload)