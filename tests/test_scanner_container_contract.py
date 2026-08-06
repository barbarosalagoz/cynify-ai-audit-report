from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_compose_uses_file_backed_runtime_secret():
    compose = (ROOT / "compose.scanner.yml").read_text(encoding="utf-8")

    assert 'file: "${CYNIFY_SUPABASE_SECRET_FILE}"' in compose
    assert "environment: SUPABASE_SERVICE_ROLE_KEY" not in compose
    assert (
        "SUPABASE_SERVICE_ROLE_KEY_FILE: "
        "/run/secrets/supabase_service_role_key"
    ) in compose


def test_compose_keeps_scanner_read_only_and_clamav_unpublished():
    compose = (ROOT / "compose.scanner.yml").read_text(encoding="utf-8")

    assert "read_only: true" in compose
    assert "no-new-privileges:true" in compose
    assert 'CLAMD_HOST: clamav' in compose
    assert '127.0.0.1:3310' not in compose