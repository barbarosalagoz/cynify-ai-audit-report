"""Report artifact storage.

The worker never receives or constructs an arbitrary filesystem path (see
jobs.py) -- it only ever has an (org_id, assessment_id, report_id) triple,
already validated by ReportJob/ReportArtifact (models.py), and this module
turns that into a single deterministic storage path:

    <org_id>/<assessment_id>/<report_id>.pdf

`StorageBackend` is an abstraction so a production deployment can swap in
an object-storage backend (S3/GCS/Azure Blob) without touching jobs.py;
`LocalFilesystemStorage` is the implementation used by tests, the dev CLI,
and this repository's own demo runs.
"""
from __future__ import annotations

import hashlib
import re
import shutil
from abc import ABC, abstractmethod
from pathlib import Path

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class InvalidStoragePathError(ValueError):
    """Raised when an org_id/assessment_id/report_id would not produce a
    safe, single-segment path component (path traversal, separators,
    empty string, etc). These IDs ultimately come from job records that
    originate as client-controlled input upstream, so this check is not
    optional even though ReportJob/ReportArtifact already constrain their
    shape -- storage.py must not trust callers to have validated first."""


def _clean_id(value: str, field_name: str) -> str:
    if not _SAFE_ID_RE.match(value):
        raise InvalidStoragePathError(
            f"{field_name}={value!r} is not a safe storage path component "
            "(must be 1-64 chars of [A-Za-z0-9_-])"
        )
    return value


def storage_path_for(org_id: str, assessment_id: str, report_id: str) -> str:
    org_id = _clean_id(org_id, "org_id")
    assessment_id = _clean_id(assessment_id, "assessment_id")
    report_id = _clean_id(report_id, "report_id")
    return f"{org_id}/{assessment_id}/{report_id}.pdf"


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class StorageBackend(ABC):
    @abstractmethod
    def upload(self, local_path: str, storage_path: str) -> None:
        """Copies the file at local_path into the backend under
        storage_path. Must not leave a partial object visible to readers
        on failure (atomic rename or equivalent)."""

    @abstractmethod
    def exists(self, storage_path: str) -> bool:
        ...

    @abstractmethod
    def delete(self, storage_path: str) -> None:
        ...

    @abstractmethod
    def read(self, storage_path: str) -> bytes:
        """Reads back an uploaded artifact's bytes. Production callers
        serve downloads via a signed URL instead; this exists for the dev
        CLI and tests, which need the bytes directly."""


class LocalFilesystemStorage(StorageBackend):
    """Writes under a root directory, using an atomic rename so a reader
    never observes a partially-written file."""

    def __init__(self, root_dir: str):
        self._root = Path(root_dir)
        self._root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, storage_path: str) -> Path:
        target = (self._root / storage_path).resolve()
        if self._root.resolve() not in target.parents and target != self._root.resolve():
            raise InvalidStoragePathError(f"storage_path escapes storage root: {storage_path!r}")
        return target

    def upload(self, local_path: str, storage_path: str) -> None:
        target = self._resolve(storage_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_target = target.with_suffix(target.suffix + ".part")
        shutil.copyfile(local_path, tmp_target)
        tmp_target.replace(target)

    def exists(self, storage_path: str) -> bool:
        return self._resolve(storage_path).is_file()

    def delete(self, storage_path: str) -> None:
        target = self._resolve(storage_path)
        target.unlink(missing_ok=True)

    def read(self, storage_path: str) -> bytes:
        return self._resolve(storage_path).read_bytes()
