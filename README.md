# Cynify — AI Usage Risk Audit Report Generator

Turns a completed AI-usage audit questionnaire into a branded, client-ready
PDF: weighted category scoring, a Claude-written executive summary, gap
analysis, and regulatory mapping, a deterministic 90-day roadmap, a
prioritized action plan, and a methodology + glossary appendix — in
English, Turkish, or French.

## Setup

1. **Python 3.11+** required.

2. Create a virtual environment and install dependencies:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Set your Anthropic API key:

   ```powershell
   $env:ANTHROPIC_API_KEY = "sk-ant-..."
   ```

   (Or use `ant auth login` if you have the Anthropic CLI installed — the
   SDK picks that up automatically with no env var needed.)

4. Replace `assets/logo.png` with your real logo (any size; it's scaled to
   ~55mm wide on the cover page). Ship a **white-on-transparent** variant —
   the cover background is dark navy. A placeholder Cynify lockup ships in
   the repo so the generator runs out of the box.

## Usage

```powershell
python generate_report.py --input client_answers.json --config config.json --output report.pdf
```

Optional flags:
- `--lang {en,tr,fr}` — overrides `config.json`'s `language` for this run
  only, so you can generate every language from one config without editing
  it. See **Generate all three languages** below.
- `--weights weights.json` (defaults to the path in `config.json`'s
  `weights_path`, itself defaulting to `weights.json`).
