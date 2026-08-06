"""Strict scanner-domain models independent from Supabase SDK internals."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID


ScanOutcome = Literal["clean", "infected", "quarantined", "failed"]


_STORAGE_EXTENSION_BY_MIME = {
    "application/pdf": "pdf",
    "image/png": "png",
    "image/jpeg": "jpg",
    "text/plain": "txt",
    "text/csv": "csv",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
}


class InvalidScanJob(ValueError):
    """Raised when the database returns a malformed or unsafe job payload."""


def _uuid_text(value: Any, field_name: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError, AttributeError) as exc:
        raise InvalidScanJob(f"{field_name} is not a UUID") from exc


@dataclass(frozen=True)
class ScanJob:
    job_id: str
    lease_token: str
    evidence_id: str
    organization_id: str
    storage_bucket: str
    storage_path: str
    original_name: str
    declared_mime_type: str
    expected_size_bytes: int
    attempt: int
    max_attempts: int

    @classmethod
    def from_payload(cls, payload: Any) -> "ScanJob":
        if not isinstance(payload, dict):
            raise InvalidScanJob("claim response must be an object")
        try:
            expected_size = int(payload["expected_size_bytes"])
            attempt = int(payload["attempt"])
            max_attempts = int(payload["max_attempts"])
            bucket = str(payload["storage_bucket"])
            path = str(payload["storage_path"])
            original_name = str(payload["original_name"])
            declared_mime = str(payload["declared_mime_type"]).strip().lower()
        except (KeyError, TypeError, ValueError) as exc:
            raise InvalidScanJob("claim response is missing required fields") from exc

        if expected_size < 0:
            raise InvalidScanJob("expected_size_bytes cannot be negative")
        if not 1 <= attempt <= max_attempts <= 10:
            raise InvalidScanJob("attempt counters are invalid")
        if not bucket or len(bucket) > 100:
            raise InvalidScanJob("storage_bucket is invalid")
        if not path or len(path) > 1024 or "\x00" in path:
            raise InvalidScanJob("storage_path is invalid")
        if not original_name or len(original_name) > 255 or "\x00" in original_name:
            raise InvalidScanJob("original_name is invalid")
        if not declared_mime or len(declared_mime) > 255:
            raise InvalidScanJob("declared_mime_type is invalid")
        if declared_mime not in _STORAGE_EXTENSION_BY_MIME:
            raise InvalidScanJob("declared_mime_type is unsupported")

        return cls(
            job_id=_uuid_text(payload.get("job_id"), "job_id"),
            lease_token=_uuid_text(payload.get("lease_token"), "lease_token"),
            evidence_id=_uuid_text(payload.get("evidence_id"), "evidence_id"),
            organization_id=_uuid_text(
                payload.get("organization_id"), "organization_id"
            ),
            storage_bucket=bucket,
            storage_path=path,
            original_name=original_name,
            declared_mime_type=declared_mime,
            expected_size_bytes=expected_size,
            attempt=attempt,
            max_attempts=max_attempts,
        )

    @property
    def expected_storage_path(self) -> str:
        extension = _STORAGE_EXTENSION_BY_MIME[self.declared_mime_type]
        return (
            f"{self.organization_id}/{self.evidence_id}/"
            f"evidence.{extension}"
        )


@dataclass(frozen=True)
class ScanCompletion:
    outcome: ScanOutcome
    detected_mime_type: str | None = None
    sha256: str | None = None
    scanner_engine: str | None = None
    scanner_version: str | None = None
    malware_signature: str | None = None
    error_code: str | None = None
