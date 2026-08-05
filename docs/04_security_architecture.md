# 4. Security Architecture

## Security target

Use:

- OWASP ASVS 5.0 Level 2 as the minimum verification baseline
- selected Level 3 controls for privileged administration, evidence files,
  report generation and support access
- OWASP Top 10:2025
- OWASP API Security Top 10
- secure-by-default Supabase RLS
- threat modeling for every major release

A Lovable security scan is helpful but is not a substitute for independent RLS,
API and penetration testing.

## Trust boundaries

1. Browser / Lovable frontend
2. Supabase Auth
3. Postgres/Data API with RLS
4. Supabase Edge Functions
5. Private Storage
6. Python report worker
7. Anthropic API
8. E-mail provider
9. Monitoring/security tooling

No secret crosses into boundary 1.

## Architecture

```text
User browser
    |
    | HTTPS
    v
Lovable React app
    |
    | user JWT / publishable key
    v
Supabase Auth + RLS-protected Data API
    |
    +--> private evidence/report Storage
    |
    +--> Edge Functions (authorization, signed URLs, job requests)
              |
              | HMAC-signed internal request or protected queue
              v
        Python report worker
              |
              +--> Anthropic API (minimized structured data)
              +--> private report bucket
```

## Authentication

- e-mail verification required
- strong password policy if passwords are enabled
- support passwordless login
- MFA mandatory for owner/admin/auditor
- MFA strongly encouraged for all users
- CAPTCHA/bot protection on signup, login recovery and invitation acceptance
- configurable Auth rate limits
- production custom SMTP
- short access tokens and managed refresh
- session revocation
- re-authentication for:
  - ownership transfer
  - role elevation
  - risk acceptance
  - data export
  - organization deletion
  - security-setting change

## Authorization and tenant isolation

- every customer-owned table has `organization_id`
- RLS enabled before table exposure
- no broad `authenticated can select all` policy
- insert/update uses both `USING` and `WITH CHECK`
- object ownership never depends only on a client-provided ID
- role checks use server-side membership records
- service/secret keys never appear in the browser
- support access is break-glass and audited
- report worker validates job, organization and immutable snapshot

Test RLS using two users in two organizations for every table and operation.

## Secrets

Browser-safe:

- Supabase publishable key only, with RLS

Server-only:

- Supabase secret/service role
- Anthropic API key
- internal worker HMAC key
- e-mail provider secret
- malware scanner credentials
- monitoring DSN where sensitive

Rules:

- store in Supabase Edge Function secrets or deployment secret manager
- never in Git
- never in Lovable frontend variables
- rotate after suspected exposure
- separate staging and production secrets
- log secret access where platform permits
- prohibit secret values in error messages

## Data classification

### Public

- marketing copy
- published legal pages
- public template descriptions

### Internal

- generic control guidance
- product configuration

### Confidential

- organization membership
- assessments
- AI inventory
- vendor records
- findings/actions
- generated reports

### Restricted

- evidence documents
- personal data in notes
- security architecture
- incident records
- API secrets

Restricted data must not be passed to the LLM without an explicit, documented
use case and minimization step.

## Data protection

- TLS everywhere
- provider encryption at rest
- database backups
- point-in-time recovery for production
- tenant-scoped deletion/export
- configurable retention
- hard deletion workflow with legal-hold support
- report/evidence SHA-256
- immutable snapshot for issued reports
- short-lived signed download URLs
- optional recipient watermark
- no public buckets

## Evidence file security

Upload flow:

1. Client requests upload authorization.
2. Server checks role, organization, file type and quota.
3. Client uploads to a quarantine path.
4. Server verifies:
   - actual MIME signature
   - size
   - extension consistency
   - hash
5. Malware scan.
6. Optional safe-document conversion.
7. Move to private evidence bucket.
8. Create evidence metadata record.
9. Audit event.

Initial allowlist:

- PDF
- PNG
- JPEG
- DOCX
- XLSX
- TXT/CSV only if needed

Block:

- executables
- scripts
- archives
- macro-enabled Office files
- HTML/SVG unless separately sanitized
- password-protected files unless an approved process exists

Limits:

- per-file size
- per-organization storage
- upload rate
- file count
- decompression ratio

Never render untrusted HTML from uploaded files.

## LLM security and privacy

### Keep deterministic

- scores
- control applicability rules
- article references
- severity
- action phase
- report status
- permissions
- evidence state

### LLM may generate

- executive summary
- plain-language gap explanation
- action wording
- translation/localization drafts

### Prompt-injection controls

- canonical questions come from the database
- client cannot submit replacement question text
- notes are marked untrusted
- notes have length and character limits
- evidence text is not included by default
- model cannot invoke tools or URLs
- output is schema-validated
- article references are inserted after model output
- unsupported factual/legal claims are filtered or flagged for review
- no raw model thinking is stored

### Data minimization

Send only:

- organization display name or pseudonymous label
- assessment date
- control ID
- response
- short redacted note
- deterministic score
- approved findings context

Do not send:

- evidence files
- account IDs
- e-mail addresses
- IP addresses
- internal secrets
- unnecessary names
- full audit logs

Provide an organization setting to disable LLM narrative generation.

## Report worker security

- private service
- non-root container
- read-only root filesystem
- temporary writable directory only
- outbound network restricted to required services
- no public unauthenticated report endpoint
- HMAC or queue-based job authentication
- timestamp and nonce to prevent replay
- idempotency key
- per-org concurrency and cost limits
- strict Pydantic input/output
- hard timeouts
- exponential backoff with jitter
- temporary files deleted after upload
- no request/response dumps by default

## API security

- exact CORS origins
- no wildcard credentials
- per-user/per-org rate limits
- object-level authorization
- property-level allowlists
- request size limits
- pagination limits
- idempotency for expensive operations
- generic client errors and detailed server logs
- no stack traces to browser
- correlation IDs
- webhook HMAC verification
- replay window and nonce
- SSRF allowlist for any future URL-fetch feature

## Frontend security

- no secrets
- no dangerous HTML rendering
- sanitize Markdown
- strict Content Security Policy
- HSTS
- `frame-ancestors 'none'` unless embedding is required
- `X-Content-Type-Options: nosniff`
- restrictive `Referrer-Policy`
- restrictive `Permissions-Policy`
- no third-party scripts without approval and consent
- dependency locking
- SRI where appropriate
- safe external links
- avoid sensitive data in analytics

## Logging

Log:

- auth and role changes
- assessment state changes
- evidence upload/scan/review
- report requests/downloads
- risk acceptance
- security settings
- failed authorization
- support access
- data export/deletion

Do not log:

- raw access tokens
- API keys
- full prompts
- full model responses
- evidence content
- passwords
- sensitive form bodies

Use hashes/truncation for IP and user-agent data where appropriate.

## Backups and recovery

- automated database backups
- production PITR
- private storage backup strategy
- quarterly restore test
- documented RPO/RTO
- backup access restricted
- backup retention aligned with deletion commitments
- incident playbook for accidental deletion and ransomware

## Secure development lifecycle

Every change:

- branch protection
- pull request review
- type check
- lint
- unit/integration tests
- RLS tests
- dependency scan
- secret scan
- SAST
- migration review
- build artifact/container scan

Before production:

- ASVS checklist
- penetration test
- RLS/IDOR assessment
- file-upload assessment
- threat-model review
- restore test
- incident tabletop
