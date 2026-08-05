"""Storage path scheme, hashing, and path-traversal/malicious-filename
rejection tests."""
from __future__ import annotations

import pytest

from cynify_engine.storage import InvalidStoragePathError, LocalFilesystemStorage, sha256_file, storage_path_for


def test_storage_path_scheme():
    assert storage_path_for("org_acme", "assess_001", "report_xyz") == "org_acme/assess_001/report_xyz.pdf"


@pytest.mark.parametrize(
    "org_id,assessment_id,report_id",
    [
        ("../etc", "assess_001", "report_xyz"),
        ("org_acme", "../../etc/passwd", "report_xyz"),
        ("org_acme", "assess_001", "../report_xyz"),
        ("org_acme", "assess_001", "report/xyz"),
        ("org_acme", "assess_001", "report\\xyz"),
        ("", "assess_001", "report_xyz"),
        ("org acme", "assess_001", "report_xyz"),  # space not allowed
        ("org_acme", "assess_001", "report;rm -rf /"),
    ],
)
def test_storage_path_rejects_malicious_ids(org_id, assessment_id, report_id):
    with pytest.raises(InvalidStoragePathError):
        storage_path_for(org_id, assessment_id, report_id)


def test_sha256_file_matches_hashlib(tmp_path):
    import hashlib

    p = tmp_path / "test.txt"
    p.write_bytes(b"hello world")
    assert sha256_file(str(p)) == hashlib.sha256(b"hello world").hexdigest()


def test_local_storage_upload_exists_read_delete(tmp_path):
    root = tmp_path / "storage_root"
    src = tmp_path / "source.pdf"
    src.write_bytes(b"%PDF-1.4 fake content")

    backend = LocalFilesystemStorage(str(root))
    path = storage_path_for("org_acme", "assess_001", "report_xyz")

    assert backend.exists(path) is False
    backend.upload(str(src), path)
    assert backend.exists(path) is True
    assert backend.read(path) == b"%PDF-1.4 fake content"

    backend.delete(path)
    assert backend.exists(path) is False


def test_local_storage_rejects_path_escape(tmp_path):
    root = tmp_path / "storage_root"
    src = tmp_path / "source.pdf"
    src.write_bytes(b"content")
    backend = LocalFilesystemStorage(str(root))
    with pytest.raises(InvalidStoragePathError):
        backend.upload(str(src), "../../escape.pdf")


def test_local_storage_upload_is_atomic_no_partial_file_left_behind(tmp_path, monkeypatch):
    """A failed copy must never leave a '.part' temp file masquerading as
    (or blocking) the final artifact."""
    root = tmp_path / "storage_root"
    backend = LocalFilesystemStorage(str(root))
    path = storage_path_for("org_acme", "assess_001", "report_xyz")

    with pytest.raises(FileNotFoundError):
        backend.upload(str(tmp_path / "does_not_exist.pdf"), path)
    assert backend.exists(path) is False
    assert list((root / "org_acme" / "assess_001").glob("*.part")) == []
