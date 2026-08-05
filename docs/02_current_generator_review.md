# 2. Current Generator and Report Review

## What is already strong

The uploaded project has a useful production foundation:

- deterministic weighted scoring
- deterministic roadmap phase and action-risk post-processing
- English, Turkish and French locale files
- robust extraction of text blocks after Claude thinking blocks
- JSON repair flow
- XML escaping before ReportLab rendering
- temporary chart directory cleanup
- polished 14-page report
- readable governance gauge and category chart
- regulatory mapping table
- 90-day roadmap
- prioritized action table
- explicit disclaimer that the assessment is self-reported and not legal advice

The sample report is visually credible. Its strongest pages are:

- governance score dashboard
- regulatory mapping
- 90-day roadmap
- prioritized action plan

## Critical issues before turning it into a web app

### Critical 1 — Diagnostic dumps are written on every real API call

The current code writes:

- `live_request_dump.json`
- `live_response_dump.json`
- `repair_request_dump.json`
- `repair_response_dump.json`

The uploaded archive contains those files. Request dumps contain the complete
system prompt and scored questionnaire. Response dumps may contain full model
thinking and generated content.

Required change:

- default `ENABLE_DIAGNOSTIC_DUMPS=false`
- never write dumps in production by default
- never commit them
- if support enables diagnostics:
  - require an incident/ticket ID
  - redact names, notes, e-mail addresses and IDs
  - write to encrypted ephemeral storage
  - enforce a short TTL
  - audit every access
  - never include API keys or authorization headers

### Critical 2 — The archive includes `.venv`

The RAR contains a Windows virtual environment and installed packages. This:

- dramatically increases archive size
- is operating-system specific
- makes dependency provenance unclear
- can accidentally distribute compromised or stale binaries
- should never be committed or shipped

Required change:

- delete `.venv`
- create a virtual environment during setup/CI
- pin dependencies in a lock file
- create an SBOM in CI
- scan dependencies and container images

### Critical 3 — There is no `.gitignore`

The repository has no project-level `.gitignore`. Client answers, generated
reports, API dumps and local environments can be committed accidentally.

A secure repository must ignore at minimum:

- `.venv/`
- `.env*`
- `*_request_dump.json`
- `*_response_dump.json`
- `debug_prompt.txt`
- client input/output folders
- generated PDFs
- Python caches
- IDE files
- temporary charts

### Critical 4 — Legal article mapping is selected by the LLM

The prompt restricts the model to a curated list, but application validation
does not independently verify whether:

- an article is valid
- the article belongs to the correct regulation
- the article is applicable to the facts
- every category is represented exactly once
- duplicate categories or article references exist

This is not safe for a customer-facing compliance product.

Required change:

- store legal sources and mappings in a versioned database
- have counsel review mappings
- calculate article references deterministically from control IDs and
  applicability conditions
- let the model explain an already-selected mapping, not select it

## Material legal-content corrections visible in the sample report

These items should be corrected before the report is sold as a compliance
deliverable:

1. **Cross-border transfer mapping**  
   The report associates unverified data residency with GDPR Article 5 and
   KVKK Article 12. The dedicated transfer regimes are GDPR Chapter V and
   KVKK Article 9.

2. **KVKK Article 7**  
   The report uses Article 7 as if it were a general anonymization or
   pseudonymization control. Article 7 concerns deletion, destruction or
   anonymization when processing grounds cease. Data minimization and
   security controls require a more careful mapping.

3. **DPA statements under KVKK**  
   A GDPR Article 28 processor agreement can be mandatory where the supplier
   is a processor. The report presents missing DPAs as a direct KVKK Article 5
   violation without first determining roles, processing conditions and the
   actual contractual/data-flow facts.

4. **EU AI Act high-risk articles**  
   Articles 9, 10, 13, 14 and 26 are tied to high-risk-system obligations.
   They should not be asserted against every ordinary AI tool before role,
   scope and classification are established.

5. **“Direct violation” language**  
   The generator should use:
   - “potential gap”
   - “may be applicable”
   - “requires legal review”
   - “subject to role and data-flow confirmation”

   It should reserve “violation” for reviewed, evidenced conclusions.

## High-risk engineering gaps

### Prompt injection

User-controlled `notes` and `question_text` are inserted into the same model
message. A malicious note can attempt to alter instructions.

Required change:

- question text must come from the canonical server-side template, not the
  client submission
- label notes as untrusted data
- cap lengths and strip control characters
- never pass uploaded evidence content directly
- validate output independently
- keep scoring and legal mapping outside the model

### Input validation

Current JSON loading lacks strict schema and size validation.

Add:

- Pydantic models
- maximum categories/questions
- maximum note lengths
- allowed answer enum
- duplicate ID rejection
- unknown category/question rejection
- required metadata validation
- UTF-8/control-character handling
- total request size limit

### Output validation

Current validation does not enforce:

- exactly one gap record per category
- exactly one regulatory record per category
- exactly ten actions
- ranks 1–10 exactly once
- unique category IDs in category sections
- text length caps
- legal reference allowlists

### External model data handling

The current project sends complete answer notes to Anthropic. Before production:

- disclose this in contracts/privacy information
- perform the required transfer/vendor assessment
- minimize and redact inputs
- do not send evidence files by default
- support an organization-level “LLM narrative disabled” mode
- use zero-data-retention arrangements if contractually available and suitable
- store only necessary result data

### Cost and abuse controls

A web app needs:

- organization quotas
- per-user and per-org rate limits
- report idempotency
- job deduplication
- maximum prompt/token budget
- concurrent-job limits
- budget alerts
- circuit breaker
- retry with exponential backoff and jitter

## Scoring model limitations

The current score is useful as a readiness indicator, but:

- unanswered is scored the same as failed
- N/A does not exist
- evidence quality does not affect the result
- applicability is not system-specific
- all controls are organization-wide
- action risk is partly derived from rank, which may not equal inherent risk

Recommended model:

- maturity
- coverage
- evidence confidence
- inherent exposure
- residual exposure

Keep the existing score for continuity, but label it **Governance Maturity**.

## Report improvements

Suggested report title:

**AI Governance Readiness Assessment**

Add:

- assessment type: self-assessed / evidence-reviewed / independently verified
- scope and excluded systems
- assessment template and version
- scoring-engine version
- regulatory snapshot date/version
- evidence confidence
- coverage
- reviewer and approval state
- report SHA-256
- findings by severity
- action owner and due date
- comparison with previous assessment
- clear “requires legal review” markers

The current roadmap page is visually sparse. Convert it into a table with:

- owner
- due date
- dependency
- required evidence
- status

## Repository cleanup before any further work

Delete from the shared/committed project:

- `.venv/`
- all request/response dumps
- debug prompt files
- customer reports
- real client answer files
- Python cache folders

Keep a synthetic fixture only.
