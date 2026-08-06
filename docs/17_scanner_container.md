# Evidence Scanner Container Stack

## Scope

This stack runs the staging evidence scanner continuously:

1. `scanner` polls the private Supabase scan queue.
2. It downloads the claimed object from the private `evidence` bucket.
3. It validates the canonical path, size, format, and archive structure.
4. It streams the file to `clamd` over the private Compose network.
5. It completes the queue job as `clean`, `infected`, `quarantined`, or
   `failed`.

It does not deploy or modify the frontend, `cynify.io`, or the Lovable
production rollback.

## Images

The scanner uses an immutable Python base digest:

```text
python:3.12-slim@sha256:646fb0bca3dd3ea1bcc6feb72c17ed16eed6e10cffc732fcc1478bd3e7f02d7b
```

ClamAV uses an immutable official image digest:

```text
clamav/clamav:1.5@sha256:d06c1d6a451d616e1dd79b42f44c8c8c291bba9cf4e75ebc4d0e43c1c6dd87bb
```

Review and intentionally update both digests during dependency maintenance.

## Isolation

- No service publishes port `3310` to the host.
- `scanner` and `clamav` communicate only through the named bridge network.
- The scanner runs as UID/GID `10001`, with all Linux capabilities dropped.
- The scanner root filesystem is read-only.
- Temporary evidence bytes exist only under the 32 MiB `tmpfs`.
- `no-new-privileges` is enabled.
- ClamAV signatures persist in the external
  `cynify-clamav-db-local` Docker volume.
- The service-role key is mounted as a file-backed Compose secret under
  `/run/secrets`. The source is stored outside the repository under the
  current Windows user's local application-data directory and protected with
  an ACL limited to that user and `SYSTEM`.
- The secret is not copied into the image or committed to Git.

The bridge network still permits outbound HTTPS. The scanner requires it for
Supabase, and FreshClam requires it for signature updates.

## Start

Run from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File `
  .\scripts\start-scanner-stack.ps1
```

The script requests the legacy JWT `service_role` key through a masked prompt.
Docker Desktop currently rejects an environment-backed Compose secret for this
read-only service, so the script writes the key to an ACL-restricted file
outside the repository and uses the supported file-backed Compose secret
source. It removes the earlier smoke-test container, reuses the existing
ClamAV signature volume, builds the scanner image, and waits for both services.

## Operations

```powershell
docker compose -f compose.scanner.yml ps
docker compose -f compose.scanner.yml logs -f scanner
docker compose -f compose.scanner.yml logs -f clamav
docker compose -f compose.scanner.yml restart scanner
docker compose -f compose.scanner.yml stop
docker compose -f compose.scanner.yml down
```

The external ClamAV database volume is preserved by `down`.

## Security notes

Do not:

- publish ClamAV port `3310`;
- place the service-role key in `compose.scanner.yml`;
- place it in a tracked `.env` file;
- weaken the ACL on the local secret file;
- pass it as a command-line argument;
- use this staging configuration for production without a separate Supabase
  project/secret and an infrastructure review.