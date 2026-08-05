"""The production report-generation worker.

This is a private, polling process: it pulls work from a queue it
authenticates *to* (using a least-privileged credential/DB role), and
never exposes an inbound network endpoint of its own. That makes it the
preferred worker-authentication pattern from the spec -- there is no
"generate report" HTTP endpoint here for anything to call, publicly or
otherwise. (The internal HMAC-authenticated endpoint in api/main.py is
the *acceptable* alternative, used only to enqueue work; it never
generates a report inline in the request path.)

`JobQueue` and `SnapshotSource` are abstractions so a real deployment can
back this with a managed queue (SQS/PubSub/a DB-backed outbox table) and a
real assessments database, without changing the worker loop itself. The
in-memory implementations here exist for local development and tests
only -- see main()'s CYNIFY_DEV_MODE gate.
"""
from __future__ import annotations

import logging
import os
import queue as queue_module
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Callable, Optional

from cynify_engine.jobs import JobFailure, JobStore, run_report_job
from cynify_engine.models import AssessmentSnapshot, AssessmentTemplate, RegulatoryMappingSnapshot, ReportJob
from cynify_engine.narrative import NarrativeClient
from cynify_engine.storage import StorageBackend
from cynify_engine.telemetry import get_logger, log_event

logger = get_logger("cynify_worker")


class JobQueue(ABC):
    @abstractmethod
    def poll(self, timeout_seconds: float) -> Optional[ReportJob]:
        """Blocks up to timeout_seconds waiting for one job; returns None
        on timeout. Must not return the same job to two concurrent
        pollers (a real backend does this via visibility timeout /
        SELECT ... FOR UPDATE SKIP LOCKED; JobStore.claim is the second,
        idempotency-key-based line of defense against duplicates)."""


class InMemoryJobQueue(JobQueue):
    """Dev/test only -- a single-process FIFO queue."""

    def __init__(self) -> None:
        self._queue: "queue_module.Queue[ReportJob]" = queue_module.Queue()

    def enqueue(self, job: ReportJob) -> None:
        self._queue.put(job)

    def poll(self, timeout_seconds: float) -> Optional[ReportJob]:
        try:
            return self._queue.get(timeout=timeout_seconds)
        except queue_module.Empty:
            return None


class SnapshotSource(ABC):
    """Resolves a ReportJob's IDs into the trusted objects the pipeline
    needs. A real deployment backs this with the assessments database and
    a trusted template/regulatory-mapping store -- never with data the
    client submits at generation time (see models.py's AssessmentSnapshot
    docstring on why the input snapshot must already be immutable)."""

    @abstractmethod
    def get_template(self, job: ReportJob) -> AssessmentTemplate:
        ...

    @abstractmethod
    def get_assessment(self, job: ReportJob) -> AssessmentSnapshot:
        ...

    @abstractmethod
    def get_regulatory_mapping(self, job: ReportJob) -> RegulatoryMappingSnapshot:
        ...

    @abstractmethod
    def get_branding(self, job: ReportJob) -> dict:
        ...

    @abstractmethod
    def get_config(self, job: ReportJob) -> dict:
        ...


@dataclass
class InMemorySnapshotSource(SnapshotSource):
    """Dev/test only -- serves fixed, pre-registered objects keyed by
    assessment_id."""

    template: AssessmentTemplate
    assessments: dict[str, AssessmentSnapshot]
    regulatory_mappings: dict[str, RegulatoryMappingSnapshot]
    branding: dict
    config: dict

    def get_template(self, job: ReportJob) -> AssessmentTemplate:
        return self.template

    def get_assessment(self, job: ReportJob) -> AssessmentSnapshot:
        return self.assessments[job.assessment_id]

    def get_regulatory_mapping(self, job: ReportJob) -> RegulatoryMappingSnapshot:
        return self.regulatory_mappings[job.assessment_id]

    def get_branding(self, job: ReportJob) -> dict:
        return self.branding

    def get_config(self, job: ReportJob) -> dict:
        return self.config


