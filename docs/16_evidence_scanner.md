# Evidence scanner worker

This package is a separate, private polling process. It does not add a public
HTTP endpoint and does not change the report-generation worker.

## Trust boundary

- The browser can reserve/upload evidence but cannot claim or complete scan jobs.
- `SUPABASE_SERVICE_ROLE_KEY` exists only in the scanner runtime.
- The worker accepts only the bucket/path returned by the database claim RPC and
  verifies the canonical MIME-derived path, such as
  `organization_id/evidence_id/evidence.txt` or `evidence.pdf`.
- Files stay private and unavailable to ordinary users until the database status
  is `clean`.
- ClamAV TCP port 3310 must stay on a private container/network boundary. clamd
  does not provide application-layer authentication.
- Logs contain identifiers and status events only; file contents, filenames,
  notes, API keys, and malware payloads are never logged.

## Processing sequence

1. Claim one lease-bound database job.
2. Download the private Storage object with the server-only service-role key.
3. Enforce the 10 MiB limit and the exact metadata size.
4. Compute SHA-256 while streaming to a temporary file.
5. Send the file to clamd using `INSTREAM`.
6. For clean ClamAV results, validate the real format:
   PDF, PNG, JPEG, UTF-8 TXT/CSV, DOCX, or XLSX.
7. Reject MIME mismatches, suspicious double extensions, archive traversal,
   macro-enabled OOXML, embedded OOXML objects, executable members, and
   excessive archive expansion.
8. Complete the lease as `clean`, `infected`, `quarantined`, or `failed`.
9. Delete the temporary directory regardless of result.

## Required runtime variables

Copy `scanner.env.example` to a secret-managed runtime configuration. Never
commit the real service-role key.

The current implementation deliberately requires the legacy JWT-form
`SUPABASE_SERVICE_ROLE_KEY`, because it is supported as both the `apikey` and
`Authorization: Bearer` credential for PostgREST and private Storage. Migration
to Supabase's newer secret-key format should be implemented and tested as a
separate change.

## Local tests

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest tests/test_evidence_scanner_validation.py `
  tests/test_evidence_scanner_clamd.py `
  tests/test_evidence_scanner_gateway.py `
  tests/test_evidence_scanner_service.py -q
python -m pytest -q
```

The unit tests use synthetic files, a fake clamd TCP server, and mocked Supabase
HTTP responses. They do not access the live Supabase project.
