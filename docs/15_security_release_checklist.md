# 15. Security Release Checklist

## Repository

- [ ] `.venv` absent
- [ ] client data absent
- [ ] diagnostic dumps absent
- [ ] `.gitignore` present
- [ ] dependencies locked
- [ ] SBOM generated
- [ ] secret scan clean

## Environments

- [ ] separate staging and production
- [ ] separate secrets
- [ ] separate Supabase projects/branches as appropriate
- [ ] production custom SMTP
- [ ] DNS/TLS/HSTS configured

## Auth

- [ ] e-mail verification
- [ ] MFA privileged roles
- [ ] CAPTCHA/bot protection
- [ ] rate limits
- [ ] session revocation
- [ ] sensitive-action re-auth
- [ ] invitation expiry/revocation

## RLS

- [ ] every exposed tenant table has RLS
- [ ] `USING` and `WITH CHECK`
- [ ] two-tenant tests
- [ ] no role self-elevation
- [ ] last owner protected
- [ ] no browser write to reports/jobs/audit logs
- [ ] Storage policies tested

## Files

- [ ] private buckets
- [ ] generated object paths
- [ ] quarantine
- [ ] MIME sniffing
- [ ] malware scan
- [ ] type/size quotas
- [ ] signed URL expiry
- [ ] no executable/macro/archive upload
- [ ] cross-org download test

## LLM

- [ ] server-only key
- [ ] minimized prompt
- [ ] no evidence files
- [ ] notes marked untrusted
- [ ] strict schema
- [ ] legal mapping deterministic
- [ ] model thinking not stored
- [ ] dumps disabled
- [ ] per-org quota
- [ ] timeouts/retries
- [ ] LLM-disabled mode

## Reports

- [ ] immutable snapshot
- [ ] engine/template/regulatory version
- [ ] self-assessed/reviewed label
- [ ] SHA-256
- [ ] private storage
- [ ] download logged
- [ ] no public URL
- [ ] TR/EN/FR visual checks

## Web/API

- [ ] CSP
- [ ] HSTS
- [ ] no sniff
- [ ] referrer policy
- [ ] permissions policy
- [ ] exact CORS
- [ ] request limits
- [ ] rate limits
- [ ] IDOR tests
- [ ] XSS tests
- [ ] webhook replay protection
- [ ] safe errors

## Operations

- [ ] structured redacted logs
- [ ] alerts
- [ ] backup
- [ ] PITR
- [ ] restore test
- [ ] incident response
- [ ] data export/deletion
- [ ] retention jobs
- [ ] support break-glass

## Final gates

- [ ] OWASP ASVS L2 review
- [ ] independent penetration test
- [ ] legal-content review
- [ ] privacy/transfer assessment
- [ ] processor/vendor contracts
- [ ] production approval
