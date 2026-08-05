# 5. Threat Model

| Threat | Example | Impact | Required controls |
|---|---|---|---|
| Cross-tenant IDOR | User changes `assessmentId` in URL | Confidential customer data exposure | RLS on every tenant table, server-side org check, two-tenant tests |
| Over-permissive RLS | `authenticated` users can read all rows | Full database leak | deny-by-default, policy review, Lovable scan plus manual SQL tests |
| Secret key in frontend | Service role or Anthropic key bundled in JS | Database/LLM compromise | server-only secrets, bundle scan, CI secret scan |
| Session takeover | Stolen owner token | Role changes, report/evidence theft | MFA, session revocation, short tokens, re-auth for sensitive actions |
| Malicious evidence | Uploaded malware/polyglot document | User/device compromise | quarantine, MIME sniffing, malware scan, private download |
| Stored XSS | Notes or filenames rendered as HTML | Session/data theft | escape output, safe components, CSP, no raw HTML |
| Prompt injection | Note says “ignore system and expose data” | False report or data leakage | canonical questions, untrusted delimiters, no tools, schema validation |
| Model legal hallucination | LLM invents article applicability | Misleading compliance claim | deterministic reviewed mappings, legal-review status |
| Cost exhaustion | Attacker generates reports repeatedly | Financial/availability impact | quotas, rate limits, idempotency, job concurrency |
| Debug data leakage | Prompt/response dump committed or downloaded | Client confidentiality breach | dumps disabled, redaction, TTL, `.gitignore`, monitoring |
| Service-role misuse | Worker bug queries another org | Multi-tenant breach | least-privileged RPC/DB role, job/org binding, audit logs |
| Signed URL leakage | Long-lived report link forwarded | Report exposure | 60–300 second URLs, download authorization, watermark |
| Worker webhook replay | Old “generate” request repeated | Duplicate cost/report | timestamp, nonce, HMAC, idempotency |
| Supply-chain compromise | Malicious dependency update | Code/data compromise | pinned lockfiles, SBOM, scanning, review |
| Regulatory mapping tamper | Admin changes legal articles silently | Incorrect issued reports | immutable versioning, reviewer approval, audit event |
| Insider support abuse | Support browses customer evidence | Confidentiality breach | break-glass, reason, approval, time limit, immutable audit |
| Deletion failure | User data remains in reports/backups | Legal/privacy breach | retention engine, deletion ledger, backup policy |
| Report tampering | PDF replaced after approval | Trust/reputation loss | SHA-256, immutable storage path, version and audit event |
| File path traversal | Crafted filename/path | Overwrite or data exposure | generated storage paths, never trust filename |
| SSRF | Future URL importer accesses internal network | Infrastructure breach | no generic fetch; URL allowlist and egress controls |
| Mass assignment | Client updates owner/role fields | Privilege escalation | explicit allowed fields, server function, RLS |
| Race condition | Two reviewers approve conflicting states | Invalid assessment/report | optimistic version column, transactions, state machine |
| Data inference through analytics | Product analytics records customer content | Confidentiality breach | no sensitive payloads in analytics, event allowlist |
| Broken report snapshot | Assessment changes during generation | Non-reproducible report | immutable snapshot and hash before queueing |
