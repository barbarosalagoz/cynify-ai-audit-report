# 12. Test and Release Plan

## Unit tests

- scoring
- N/A handling
- coverage
- evidence confidence
- exposure rules
- severity
- roadmap phase
- regulatory mapping
- localization
- report model validation

## RLS matrix

For each tenant table test:

- owner
- admin
- auditor
- reviewer
- contributor
- viewer
- unauthenticated
- user in another organization

Operations:

- select
- insert
- update
- delete

Mandatory negative tests:

- org A UUID in org B request
- foreign assessment/response relationship
- foreign Storage path
- report-job update by browser
- audit-event insert by browser
- regulatory mapping update by customer
- role self-elevation
- last owner removal

## Authentication tests

- unverified e-mail
- invalid/expired invitation
- MFA enrollment/challenge
- session revocation
- password reset
- CAPTCHA/rate limits
- sensitive-action re-auth

## File tests

- allowed clean PDF
- renamed executable
- MIME mismatch
- EICAR test file in isolated scanner test
- oversized file
- archive/macro file
- path traversal filename
- duplicate hash
- infected quarantine
- expired signed URL
- cross-org signed URL request

## Web/API tests

- IDOR/BOLA
- mass assignment
- property-level authorization
- injection
- stored/reflected XSS
- CSRF where cookie-based flows exist
- CORS
- security headers
- request size
- pagination abuse
- rate limits
- idempotency
- webhook replay
- SSRF if any fetch feature exists

## LLM tests

- malicious note instruction
- note containing JSON/Markdown fences
- fabricated article
- missing category
- duplicate category
- overlong prose
- empty text block
- thinking-only/max-token response
- provider timeout
- rate limit
- LLM disabled organization
- no evidence content in prompt
- no e-mail/IP/account ID in prompt fixture

## Report tests

- opens successfully
- all three languages
- expected sections
- no missing glyphs
- no clipped tables
- correct score values
- correct deterministic articles
- assessment label
- snapshot/version metadata
- owner/due dates
- SHA-256
- signed URL
- immutable issued report

## Security tooling

CI:

- secret scan
- dependency scan
- SAST
- TypeScript lint/typecheck
- Python lint/typecheck
- SQL migration review
- container scan
- SBOM

Pre-production:

- independent penetration test
- OWASP ASVS Level 2 verification
- selected Level 3 controls
- Supabase Security Advisor review
- manual RLS review
- Lovable deep security scan
- restore test
- incident tabletop

## Release gates

No production release with:

- known cross-tenant access
- missing RLS
- public report/evidence bucket
- secret in browser
- unscanned uploads
- unbounded report generation
- model-selected legal articles
- unconditional diagnostic dumps
- unpinned dependencies
- failed backup restore
