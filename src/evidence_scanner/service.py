"""Evidence scan orchestration: claim -> download -> ClamAV -> type check -> complete."""
from __future__ import annotations

import logging
import tempfile
import threading
from pathlib import Path
from typing import Callable

from cynify_engine.telemetry import get_logger, log_event

from .clamd import ClamDClient, ClamDError
from .config import ScannerConfig
from .file_validation import FileValidationError, validate_evidence_file
from .models import ScanCompletion, ScanJob
from .supabase_gateway import SupabaseGatewayError, SupabaseScannerGateway


logger = get_logger("cynify_evidence_scanner")
GatewayFactory = Callable[[], SupabaseScannerGateway]


class _LeaseHeartbeat:
    def __init__(
        self,
        *,
        gateway_factory: GatewayFactory,
        job: ScanJob,
        lease_seconds: int,
        heartbeat_seconds: int,
    ) -> None:
        self.gateway_factory = gateway_factory
        self.job = job
        self.lease_seconds = lease_seconds
        self.heartbeat_seconds = heartbeat_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name=f"evidence-lease-{job.job_id}",
            daemon=True,
        )

    def __enter__(self) -> "_LeaseHeartbeat":
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self._stop.set()
        self._thread.join(timeout=min(5.0, float(self.heartbeat_seconds)))

    def _run(self) -> None:
        if self._stop.wait(self.heartbeat_seconds):
            return
        while not self._stop.is_set():
            try:
                with self.gateway_factory() as gateway:
                    gateway.renew_lease(self.job, self.lease_seconds)
                log_event(
                    logger,
                    logging.DEBUG,
                    "evidence_scan_lease_renewed",
                    correlation_id=self.job.job_id,
                    org_id=self.job.organization_id,
                    job_id=self.job.job_id,
                    evidence_id=self.job.evidence_id,
                )
            except Exception:
                log_event(
                    logger,
                    logging.ERROR,
                    "evidence_scan_lease_renewal_failed",
                    correlation_id=self.job.job_id,
                    org_id=self.job.organization_id,
                    job_id=self.job.job_id,
                    evidence_id=self.job.evidence_id,
                )
                return
            if self._stop.wait(self.heartbeat_seconds):
                return


class EvidenceScanner:
    def __init__(
        self,
        *,
        config: ScannerConfig,
        gateway_factory: GatewayFactory,
        clamd_client: ClamDClient,
        scanner_version: str,
    ) -> None:
        self.config = config
        self.gateway_factory = gateway_factory
        self.clamd_client = clamd_client
        self.scanner_version = scanner_version[:100]

    def run_once(self) -> bool:
        with self.gateway_factory() as gateway:
            job = gateway.claim_next(
                self.config.worker_id,
                self.config.lease_seconds,
            )
            if job is None:
                return False

            log_event(
                logger,
                logging.INFO,
                "evidence_scan_claimed",
                correlation_id=job.job_id,
                org_id=job.organization_id,
                job_id=job.job_id,
                evidence_id=job.evidence_id,
            )

            with _LeaseHeartbeat(
                gateway_factory=self.gateway_factory,
                job=job,
                lease_seconds=self.config.lease_seconds,
                heartbeat_seconds=self.config.heartbeat_seconds,
            ):
                result = self._scan_claimed_job(gateway, job)

            try:
                gateway.complete(job, result)
            except SupabaseGatewayError:
                # Do not attempt an unsafe second completion. The lease will
                # expire and the database queue will make the job claimable
                # again, or dead-letter it after the final attempt.
                log_event(
                    logger,
                    logging.ERROR,
                    "evidence_scan_completion_failed",
                    correlation_id=job.job_id,
                    org_id=job.organization_id,
                    job_id=job.job_id,
                    evidence_id=job.evidence_id,
                )
                return True

            log_event(
                logger,
                logging.INFO,
                f"evidence_scan_completed:{result.outcome}",
                correlation_id=job.job_id,
                org_id=job.organization_id,
                job_id=job.job_id,
                evidence_id=job.evidence_id,
            )
            return True

    def _scan_claimed_job(
        self,
        gateway: SupabaseScannerGateway,
        job: ScanJob,
    ) -> ScanCompletion:
        if job.storage_bucket != "evidence":
            return ScanCompletion(
                outcome="quarantined",
                error_code="unexpected_storage_bucket",
            )
        if job.storage_path != job.expected_storage_path:
            return ScanCompletion(
                outcome="quarantined",
                error_code="unexpected_storage_path",
            )
        if job.expected_size_bytes > self.config.max_file_size_bytes:
            return ScanCompletion(
                outcome="quarantined",
                error_code="file_size_limit_exceeded",
            )

        self.config.temp_root.mkdir(parents=True, exist_ok=True)
        try:
            with tempfile.TemporaryDirectory(
                prefix="scan-",
                dir=self.config.temp_root,
            ) as temp_dir:
                local_path = Path(temp_dir) / "evidence.bin"
                downloaded = gateway.download_to_file(
                    job,
                    local_path,
                    max_size_bytes=self.config.max_file_size_bytes,
                )

                clam_result = self.clamd_client.scan_file(local_path)
                if clam_result.status == "infected":
                    return ScanCompletion(
                        outcome="infected",
                        sha256=downloaded.sha256,
                        scanner_engine="ClamAV",
                        scanner_version=self.scanner_version,
                        malware_signature=clam_result.signature,
                        error_code="malware_detected",
                    )

                try:
                    detected = validate_evidence_file(
                        local_path,
                        original_name=job.original_name,
                        declared_mime_type=job.declared_mime_type,
                    )
                except FileValidationError as exc:
                    return ScanCompletion(
                        outcome="quarantined",
                        detected_mime_type=exc.detected_mime_type,
                        sha256=downloaded.sha256,
                        scanner_engine="ClamAV",
                        scanner_version=self.scanner_version,
                        error_code=exc.code,
                    )

                return ScanCompletion(
                    outcome="clean",
                    detected_mime_type=detected.mime_type,
                    sha256=downloaded.sha256,
                    scanner_engine="ClamAV",
                    scanner_version=self.scanner_version,
                )
        except SupabaseGatewayError as exc:
            permanent_object_error = exc.code in {
                "storage_object_too_large",
                "storage_size_mismatch",
            }
            return ScanCompletion(
                outcome="quarantined" if permanent_object_error else "failed",
                scanner_engine="ClamAV",
                scanner_version=self.scanner_version,
                error_code=exc.code,
            )
        except ClamDError as exc:
            return ScanCompletion(
                outcome="failed",
                scanner_engine="ClamAV",
                scanner_version=self.scanner_version,
                error_code=str(exc)[:100] or "clamd_failed",
            )
        except OSError:
            return ScanCompletion(
                outcome="failed",
                scanner_engine="ClamAV",
                scanner_version=self.scanner_version,
                error_code="scanner_local_io_failed",
            )
        except Exception:
            log_event(
                logger,
                logging.ERROR,
                "evidence_scan_unexpected_exception",
                correlation_id=job.job_id,
                org_id=job.organization_id,
                job_id=job.job_id,
                evidence_id=job.evidence_id,
            )
            return ScanCompletion(
                outcome="failed",
                scanner_engine="ClamAV",
                scanner_version=self.scanner_version,
                error_code="scanner_internal_error",
            )