def run_worker_loop(
    job_queue: JobQueue,
    job_store: JobStore,
    snapshot_source: SnapshotSource,
    storage: StorageBackend,
    narrative_client_factory: Callable[[], NarrativeClient],
    *,
    poll_timeout_seconds: float = 5.0,
    max_iterations: Optional[int] = None,
    stop_event: Optional[threading.Event] = None,
) -> None:
    """The worker's main loop: poll -> claim -> run. `max_iterations` and
    `stop_event` exist purely so tests and graceful-shutdown signal
    handlers can bound/stop the loop; production callers leave both at
    their defaults (unbounded, no external stop signal)."""
    iterations = 0
    while True:
        if stop_event is not None and stop_event.is_set():
            return
        if max_iterations is not None and iterations >= max_iterations:
            return
        iterations += 1

        job = job_queue.poll(poll_timeout_seconds)
        if job is None:
            continue

        claimed_job, is_new = job_store.claim(job)
        if not is_new:
            log_event(
                logger, logging.INFO, "job_skipped_duplicate_idempotency_key",
                correlation_id=claimed_job.correlation_id, org_id=claimed_job.org_id, job_id=claimed_job.job_id,
            )
            continue

        try:
            template = snapshot_source.get_template(claimed_job)
            assessment = snapshot_source.get_assessment(claimed_job)
            regulatory_mapping = snapshot_source.get_regulatory_mapping(claimed_job)
            branding = snapshot_source.get_branding(claimed_job)
            config = snapshot_source.get_config(claimed_job)
            run_report_job(
                claimed_job, template, assessment, regulatory_mapping, branding, config,
                storage, job_store, narrative_client_factory(),
            )
        except JobFailure:
            # Already logged and recorded as FAILED with a safe error_code
            # inside run_report_job; a real deployment would inspect
            # exc.retryable here and re-enqueue with backoff if True.
            continue
        except KeyError:
            # snapshot_source had no record for this job's assessment_id --
            # not retryable (the job references data that doesn't exist).
            job_store.update_status(claimed_job.job_id, claimed_job.status, error_code="unknown_assessment_id")
            log_event(
                logger, logging.ERROR, "job_failed:unknown_assessment_id",
                correlation_id=claimed_job.correlation_id, org_id=claimed_job.org_id, job_id=claimed_job.job_id,
            )
            continue


def main() -> None:
    """Process entrypoint. Only CYNIFY_DEV_MODE=true is wired up here,
    using in-memory queue/store/source and this repo's synthetic fixture
    data -- there is no real message queue or assessments database in
    this environment. A production deployment supplies real JobQueue,
    JobStore, and SnapshotSource implementations and calls
    run_worker_loop() directly; it should not go through this dev-mode
    main()."""
    if os.environ.get("CYNIFY_DEV_MODE", "false").strip().lower() != "true":
        raise SystemExit(
            "worker.main: no production JobQueue/JobStore/SnapshotSource is configured in this "
            "environment. Set CYNIFY_DEV_MODE=true to run against in-memory fixtures for local "
            "development, or wire real backends and call run_worker_loop() directly."
        )

    from cynify_engine.jobs import InMemoryJobStore
    from cynify_engine.narrative import NarrativeConfig
    from cynify_engine.storage import LocalFilesystemStorage

    logger.setLevel(logging.INFO)
    storage = LocalFilesystemStorage(os.environ.get("CYNIFY_STORAGE_ROOT", "/tmp/cynify/storage"))
    job_store = InMemoryJobStore()
    job_queue = InMemoryJobQueue()

    def narrative_client_factory() -> NarrativeClient:
        return NarrativeClient(config=NarrativeConfig())

    log_event(logger, logging.INFO, "worker_started_dev_mode")
    run_worker_loop(job_queue, job_store, _dev_fixture_snapshot_source(), storage, narrative_client_factory)


def _dev_fixture_snapshot_source() -> SnapshotSource:
    raise NotImplementedError(
        "dev-mode fixtures are provided by tests/fixtures, not hardcoded here -- "
        "run the CLI (generate_report.py) for a one-shot local demo instead of the worker loop."
    )


if __name__ == "__main__":
    main()
