"""Job orchestration: turns a ReportJob plus its trusted inputs into a
validated, hashed, uploaded PDF artifact.

Pipeline (mirrors the production contract): claim atomically -> build an
immutable ReportSnapshot -> generate narrative text -> render the PDF in a
temp dir -> validate the PDF -> hash it -> upload -> record artifact
metadata -> mark ready -> delete temp files. On any failure the job is
marked failed with a safe, generic error code; nothing that could contain
client-submitted text (notes, client_name, raw exception text) is ever
logged -- only exception class names and IDs (see telemetry.py).

The worker never receives an arbitrary filesystem path or a live, mutable
data query -- only a job_id, which this module resolves to one frozen
ReportSnapshot built once at the start of the run.
"""
from __future__ import annotations

import hashlib
import json
import logging
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pypdf

from .charts import generate_charts
from .findings import derive_action_plan, derive_findings
from .models import (
    ENGINE_VERSION,
    AssessmentSnapshot,
    AssessmentTemplate,
    NarrativeOutput,
    RegulatoryMappingSnapshot,
    ReportArtifact,
    ReportJob,
    ReportJobStatus,
    ReportSnapshot,
    TERMINAL_JOB_STATUSES,
)
from .narrative import NarrativeClient, NarrativeError
from .pdf_builder import build_pdf
from .scoring import score_assessment
from .storage import StorageBackend, sha256_file, storage_path_for
from .telemetry import get_logger, log_event

logger = get_logger(__name__)


class JobFailure(RuntimeError):
    """Wraps any failure that ends a job run, carrying a safe error_code
    (never raw exception text -- see _safe_error_code) and whether the
    underlying cause is worth retrying."""

    def __init__(self, error_code: str, retryable: bool, cause: Optional[BaseException] = None):
        super().__init__(error_code)
        self.error_code = error_code
        self.retryable = retryable
        self.__cause__ = cause


class PdfValidationError(RuntimeError):
    pass


def _safe_error_code(exc: BaseException) -> tuple[str, bool]:
    """Maps an exception to (error_code, retryable). Deliberately returns
    only the exception's class name-derived code, never str(exc) -- a
    Pydantic ValidationError or a narrative failure can otherwise leak
    client-submitted field values into logs/error records."""
    if isinstance(exc, NarrativeError):
        from .narrative import NarrativeValidationError, ModelNotAllowedError, InputTooLargeError

        if isinstance(exc, (NarrativeValidationError, ModelNotAllowedError, InputTooLargeError)):
            return "narrative_validation_failed", False
        return "narrative_call_failed", True
    if isinstance(exc, PdfValidationError):
        return "pdf_validation_failed", False
    if isinstance(exc, OSError):
        return "storage_io_error", True
    if isinstance(exc, ValueError):
        return "invalid_input", False
    return "internal_error", False


# ---------------------------------------------------------------------------
# Snapshot construction
# ---------------------------------------------------------------------------


