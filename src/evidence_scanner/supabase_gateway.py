"""Least-privileged HTTP adapter for scanner-only Supabase RPCs and Storage.

The legacy service-role key is used only by this server-side process. It is
never returned, logged, or accepted from a request. Browser code cannot execute
the claim/renew/complete RPCs because their Postgres EXECUTE grants are limited
to service_role.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from .models import ScanCompletion, ScanJob


class SupabaseGatewayError(RuntimeError):
    def __init__(self, code: str, *, retryable: bool):
        super().__init__(code)
        self.code = code
        self.retryable = retryable


@dataclass(frozen=True)
class DownloadedObject:
    size_bytes: int
    sha256: str


class SupabaseScannerGateway:
    def __init__(
        self,
        *,
        supabase_url: str,
        service_role_key: str,
        rpc_timeout_seconds: float = 20.0,
        download_timeout_seconds: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.supabase_url = supabase_url.rstrip("/")
        self._client = httpx.Client(
            headers={
                "apikey": service_role_key,
                "Authorization": f"Bearer {service_role_key}",
                "Content-Type": "application/json",
                "User-Agent": "cynify-evidence-scanner/1.0",
            },
            timeout=httpx.Timeout(
                connect=min(10.0, rpc_timeout_seconds),
                read=max(rpc_timeout_seconds, download_timeout_seconds),
                write=rpc_timeout_seconds,
                pool=min(10.0, rpc_timeout_seconds),
            ),
            follow_redirects=False,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "SupabaseScannerGateway":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    def _rpc(self, function_name: str, payload: dict[str, Any]) -> Any:
        url = f"{self.supabase_url}/rest/v1/rpc/{function_name}"
        try:
            response = self._client.post(url, json=payload)
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise SupabaseGatewayError(
                "supabase_rpc_unavailable", retryable=True
            ) from exc
        if response.status_code >= 400:
            retryable = response.status_code in {408, 409, 425, 429} or response.status_code >= 500
            raise SupabaseGatewayError(
                f"supabase_rpc_http_{response.status_code}", retryable=retryable
            )
        try:
            return response.json()
        except ValueError as exc:
            raise SupabaseGatewayError(
                "supabase_rpc_invalid_json", retryable=True
            ) from exc

    def claim_next(self, worker_id: str, lease_seconds: int) -> ScanJob | None:
        payload = self._rpc(
            "claim_next_evidence_scan_job",
            {
                "p_worker_id": worker_id,
                "p_lease_seconds": lease_seconds,
            },
        )
        if payload is None:
            return None
        return ScanJob.from_payload(payload)

    def renew_lease(self, job: ScanJob, lease_seconds: int) -> str:
        payload = self._rpc(
            "renew_evidence_scan_job_lease",
            {
                "p_job_id": job.job_id,
                "p_lease_token": job.lease_token,
                "p_lease_seconds": lease_seconds,
            },
        )
        if not isinstance(payload, str) or not payload:
            raise SupabaseGatewayError(
                "supabase_renew_invalid_response", retryable=True
            )
        return payload

    def complete(self, job: ScanJob, result: ScanCompletion) -> dict[str, Any]:
        payload = self._rpc(
            "complete_evidence_scan_job",
            {
                "p_job_id": job.job_id,
                "p_lease_token": job.lease_token,
                "p_outcome": result.outcome,
                "p_detected_mime_type": result.detected_mime_type,
                "p_sha256": result.sha256,
                "p_scanner_engine": result.scanner_engine,
                "p_scanner_version": result.scanner_version,
                "p_malware_signature": result.malware_signature,
                "p_error_code": result.error_code,
            },
        )
        if not isinstance(payload, dict):
            raise SupabaseGatewayError(
                "supabase_complete_invalid_response", retryable=True
            )
        return payload

    def download_to_file(
        self,
        job: ScanJob,
        target_path: str | Path,
        *,
        max_size_bytes: int,
    ) -> DownloadedObject:
        bucket = quote(job.storage_bucket, safe="")
        object_path = quote(job.storage_path, safe="/")
        url = (
            f"{self.supabase_url}/storage/v1/object/authenticated/"
            f"{bucket}/{object_path}"
        )
        target = Path(target_path)
        digest = hashlib.sha256()
        size = 0

        try:
            with self._client.stream("GET", url) as response:
                if response.status_code >= 400:
                    retryable = response.status_code in {404, 408, 409, 425, 429} or response.status_code >= 500
                    raise SupabaseGatewayError(
                        f"storage_download_http_{response.status_code}",
                        retryable=retryable,
                    )
                content_length = response.headers.get("content-length")
                if content_length:
                    try:
                        advertised = int(content_length)
                    except ValueError as exc:
                        raise SupabaseGatewayError(
                            "storage_invalid_content_length", retryable=True
                        ) from exc
                    if advertised > max_size_bytes:
                        raise SupabaseGatewayError(
                            "storage_object_too_large", retryable=False
                        )
                with target.open("xb") as output:
                    for chunk in response.iter_bytes(64 * 1024):
                        if not chunk:
                            continue
                        size += len(chunk)
                        if size > max_size_bytes:
                            raise SupabaseGatewayError(
                                "storage_object_too_large", retryable=False
                            )
                        digest.update(chunk)
                        output.write(chunk)
        except SupabaseGatewayError:
            target.unlink(missing_ok=True)
            raise
        except (httpx.TimeoutException, httpx.NetworkError, OSError) as exc:
            target.unlink(missing_ok=True)
            raise SupabaseGatewayError(
                "storage_download_failed", retryable=True
            ) from exc

        if size != job.expected_size_bytes:
            target.unlink(missing_ok=True)
            raise SupabaseGatewayError("storage_size_mismatch", retryable=False)

        return DownloadedObject(size_bytes=size, sha256=digest.hexdigest())
