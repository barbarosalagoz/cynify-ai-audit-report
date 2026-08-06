"""Environment-only configuration for the private evidence scanner.

No secret is accepted from command-line arguments because command lines are
commonly visible through process inspection and orchestration metadata.
"""
from __future__ import annotations

import os
import re
import socket
from dataclasses import dataclass
from pathlib import Path


class ScannerConfigError(ValueError):
    """Raised when required scanner configuration is missing or unsafe."""


_WORKER_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,120}$")


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ScannerConfigError(f"{name} is required")
    return value


def _required_secret(name: str) -> str:
    """Read a secret from either NAME or an absolute NAME_FILE path."""

    direct_value = os.environ.get(name, "").strip()
    file_name = os.environ.get(f"{name}_FILE", "").strip()

    if direct_value and file_name:
        raise ScannerConfigError(
            f"set only one of {name} or {name}_FILE"
        )

    if file_name:
        secret_path = Path(file_name)
        if not secret_path.is_absolute():
            raise ScannerConfigError(f"{name}_FILE must be an absolute path")
        try:
            direct_value = secret_path.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError) as exc:
            raise ScannerConfigError(
                f"{name}_FILE could not be read"
            ) from exc

    if not direct_value:
        raise ScannerConfigError(
            f"{name} or {name}_FILE is required"
        )

    return direct_value


def _int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ScannerConfigError(f"{name} must be an integer") from exc
    if not minimum <= value <= maximum:
        raise ScannerConfigError(f"{name} must be between {minimum} and {maximum}")
    return value


def _float_env(name: str, default: float, minimum: float, maximum: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ScannerConfigError(f"{name} must be numeric") from exc
    if not minimum <= value <= maximum:
        raise ScannerConfigError(f"{name} must be between {minimum} and {maximum}")
    return value


@dataclass(frozen=True)
class ScannerConfig:
    supabase_url: str
    supabase_service_role_key: str
    worker_id: str
    clamd_host: str = "clamav"
    clamd_port: int = 3310
    poll_interval_seconds: float = 5.0
    lease_seconds: int = 180
    heartbeat_seconds: int = 45
    rpc_timeout_seconds: float = 20.0
    download_timeout_seconds: float = 60.0
    clamd_timeout_seconds: float = 60.0
    max_file_size_bytes: int = 10 * 1024 * 1024
    temp_root: Path = Path("/tmp/cynify/evidence-scanner")

    def __post_init__(self) -> None:
        url = self.supabase_url.rstrip("/")
        object.__setattr__(self, "supabase_url", url)
        if not url.startswith("https://"):
            raise ScannerConfigError("SUPABASE_URL must use https://")
        if len(self.supabase_service_role_key) < 20:
            raise ScannerConfigError("SUPABASE_SERVICE_ROLE_KEY is unexpectedly short")
        if not _WORKER_ID_RE.fullmatch(self.worker_id):
            raise ScannerConfigError(
                "CYNIFY_SCANNER_WORKER_ID must be 1-120 characters of "
                "[A-Za-z0-9._:-]"
            )
        if not self.clamd_host or any(ch.isspace() for ch in self.clamd_host):
            raise ScannerConfigError("CLAMD_HOST is invalid")
        if not 1 <= self.clamd_port <= 65535:
            raise ScannerConfigError("CLAMD_PORT is invalid")
        if not 30 <= self.lease_seconds <= 900:
            raise ScannerConfigError("CYNIFY_SCANNER_LEASE_SECONDS must be 30-900")
        if not 5 <= self.heartbeat_seconds < self.lease_seconds / 2:
            raise ScannerConfigError(
                "CYNIFY_SCANNER_HEARTBEAT_SECONDS must be at least 5 and less "
                "than half the lease duration"
            )
        if not 1 <= self.max_file_size_bytes <= 10 * 1024 * 1024:
            raise ScannerConfigError("scanner file-size limit must be 1-10485760 bytes")

    @classmethod
    def from_env(cls) -> "ScannerConfig":
        host = socket.gethostname().split(".", 1)[0] or "scanner"
        default_worker_id = f"{host}:{os.getpid()}"
        temp_root = Path(
            os.environ.get("CYNIFY_SCANNER_TEMP_ROOT", "/tmp/cynify/evidence-scanner")
        )
        return cls(
            supabase_url=_required("SUPABASE_URL"),
            supabase_service_role_key=_required_secret(
                "SUPABASE_SERVICE_ROLE_KEY"
            ),
            worker_id=os.environ.get(
                "CYNIFY_SCANNER_WORKER_ID", default_worker_id
            ).strip(),
            clamd_host=os.environ.get("CLAMD_HOST", "clamav").strip(),
            clamd_port=_int_env("CLAMD_PORT", 3310, 1, 65535),
            poll_interval_seconds=_float_env(
                "CYNIFY_SCANNER_POLL_SECONDS", 5.0, 0.5, 60.0
            ),
            lease_seconds=_int_env(
                "CYNIFY_SCANNER_LEASE_SECONDS", 180, 30, 900
            ),
            heartbeat_seconds=_int_env(
                "CYNIFY_SCANNER_HEARTBEAT_SECONDS", 45, 5, 449
            ),
            rpc_timeout_seconds=_float_env(
                "CYNIFY_SCANNER_RPC_TIMEOUT_SECONDS", 20.0, 1.0, 120.0
            ),
            download_timeout_seconds=_float_env(
                "CYNIFY_SCANNER_DOWNLOAD_TIMEOUT_SECONDS", 60.0, 5.0, 300.0
            ),
            clamd_timeout_seconds=_float_env(
                "CLAMD_TIMEOUT_SECONDS", 60.0, 5.0, 300.0
            ),
            max_file_size_bytes=_int_env(
                "CYNIFY_SCANNER_MAX_FILE_BYTES",
                10 * 1024 * 1024,
                1,
                10 * 1024 * 1024,
            ),
            temp_root=temp_root,
        )
