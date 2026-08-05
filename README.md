# Cynify AI Governance Report Engine

Turns a completed AI-usage governance assessment into a branded,
client-ready PDF: deterministic weighted scoring (maturity, coverage,
evidence confidence, inherent/regulatory exposure), deterministic
findings and a 90-day action plan, a pre-reviewed regulatory mapping
table, and Claude-written narrative sections (executive summary, category
explanations, action wording) — in English, Turkish, or French.

Production report generation runs through a worker/job pipeline, never a
public unauthenticated endpoint. `generate_report.py` at the repo root is
a **local development CLI only** — it drives the exact same pipeline code
synchronously for local QA and demos.

## Architecture

```
src/
  cynify_engine/          the engine — importable, no I/O side effects beyond what's passed in
    models.py                strict Pydantic domain models (every trust boundary validated here)
    applicability.py         answered / not_assessed / not_applicable / informational classification
    scoring.py                maturity, coverage, evidence confidence, inherent/regulatory exposure
    findings.py                deterministic findings + action plan (risk, phase, owner, due date)
    regulatory.py               resolves a pre-reviewed regulatory mapping snapshot (no LLM involved)
    narrative.py                hardened Anthropic call: prompt security, retries, strict output contract
    charts.py                    matplotlib gauge + bar chart, brand-only coloring
    pdf_builder.py                reportlab PDF assembly, Turkish/French-safe fonts
    storage.py                    storage abstraction + local-filesystem backend, path scheme, hashing
    jobs.py                        orchestrates claim -> snapshot -> narrative -> render -> validate ->
                                    hash -> upload -> ready, with idempotency and safe failure handling
    telemetry.py                    structured logging, correlation IDs, quota tracking
    i18n.py, locales/*.json          static PDF chrome strings (headers, methodology, glossary)
  worker/main.py            production worker: polls a private queue, no inbound endpoint at all
  api/main.py                 internal, HMAC-authenticated job-submission API (enqueue only, never
                               generates inline)
tests/                     pytest suite + tests/fixtures/ (synthetic data only)
generate_report.py         dev-only CLI wrapper around cynify_engine.jobs (not for production use)
```

See each module's docstring for the specific security/correctness
invariant it enforces — most of them (narrative.py, models.py, jobs.py,
storage.py, api/main.py) exist specifically to make some class of failure
structurally impossible rather than merely discouraged; the docstrings
say which one.

## Setup

**Python 3.12+** required (developed and tested against 3.14 locally;
`pyproject.toml` pins `requires-python = ">=3.12"` and the Dockerfile
targets `python:3.12-slim`).

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-lock.txt
pip install -e . --no-deps
```

`requirements-lock.txt` is a full `pip freeze` snapshot of the exact,
tested environment — the `uv.lock` equivalent for a repo with no `uv`
available. Regenerate it with `pip freeze > requirements-lock.txt` from
inside an activated `.venv` after any dependency change.

Set your Anthropic API key for local runs that call the real model:

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
```

## Local dev CLI

```powershell
python generate_report.py --output report.pdf
python generate_report.py --output report_fr.pdf --lang fr
python generate_report.py --scoring-only --lang tr   # no API key or network needed
```

`--scoring-only` runs everything deterministic (template load, scoring,
findings, action plan, regulatory mapping) and prints a summary without
calling Claude or rendering a PDF — the safe way to verify a rubric or
fixture change before spending API credits. Run it for all three
languages before a live run:

```powershell
python generate_report.py --scoring-only --lang en
python generate_report.py --scoring-only --lang tr
python generate_report.py --scoring-only --lang fr
```

### Input files