- `--debug` — writes the exact system + user prompt that would be sent to
  Claude into `debug_prompt.txt` and **exits before calling the API or
  building the PDF**. Use this to verify the scored questionnaire payload
  by eye — no API credits spent — before running for real:

  ```powershell
  python generate_report.py --input client_answers.json --config config.json --output report.pdf --debug
  ```

  The CLI also always prints a sanity count ("`N question(s) accounted for
  across M categories`") right before the API call. If that count is 0 —
  or lower than expected — it means the category/question IDs in your
  answers file don't match `weights.json`; the run fails immediately with
  a specific error instead of sending a near-empty prompt and burning an
  API call on a confusing response.

### Generate all three languages

`--lang` beats `config.json`, so one config drives every language:

```powershell
python generate_report.py --input client_answers.json --config config.json --lang en --output report_en.pdf
python generate_report.py --input client_answers.json --config config.json --lang tr --output report_tr.pdf
python generate_report.py --input client_answers.json --config config.json --lang fr --output report_fr.pdf
```

Each run is a full, independent Claude call — the executive summary, gap
analysis, and regulatory mapping are written natively in that language
(not machine-translated from one run to the next), while the static PDF
chrome (headers, table columns, methodology page, glossary) comes from
`locales/{lang}.json`.

## How it works

1. **`client_answers.json`** — the completed questionnaire. Each category
   has a list of `{question_id, question_text, answer, notes}` entries.
   `answer` is `yes` / `no` / `partial` / `text` (free-text, informational
   only — see `weights.json`). Answers stay in whatever language the audit
   was actually conducted in — they're context Claude reads, not text that
   appears verbatim in the PDF, so there's nothing to translate here.

2. **`weights.json`** — the scoring rubric. Each category has a
   `category_weight` (how much it contributes to the overall score), a
   `questions` map of `question_id -> point weight`, and a `name` dict with
   `en`/`tr`/`fr` display names. Edit this file to retune the rubric
   without touching any code.

   Any question defined in `weights.json` with no matching answer in
   `client_answers.json` is flagged **"not assessed"** and scored as 0 for
   that question — it shows up as a (correctly pluralized, per-language)
   note under its category in the PDF rather than silently disappearing.

3. **`src/scoring.py`** computes each category's 0–100 score
   (`Σ(question_weight × answer_value) / Σ(question_weight) × 100`) and an
   overall score as the `category_weight`-weighted average across
   categories. It also derives, deterministically (never asked of the
   model):
   - **Action risk** (`derive_action_risk`) — from the action's category
     score and priority rank, so risk labels are actually differentiated
     instead of the model defaulting everything to "High".
   - **Roadmap phase** (`derive_action_phase`) — from rank and effort, for
     the 90-Day Roadmap (S-effort pulls a phase earlier, L-effort pushes a
     phase later).

4. **`src/claude_client.py`** sends the scored data to Claude
   (`claude-sonnet-4-6` by default — configurable in `config.json`) and asks
   for, as strict JSON: an executive summary (≤250 words), a gap analysis
   per category, a **regulatory mapping** per category (KVKK / EU AI Act /
   GDPR article references), and the top 10 prioritized actions.

   - **Citation safety:** the prompt embeds a hand-curated list of real,
     specific articles from the EU AI Act, KVKK, and GDPR (see
     `REGULATORY_REFERENCE_KNOWLEDGE` in `claude_client.py`) and instructs
     Claude to cite **only** from that list — never invent or guess an
     article number — leaving a cell as "—" when nothing listed applies.
     This list was curated by hand, not verified by counsel; treat it (and
     any report it produces) as a starting point for qualified legal
     review, not a substitute for one.
   - **Language quality:** each of the three system prompts (`en`/`tr`/`fr`)
     is a distinct, natively-written prompt — not a template substitution —
     instructing Claude to write in a natural professional register for
     that language (formal *vous* in French) rather than a literal
     translation. Regulation names stay canonical in every language:
     "EU AI Act" and "KVKK" are never translated; "GDPR" becomes "RGPD"
     only in the French prompt and locale strings.
   - **Retries:** transient failures (rate limits, connection errors, 5xx)
     are retried up to `api.max_retries` times (default 3) with linear
     backoff, then raise a clear error. Non-retryable errors (bad API key,
     bad request) fail immediately instead of wasting three retries on
     something a retry can't fix.
   - **Diagnostics:** every real API call (initial and, if needed, the JSON
     repair round-trip) dumps its exact request and raw response to
     `live_request_dump.json` / `live_response_dump.json` (and
     `repair_request_dump.json` / `repair_response_dump.json`) in the
     working directory — written at the actual call site, before any
     parsing. If Claude's response ever comes back with no text content
     block (e.g. adaptive thinking consumed the whole `api.max_tokens`
     budget before writing the JSON output), the run fails immediately with
     a specific error naming the cause instead of cascading into a
     confusing repair attempt.
   - **JSON safety:** Claude Sonnet 4.6 doesn't support the API's
     `output_config.format` structured-output constraint, so the prompt
     asks for strict JSON directly. The response is stripped of any stray
     markdown fences and parsed; if parsing or schema validation fails, one
     repair round-trip is attempted before the run fails with a clear
     message.

5. **`src/charts.py`** renders two charts with matplotlib, in brand colors
   only (no risk-based chart coloring — see below): a governance-score
   gauge (single cyan arc on a light gray track) and a category bar chart
   (uniform cyan bars).

6. **`src/pdf_builder.py`** assembles the final PDF with reportlab, in this
   order: cover → about/methodology → governance score + category scores →
   executive summary → gap analysis → regulatory mapping → 90-day roadmap →
   prioritized actions → glossary → next steps.

7. **`src/i18n.py`** loads `locales/{en,tr,fr}.json` — every static PDF
   string (headers, table columns, methodology copy, glossary, roadmap
   phase labels) lives there, not hardcoded in Python.

## Brand & risk-color system

- **Charts are brand-only.** The gauge is a single cyan (`#38BDF8`) arc on
  a light gray (`#E2E8F0`) track; the category bar chart is uniformly
  cyan. Chart fills never encode risk — only the score's position/length
  does.
- **Risk semantics live only in chips.** "Risk Level" on the governance
  page and the "Risk" column in the action table render as small colored
  badges: High `#F05D5E`, Medium `#F2A33C`, Low `#22C55E`. These are the
  only places risk color appears.

## Configuration (`config.json`)

| Key | Purpose |
|---|---|
| `language` | `"en"`, `"tr"`, or `"fr"` — controls both the AI-generated content language and the static PDF labels. Overridable per-run with `--lang`. |
| `model` | Anthropic model ID used for the narrative sections. |
| `brand.primary_color` / `brand.accent_color` | Navy `#0b1437` / cyan `#38bdf8` by default. Used across the cover page, charts, and tables. |
| `brand.logo_path` | Path to the logo PNG embedded on the cover page (white-on-transparent, for the dark cover). |
| `risk_thresholds` | Score cutoffs (0-100 scale, higher = better) below which a category/overall score is labeled High or Medium risk. |
| `api.max_retries` / `api.retry_backoff_seconds` | Retry behavior for transient API failures. |
| `api.effort` | Claude `output_config.effort` level (`low`/`medium`/`high`/`xhigh`/`max`). Defaults to `high` for report-quality output. |
| `contact_email` | Single source of truth for the contact address — interpolated into `next_steps` via `{contact_email}` and shown on the closing page. |
| `next_steps` | The closing-page pitch text, per language, with a `{contact_email}` placeholder. |

## Turkish & French character support

The PDF embeds **DejaVu Sans**, which has full coverage of Turkish
characters (ğ ü ş ı ö ç) and French accents (é è ç à ê œ …). The font is
*not* bundled separately in this repo — it's read directly from your
installed `matplotlib` package (`matplotlib/mpl-data/fonts/ttf/DejaVuSans.ttf`),
which ships it as a dependency, so there's nothing extra to download. If
for some reason your matplotlib install doesn't include it,
`src/pdf_builder.py`'s `_register_fonts()` will raise a clear error telling
you where to place a replacement.

## Error handling

- **Missing/unanswered questions** → flagged "not assessed" in scoring and
  noted in the relevant category's section of the PDF, correctly
  pluralized per language (never silently dropped).
- **Claude API failure** → retried up to 3× with backoff, then the CLI
  exits with a clear, actionable error message (never a raw traceback).
- **Malformed or empty response from Claude** → one automatic repair
  attempt (skipped entirely if the response was empty, since there's
  nothing to repair); failing with a clear message pointing at the dumped
  raw response for debugging.
- **Missing/unreadable logo** → the cover page renders without it rather
  than crashing.
- **Invented legal citations** → structurally constrained, not just
  prompted against: the model may only select from a curated reference
  list embedded in the prompt, and is told to leave a cell empty rather
  than guess.

## Project structure

```
generate_report.py       CLI entrypoint (--input/--config/--output/--lang/--debug/--weights)
config.json               language / model / brand / contact / retry / risk settings
weights.json               scoring rubric incl. en/tr/fr category names
client_answers.json        sample questionnaire (45 questions, 6 categories)
requirements.txt
assets/logo.png            white-on-transparent lockup for the navy cover — replace with your own
locales/
  en.json                   English static PDF strings, methodology copy, glossary
  tr.json                   Turkish equivalent
  fr.json                   French equivalent
src/
  scoring.py                 weighted scoring + "not assessed" handling + deterministic risk/phase derivation
  claude_client.py            Anthropic call, retries, safe JSON parsing, regulatory_map schema
  charts.py                   matplotlib gauge + bar chart, brand-only coloring
  pdf_builder.py               reportlab PDF assembly (10-section layout), risk chips, Turkish/French-safe fonts
  i18n.py                      loads locales/{lang}.json
```
