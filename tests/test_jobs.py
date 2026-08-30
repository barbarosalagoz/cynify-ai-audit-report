"""End-to-end job pipeline tests: success path, report-snapshot
consistency/hash, idempotency (including concurrent double-submission),
failure handling, and temp-file cleanup."""
from __future__ import annotations

import threading
from datetime import datetime, timezone

import pytest

from cynify_engine.jobs import InMemoryJobStore, JobFailure, build_report_snapshot, run_report_job, validate_pdf
from cynify_engine.models import ReportJob, ReportJobStatus, ReportType
from cynify_engine.storage import LocalFilesystemStorage
from cynify_engine.telemetry import new_correlation_id, new_idempotency_key


def _make_job(idempotency_key: str, locale: str = "en") -> ReportJob:
    now = datetime.now(timezone.utc)
    return ReportJob(
        job_id=f"job_{idempotency_key}", org_id="org_test", assessment_id="assess_test_001",
        report_id=f"report_{idempotency_key}", report_type=ReportType.AI_USAGE_RISK_AUDIT,
        locale=locale, idempotency_key=idempotency_key, status=ReportJobStatus.QUEUED,
        correlation_id=new_correlation_id(), created_at=now, updated_at=now,
    )


class _AlwaysFailingNarrativeClient:
    def generate(self, snapshot, correlation_id):
        raise RuntimeError("simulated narrative failure")


def test_successful_job_run(small_template, small_assessment, regulatory_mapping, brand, report_config, stub_narrative_client, tmp_path):
    storage = LocalFilesystemStorage(str(tmp_path / "storage"))
    job_store = InMemoryJobStore()
    job, is_new = job_store.claim(_make_job(new_idempotency_key()))
    assert is_new

    artifact = run_report_job(
        job, small_template, small_assessment, regulatory_mapping, brand, report_config,
        storage, job_store, stub_narrative_client,
    )

    assert artifact.storage_path == f"org_test/assess_test_001/{job.report_id}.pdf"
    # 14: +1 for the contents page (see test_pdf_rendering).
    assert artifact.page_count == 14
    assert storage.exists(artifact.storage_path)
    assert job_store.get(job.job_id).status == ReportJobStatus.READY
    assert job_store.get_artifact(job.job_id) is artifact

    # The artifact's recorded hash matches the actual uploaded bytes.
    import hashlib

    assert hashlib.sha256(storage.read(artifact.storage_path)).hexdigest() == artifact.sha256


def test_idempotency_duplicate_submission_not_new(small_template, small_assessment, regulatory_mapping, brand, report_config, tmp_path):
    job_store = InMemoryJobStore()
    key = new_idempotency_key()
    job_a, is_new_a = job_store.claim(_make_job(key))
    job_b, is_new_b = job_store.claim(_make_job(key))
    assert is_new_a is True
    assert is_new_b is False
    assert job_a.job_id == job_b.job_id