| File | Purpose |
|---|---|
| `assessment_template.json` | The **trusted** rubric: categories, questions, weights, canonical `en`/`tr`/`fr` category names. Canonical question text lives only here — never accepted from client input (see `models.py`'s `Response` docstring). |
| `assessment.json` | The client's submitted responses: `{category_id, question_id, answer, notes}` only — no question text, by construction. Any question in the template with no matching response is scored conservatively as **not assessed**, never silently dropped or treated as a verified failure. |
| `regulatory_mapping.json` | A pre-resolved, versioned KVKK/EU AI Act/GDPR article mapping, curated and reviewed **outside** this pipeline. Claude never selects or sees article references (see `narrative.py`'s module docstring); an unreviewed control renders "Requires legal review", never a guessed citation. |
| `config.json` | Branding, contact email, model name, risk thresholds — operational config, not content. |

## Production: worker + API, not the CLI

Production report generation is a job, not a request/response call:

1. A caller submits a job to **`api/main.py`**'s `POST /internal/report-jobs`
   — an internal endpoint authenticated by HMAC signature
   (`X-Cynify-Timestamp` / `X-Cynify-Nonce` / `X-Cynify-Signature`, 5-minute
   replay window, constant-time comparison, single-use nonces). The
   endpoint only enqueues; it never calls Claude or renders a PDF in the
   request path. It refuses to start at all without
   `CYNIFY_INTERNAL_HMAC_SECRET` set.
2. **`worker/main.py`** polls its queue and, for each claimed job, calls
   `cynify_engine.jobs.run_report_job()` — the same pipeline the CLI
   calls directly. This polling worker is the *preferred* authentication
   pattern precisely because it has no inbound endpoint of its own to
   secure.
3. `run_report_job` builds an immutable `ReportSnapshot`, generates
   narrative text, renders the PDF in a temp directory, validates it
   (opens, page count > 0, non-empty, render smoke check), hashes it,
   uploads to `<org_id>/<assessment_id>/<report_id>.pdf`, records
   artifact metadata, and marks the job ready — deleting temp files
   whether it succeeds or fails. Every idempotency key claims at most one
   generation, verified under concurrent submission (see
   `tests/test_jobs.py`).

Both `InMemoryJobQueue`/`InMemoryJobStore` (used by the dev CLI and
tests) and a real deployment's queue/database sit behind the same
`JobQueue`/`JobStore`/`SnapshotSource`/`StorageBackend` interfaces — swap
the implementation, not the pipeline.

## Anthropic call hardening (`narrative.py`)

- **Model allowlist** — construction fails closed for any model not in
  `MODEL_ALLOWLIST`.
- **Prompt structure** — four explicitly labeled sections in every
  prompt: `SYSTEM INSTRUCTIONS` / `TRUSTED CONTROL METADATA` /
  `UNTRUSTED CLIENT NOTES` / `REQUIRED OUTPUT SCHEMA`. Client-submitted
  notes are individually delimited (`<<NOTE ...>>...<<END NOTE>>`) and
  the system prompt explicitly instructs the model to treat that section
  as data, never instructions.
- **Narrative contract** — Claude may return *only* an executive summary,
  one explanation per category, and wording per action; `NarrativeOutput`
  forbids any extra field (`score`, `risk`, `phase`, article references),
  so a model that tries to supply one fails strict Pydantic validation,
  not a silent drop.
- **Retry/backoff** — up to 3 attempts with exponential backoff + jitter
  for transient errors, respecting `Retry-After`; non-retryable API
  errors (bad request, auth) fail immediately.
- **Diagnostic dumps are off by default.** `ENABLE_DIAGNOSTIC_DUMPS=true`
  is required to write one at all; in `CYNIFY_ENV=production` it
  additionally requires `DIAGNOSTIC_TICKET_ID`. Dumps redact emails and
  long digit sequences and are purged after their TTL.
- **Never** stores raw model "thinking" content, and every field of the
  parsed response is re-validated (structurally and semantically — every
  `category_id`/`action_id` the model references must match one the
  deterministic pipeline actually produced) before it can reach a PDF.

## Turkish & French character support

The PDF embeds **DejaVu Sans**, with full coverage of Turkish characters
(ğ ü ş ı ö ç) and French accents (é è ç à ê œ …). It's read directly from
your installed `matplotlib` package
(`matplotlib/mpl-data/fonts/ttf/DejaVuSans.ttf`), so there's nothing extra
to download; `pdf_builder.py`'s `_register_fonts()` raises a clear error
if it's missing.

## Testing

```powershell
python -m pytest tests/
```

98 tests across scoring regression, not-applicable/coverage handling,
evidence-confidence, model rejection rules (duplicate/unknown IDs,
oversized input, control characters, structurally-impossible client-side
question-text injection), a standalone prompt-injection fixture
(`tests/fixtures/assessment_prompt_injection.json`), narrative retry/
backoff/diagnostic-dump behavior, deterministic regulatory mapping,
report-snapshot hash consistency, job idempotency (including concurrent
double-submission), temp-file cleanup, storage path-traversal rejection,
PDF validation, Turkish/French glyph rendering, and HMAC API
authentication (replay, tampering, expiry).

`tests/fixtures/` contains only synthetic data — no real client
information.

## Docker

```powershell
docker build -t cynify-report-engine .
docker run --rm -e CYNIFY_INTERNAL_HMAC_SECRET=... -p 8000:8000 \
  --read-only --tmpfs /tmp/cynify:uid=10001,gid=10001 cynify-report-engine
```

Multi-stage, non-root (`uid 10001`), read-only-root-filesystem
compatible — every writable path (temp job workdirs, matplotlib's font
cache, diagnostic dumps) is redirected under `/tmp/cynify`, which the
orchestrator mounts as a writable tmpfs even with `--read-only` set.
Override `CMD` to run the worker instead of the API:
`docker run ... cynify-report-engine python -m worker.main`.

The base image digest in the `Dockerfile` is a placeholder — this
development environment has no Docker or outbound network access to
resolve and verify the real one; see the comment at the top of the
`Dockerfile` for the exact command to pin it before a real build.

## Brand & risk-color system

- **Charts are brand-only.** The gauge is a single cyan (`#38BDF8`) arc on
  a light gray (`#E2E8F0`) track; the category bar chart is uniformly
  cyan. Chart fills never encode risk.
- **Risk semantics live only in chips.** "Risk Level", the inherent/
  regulatory exposure chips, and the action table's "Risk" column render
  as small colored badges: High `#F05D5E`, Medium `#F2A33C`, Low
  `#22C55E`.
