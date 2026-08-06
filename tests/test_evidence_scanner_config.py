from __future__ import annotations

from pathlib import Path

import pytest

from evidence_scanner.config import ScannerConfig, ScannerConfigError


def _base_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "SUPABASE_URL",
        "https://example-project.supabase.co",
    )
    monkeypatch.setenv("CYNIFY_SCANNER_WORKER_ID", "scanner-test-1")
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY_FILE", raising=False)


def test_config_reads_service_role_from_secret_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    _base_environment(monkeypatch)
    secret_path = tmp_path / "service-role"
    secret_path.write_text("eyJ-secret-from-file\n", encoding="utf-8")
    monkeypatch.setenv(
        "SUPABASE_SERVICE_ROLE_KEY_FILE",
        str(secret_path.resolve()),
    )

    config = ScannerConfig.from_env()

    assert config.supabase_service_role_key == "eyJ-secret-from-file"


def test_config_still_accepts_direct_service_role_environment(
    monkeypatch: pytest.MonkeyPatch,
):
    _base_environment(monkeypatch)
    monkeypatch.setenv(
        "SUPABASE_SERVICE_ROLE_KEY",
        "eyJ-direct-secret-value",
    )

    config = ScannerConfig.from_env()

    assert config.supabase_service_role_key == "eyJ-direct-secret-value"


def test_config_rejects_direct_and_file_secret_together(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    _base_environment(monkeypatch)
    secret_path = tmp_path / "service-role"
    secret_path.write_text("eyJ-file-secret", encoding="utf-8")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "eyJ-direct-secret")
    monkeypatch.setenv(
        "SUPABASE_SERVICE_ROLE_KEY_FILE",
        str(secret_path.resolve()),
    )

    with pytest.raises(
        ScannerConfigError,
        match="set only one",
    ):
        ScannerConfig.from_env()


def test_config_rejects_relative_secret_file_path(
    monkeypatch: pytest.MonkeyPatch,
):
    _base_environment(monkeypatch)
    monkeypatch.setenv(
        "SUPABASE_SERVICE_ROLE_KEY_FILE",
        "relative/service-role",
    )

    with pytest.raises(
        ScannerConfigError,
        match="must be an absolute path",
    ):
        ScannerConfig.from_env()


def test_config_rejects_unreadable_secret_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    _base_environment(monkeypatch)
    missing_path = (tmp_path / "missing-secret").resolve()
    monkeypatch.setenv(
        "SUPABASE_SERVICE_ROLE_KEY_FILE",
        str(missing_path),
    )

    with pytest.raises(
        ScannerConfigError,
        match="could not be read",
    ):
        ScannerConfig.from_env()