def test_idempotency_concurrent_double_submission_only_one_claims(small_template, small_assessment, regulatory_mapping, brand, report_config, tmp_path):
    """Two threads submitting the same idempotency_key 'simultaneously'
    must result in exactly one is_new=True claim."""
    job_store = InMemoryJobStore()
    key = new_idempotency_key()
    results = []
    lock = threading.Lock()

    def submit():
        _, is_new = job_store.claim(_make_job(key))
        with lock:
            results.append(is_new)

    threads = [threading.Thread(target=submit) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert results.count(True) == 1
    assert results.count(False) == 9


def test_failure_path_marks_job_failed_no_partial_artifact(small_template, small_assessment, regulatory_mapping, brand, report_config, tmp_path):
    storage = LocalFilesystemStorage(str(tmp_path / "storage"))
    job_store = InMemoryJobStore()
    job, _ = job_store.claim(_make_job(new_idempotency_key()))

    with pytest.raises(JobFailure) as exc_info:
        run_report_job(
            job, small_template, small_assessment, regulatory_mapping, brand, report_config,
            storage, job_store, _AlwaysFailingNarrativeClient(),
        )

    assert exc_info.value.error_code  # a safe, non-empty error code was assigned
    assert job_store.get(job.job_id).status == ReportJobStatus.FAILED
    assert job_store.get(job.job_id).error_code == exc_info.value.error_code
    assert job_store.get_artifact(job.job_id) is None
    # No stray files were uploaded under this job's storage path.
    assert list((tmp_path / "storage" / "org_test").glob("**/*")) == [] or not (tmp_path / "storage" / "org_test").exists()


def test_temp_directory_cleaned_up_after_run(small_template, small_assessment, regulatory_mapping, brand, report_config, stub_narrative_client, tmp_path, monkeypatch):
    import tempfile

    captured_dirs = []
    real_tempdir = tempfile.TemporaryDirectory

    class _Tracking(real_tempdir):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            captured_dirs.append(self.name)

    monkeypatch.setattr("cynify_engine.jobs.tempfile.TemporaryDirectory", _Tracking)

    storage = LocalFilesystemStorage(str(tmp_path / "storage"))
    job_store = InMemoryJobStore()
    job, _ = job_store.claim(_make_job(new_idempotency_key()))
    run_report_job(
        job, small_template, small_assessment, regulatory_mapping, brand, report_config,
        storage, job_store, stub_narrative_client,
    )

    assert len(captured_dirs) == 1
    from pathlib import Path

    assert not Path(captured_dirs[0]).exists()


def test_report_snapshot_deterministic_hash(small_template, small_assessment, regulatory_mapping, brand):
    snap1 = build_report_snapshot(small_template, small_assessment, regulatory_mapping, brand, "en")
    snap2 = build_report_snapshot(small_template, small_assessment, regulatory_mapping, brand, "en")
    assert snap1.snapshot_hash == snap2.snapshot_hash


def test_report_snapshot_hash_changes_with_different_assessment(small_template, small_assessment, regulatory_mapping, brand):
    from cynify_engine.models import Response

    snap1 = build_report_snapshot(small_template, small_assessment, regulatory_mapping, brand, "en")
    changed_responses = [
        Response(category_id="cat_b", question_id="b_01", answer="yes", notes="") if r.question_id == "b_01" else r
        for r in small_assessment.responses
    ]
    changed = small_assessment.model_copy(update={"responses": changed_responses})
    snap2 = build_report_snapshot(small_template, changed, regulatory_mapping, brand, "en")
    assert snap1.snapshot_hash != snap2.snapshot_hash


def test_report_snapshot_hash_unaffected_by_branding_or_locale_alone(small_template, small_assessment, regulatory_mapping, brand):
    """Locale IS part of the hash (report content differs by locale), but
    cosmetic branding is not -- this test pins that specific boundary."""
    snap_en = build_report_snapshot(small_template, small_assessment, regulatory_mapping, brand, "en")
    other_brand = {**brand, "accent_color": "#ff0000"}
    snap_en_diff_brand = build_report_snapshot(small_template, small_assessment, regulatory_mapping, other_brand, "en")
    assert snap_en.snapshot_hash == snap_en_diff_brand.snapshot_hash

    snap_fr = build_report_snapshot(small_template, small_assessment, regulatory_mapping, brand, "fr")
    assert snap_en.snapshot_hash != snap_fr.snapshot_hash


def test_validate_pdf_rejects_empty_file(tmp_path):
    from cynify_engine.jobs import PdfValidationError

    empty = tmp_path / "empty.pdf"
    empty.write_bytes(b"")
    with pytest.raises(PdfValidationError, match="empty"):
        validate_pdf(str(empty))


def test_validate_pdf_rejects_garbage_file(tmp_path):
    from cynify_engine.jobs import PdfValidationError

    garbage = tmp_path / "garbage.pdf"
    garbage.write_bytes(b"this is not a pdf at all, just plain text bytes")
    with pytest.raises(PdfValidationError):
        validate_pdf(str(garbage))