def _canonical_snapshot_hash(
    template: AssessmentTemplate,
    assessment: AssessmentSnapshot,
    regulatory_mapping: RegulatoryMappingSnapshot,
    locale: str,
) -> str:
    """A content hash of every input that determines the report's
    substance (template + assessment + regulatory mapping + locale), so a
    later dispute over "what data produced this report" can be checked
    without re-running scoring. Deliberately excludes generated_at and
    branding (cosmetic, not substantive)."""
    payload = {
        "template": template.model_dump(mode="json"),
        "assessment": assessment.model_dump(mode="json"),
        "regulatory_mapping": regulatory_mapping.model_dump(mode="json"),
        "locale": locale,
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_report_snapshot(
    template: AssessmentTemplate,
    assessment: AssessmentSnapshot,
    regulatory_mapping: RegulatoryMappingSnapshot,
    branding: dict,
    locale: str,
    thresholds: Optional[dict] = None,
) -> ReportSnapshot:
    """Builds the single immutable bundle the rest of the pipeline renders
    from. Everything here is deterministic given (template, assessment,
    regulatory_mapping, locale) -- no narrative text yet, since that's
    generated separately and validated against this snapshot's IDs."""
    assessment.validate_against_template(template)
    score = score_assessment(template, assessment, regulatory_mapping, thresholds)
    findings = derive_findings(template, assessment)
    actions = derive_action_plan(template, findings, score, assessment.audit_date, thresholds)
    snapshot_hash = _canonical_snapshot_hash(template, assessment, regulatory_mapping, locale)
    return ReportSnapshot(
        snapshot_hash=snapshot_hash,
        engine_version=ENGINE_VERSION,
        template=template,
        assessment=assessment,
        score=score,
        findings=findings,
        actions=actions,
        regulatory_mapping=regulatory_mapping,
        branding=branding,
        locale=locale,
        generated_at=datetime.now(timezone.utc),
        risk_thresholds=thresholds,
    )


# ---------------------------------------------------------------------------
# PDF validation
# ---------------------------------------------------------------------------


def validate_pdf(path: str) -> int:
    """Opens the rendered PDF, confirms it has at least one page and is
    not an empty/truncated file, and runs a render smoke check (accessing
    every page's content stream) so a structurally corrupt file is caught
    before upload rather than after a client downloads it. Returns the
    page count."""
    if Path(path).stat().st_size == 0:
        raise PdfValidationError("rendered PDF is empty (0 bytes)")
    try:
        reader = pypdf.PdfReader(path)
        page_count = len(reader.pages)
        if page_count == 0:
            raise PdfValidationError("rendered PDF has zero pages")
        for page in reader.pages:
            page.extract_text()  # smoke check: forces the content stream to parse
    except PdfValidationError:
        raise
    except Exception as exc:  # noqa: BLE001 -- any parse failure means "not a valid PDF"
        raise PdfValidationError(f"rendered PDF failed to open/parse: {type(exc).__name__}") from exc
    return page_count


# ---------------------------------------------------------------------------
# Job store (persistence abstraction)
# ---------------------------------------------------------------------------


class JobStore(ABC):
    @abstractmethod
    def claim(self, job: ReportJob) -> tuple[ReportJob, bool]:
        """Atomically records `job` if its idempotency_key hasn't been
        seen before, returning (job, True). If the idempotency_key was
        already claimed, returns (existing_job, False) instead -- the
        caller must not generate a second time."""

    @abstractmethod
    def update_status(self, job_id: str, status: ReportJobStatus, error_code: Optional[str] = None) -> None:
        ...

    @abstractmethod
    def get(self, job_id: str) -> Optional[ReportJob]:
        ...

    @abstractmethod
    def save_artifact(self, artifact: ReportArtifact) -> None:
        ...

    @abstractmethod
    def get_artifact(self, job_id: str) -> Optional[ReportArtifact]:
        ...


@dataclass
class InMemoryJobStore(JobStore):
    """Process-local job store for tests and the dev CLI. A production
    deployment backs this interface with a real table using a unique
    constraint on idempotency_key for the atomic claim (e.g. `INSERT ...
    ON CONFLICT DO NOTHING RETURNING *`), behind the same JobStore ABC."""

    def __post_init__(self) -> None:
        import threading

        self._jobs: dict[str, ReportJob] = {}
        self._idempotency_index: dict[str, str] = {}
        self._artifacts: dict[str, ReportArtifact] = {}
        self._lock = threading.Lock()

    def claim(self, job: ReportJob) -> tuple[ReportJob, bool]:
        with self._lock:
            existing_job_id = self._idempotency_index.get(job.idempotency_key)
            if existing_job_id is not None:
                return self._jobs[existing_job_id], False
            self._idempotency_index[job.idempotency_key] = job.job_id
            self._jobs[job.job_id] = job
            return job, True

    def update_status(self, job_id: str, status: ReportJobStatus, error_code: Optional[str] = None) -> None:
        with self._lock:
            job = self._jobs[job_id]
            self._jobs[job_id] = job.model_copy(
                update={"status": status, "error_code": error_code, "updated_at": datetime.now(timezone.utc)}
            )

    def get(self, job_id: str) -> Optional[ReportJob]:
        with self._lock:
            return self._jobs.get(job_id)

    def save_artifact(self, artifact: ReportArtifact) -> None:
        with self._lock:
            self._artifacts[artifact.job_id] = artifact

    def get_artifact(self, job_id: str) -> Optional[ReportArtifact]:
        with self._lock:
            return self._artifacts.get(job_id)


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------


def run_report_job(
    job: ReportJob,
    template: AssessmentTemplate,
    assessment: AssessmentSnapshot,
    regulatory_mapping: RegulatoryMappingSnapshot,
    branding: dict,
    config: dict,
    storage: StorageBackend,
    job_store: JobStore,
    narrative_client: NarrativeClient,
    thresholds: Optional[dict] = None,
) -> ReportArtifact:
    """Runs one job to completion (or raises JobFailure). Callers (the
    worker loop) are expected to have already called job_store.claim(job)
    and skipped this call entirely if claim returned is_new=False."""
    correlation_id = job.correlation_id
    log_event(logger, logging.INFO, "job_started", correlation_id=correlation_id, org_id=job.org_id, job_id=job.job_id)

    try:
        job_store.update_status(job.job_id, ReportJobStatus.GENERATING)

        snapshot = build_report_snapshot(template, assessment, regulatory_mapping, branding, job.locale, thresholds)
        narrative = narrative_client.generate(snapshot, correlation_id)

        with tempfile.TemporaryDirectory(prefix=f"cynify_{job.job_id}_") as tmp_dir:
            chart_paths = generate_charts(
                template, snapshot.score, job.locale, branding, str(Path(tmp_dir) / "charts"), thresholds
            )

            # Two-pass build: the first pass lets us compute a content hash
            # of the report to embed as a human-visible integrity marker on
            # the Report Details page; a PDF cannot contain the hash of its
            # own final bytes, so that displayed value is the hash of the
            # pre-embed draft, not of the file ultimately stored. The
            # ReportArtifact.sha256 recorded below -- the one clients should
            # use to verify their download -- is always computed on the
            # actual final bytes.
            draft_path = str(Path(tmp_dir) / "draft.pdf")
            build_pdf(draft_path, snapshot, narrative, chart_paths, config, report_sha256=None)
            draft_hash = sha256_file(draft_path)

            final_path = str(Path(tmp_dir) / f"{job.report_id}.pdf")
            build_pdf(final_path, snapshot, narrative, chart_paths, config, report_sha256=draft_hash)

            job_store.update_status(job.job_id, ReportJobStatus.VALIDATING)
            page_count = validate_pdf(final_path)
            byte_size = Path(final_path).stat().st_size

            job_store.update_status(job.job_id, ReportJobStatus.UPLOADING)
            final_hash = sha256_file(final_path)
            storage_path = storage_path_for(job.org_id, job.assessment_id, job.report_id)
            storage.upload(final_path, storage_path)

        artifact = ReportArtifact(
            report_id=job.report_id,
            job_id=job.job_id,
            org_id=job.org_id,
            assessment_id=job.assessment_id,
            storage_path=storage_path,
            sha256=final_hash,
            page_count=page_count,
            byte_size=byte_size,
            locale=job.locale,
            engine_version=ENGINE_VERSION,
            generated_at=datetime.now(timezone.utc),
        )
        job_store.save_artifact(artifact)
        job_store.update_status(job.job_id, ReportJobStatus.READY)
        log_event(logger, logging.INFO, "job_ready", correlation_id=correlation_id, org_id=job.org_id, job_id=job.job_id, report_id=job.report_id)
        return artifact

    except Exception as exc:  # noqa: BLE001 -- every failure must land in FAILED with a safe code
        error_code, retryable = _safe_error_code(exc)
        job_store.update_status(job.job_id, ReportJobStatus.FAILED, error_code=error_code)
        log_event(logger, logging.ERROR, f"job_failed:{error_code}", correlation_id=correlation_id, org_id=job.org_id, job_id=job.job_id)
        raise JobFailure(error_code, retryable, cause=exc) from exc
