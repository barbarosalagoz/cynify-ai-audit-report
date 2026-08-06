"""Private polling entrypoint for evidence malware scanning."""
from __future__ import annotations

import logging
import signal
import threading

from cynify_engine.telemetry import get_logger, log_event

from .clamd import ClamDClient, ClamDError
from .config import ScannerConfig, ScannerConfigError
from .service import EvidenceScanner
from .supabase_gateway import SupabaseGatewayError, SupabaseScannerGateway


logger = get_logger("cynify_evidence_scanner_main")


def _gateway_factory(config: ScannerConfig):
    def factory() -> SupabaseScannerGateway:
        return SupabaseScannerGateway(
            supabase_url=config.supabase_url,
            service_role_key=config.supabase_service_role_key,
            rpc_timeout_seconds=config.rpc_timeout_seconds,
            download_timeout_seconds=config.download_timeout_seconds,
        )

    return factory


def main() -> None:
    try:
        config = ScannerConfig.from_env()
    except ScannerConfigError as exc:
        raise SystemExit(f"evidence scanner configuration error: {exc}") from exc

    stop_event = threading.Event()

    def request_stop(signum, frame) -> None:
        del signum, frame
        stop_event.set()

    signal.signal(signal.SIGINT, request_stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, request_stop)

    clamd_client = ClamDClient(
        config.clamd_host,
        config.clamd_port,
        timeout_seconds=config.clamd_timeout_seconds,
    )

    scanner_version: str | None = None
    while not stop_event.is_set():
        try:
            clamd_client.ping()
            scanner_version = clamd_client.version()
            break
        except ClamDError:
            log_event(logger, logging.ERROR, "clamd_not_ready")
            stop_event.wait(10.0)

    if scanner_version is None:
        return

    scanner = EvidenceScanner(
        config=config,
        gateway_factory=_gateway_factory(config),
        clamd_client=clamd_client,
        scanner_version=scanner_version,
    )
    log_event(logger, logging.INFO, "evidence_scanner_started")

    while not stop_event.is_set():
        try:
            processed = scanner.run_once()
        except SupabaseGatewayError:
            log_event(logger, logging.ERROR, "evidence_scan_queue_unavailable")
            stop_event.wait(config.poll_interval_seconds)
            continue
        except Exception:
            log_event(logger, logging.ERROR, "evidence_scanner_loop_failed")
            stop_event.wait(config.poll_interval_seconds)
            continue

        if not processed:
            stop_event.wait(config.poll_interval_seconds)

    log_event(logger, logging.INFO, "evidence_scanner_stopped")


if __name__ == "__main__":
    main()
