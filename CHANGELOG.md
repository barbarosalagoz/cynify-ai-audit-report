# Changelog

Versioned artefacts tracked here:

- **Catalog** — `assessment_template.json` (`template_version`)
- **Regulatory mapping** — `regulatory_mapping.json` (`snapshot_id`)
- **Engine** — `pyproject.toml` / `models.ENGINE_VERSION`

A catalog version bump is a **report-comparability event**: reports generated
under different catalog versions are not directly comparable, because category
weights and the question set may differ. `AssessmentSnapshot.validate_against_template`
enforces that an assessment is only ever scored against the exact
`template_id@template_version` it was captured under.

## 2.2.0 — visual redesign of the report (31 August 2026)

**Rendering only.** The deterministic content layer is untouched: scoring,
findings, regulatory mapping, applicability, horizon and narrative are byte-for
-byte the same code. All 257 tests pass. The only test changes are four
page-count assertions and one palette fixture, both described below.

### Typography

Inter replaces DejaVu Sans and ships **inside the package** at
`src/cynify_engine/fonts/`. The previous face was loaded from
`matplotlib.get_data_path()/fonts/ttf` -- the report's typeface was an accident
of a charting dependency, and would have changed or vanished with a matplotlib
upgrade. Fonts are the official Inter 4.1 static TTFs from the upstream
release, not woff2 conversions. All twelve Turkish codepoints were verified in
the font's cmap and again in rasterised output.

`_upper()` applies Turkish casing rules. `str.upper()` turned "tarihi" into
"TARIHI"; in Turkish the dotted/dotless i is a letter distinction, not an
accent, so the label read as a different word. Now "TARİHİ".

### Charts

The gauge and category chart were matplotlib PNGs at 220 dpi. They are now
drawn as native vector with ReportLab primitives -- sharp in print, and set in
the report's own font and palette instead of matplotlib's. Band boundaries are
notches through the arc. Category bars become small gauges, so one visual
language covers every "score out of 100" in the report.

**matplotlib is removed from the dependency list.** Nothing imports it.

### Layout

- Cover: title anchored to a three-zone rhythm rather than floating mid-page;
  metadata as an aligned label/value block carrying the report id; the AI
  notice as a ruled note. It also no longer truncates -- the previous version
  drew only the first wrapped line, so a longer Turkish notice lost its tail.
- Numbered section openers and a static contents page (names and numbers, no
  page numbers). Built from existing i18n title keys: no new user-visible
  strings.
- Footer names its own section, page number right, report id beneath.
- Tables: row rules instead of a full grid, 7/8pt padding, and mapping column
  widths that follow information density -- the three framework columns held
  half the table to repeat one phrase.
- Corner-bracket motif in exactly two places: the score verdict and section
  numbers.
- Pagination hygiene verified in both locales by per-page text extraction. No
  page in either locale falls below 150 characters of body content.

### Page counts

TR 20 -> 19, EN 21 -> 18. The contents page adds one; the score section
collapsing from two pages to one, and the tighter tables, remove more.

### Declared scoped exception — brand palette

`config.json`'s brand palette moves from `#0b1437` / `#38bdf8` to
**`#0B1B33` / `#38A8E8`**, aligning the report with the site, the LinkedIn
banner and the brand assets. The previous values were Lovable-era Tailwind
defaults, not chosen brand colours. This is one data field rather than pure
rendering, approved and recorded here rather than smuggled in. The test brand
fixture and the chart fallbacks move with it.

### Test changes

- Four page-count assertions 13 -> 14 (`test_pdf_rendering.py`,
  `test_jobs.py`): the contents page is a real extra page, and those counts are
  pinned precisely so a page change cannot pass silently.
- One palette fixture in `conftest.py`, per the exception above.

No scoring, findings, mapping, narrative, horizon or applicability test
changed.

## Version axes

Four numbers appear in every report, and they move on different clocks. Earlier
builds printed them as a flat list plus two further axes (`glossary v…`,
`EU AI Act timeline v…`) that had no source in this codebase, so a client saw
six unrelated numbers. They are now grouped and labelled for what they are:

| Axis | Where it lives | What a change means |
|---|---|---|
| **Cynify engine release** | `pyproject.toml`, `models.ENGINE_VERSION` | Code changed. Git tags track this axis from v2.1.0 onward. |
| **Control catalog** | `assessment_template.json` → `template_version` | The question set or weights changed. Reports across versions are not directly comparable. Labelled "Template" in older reports, which told the reader nothing. |
| **Scoring model** | `models.SCORE_VERSION` | The scoring maths changed. A bump re-bands previously issued reports, so it is never done casually. |
| **Regulatory mapping** | `regulatory_mapping.json` → `snapshot_id` | Citations were added, corrected or re-graded. |

**Tag history note.** `v1.3.0` tracked the *catalog* version. From **v2.1.0**
tags track the *engine release*. The one-off is recorded here rather than
rewritten, since v1.3.0 is already pushed.

**Catalog numbering note.** A sample report published on 10 August 2026
declared catalog `1.4.0`, a lineage that never existed in this repository.
Catalog 1.5.0 therefore jumps past it deliberately: numbering the new catalog
1.3.0 would have moved *backwards* from what clients already hold.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [Unreleased]

### Engine 2.1.0 / Catalog 1.6.0 — 2026-08-30

#### Changed

- **`question_text` is now localized per locale, like `CategoryTemplate.name`.**
  This is a **catalog version bump and therefore a report-comparability event**:
  the question set is unchanged, but the field's shape is, and an assessment
  snapshot pins `template_id@template_version` exactly.

  The Turkish sample report rendered all 68 of its control questions in English,
  under Turkish headings, with Turkish verdicts appended — "Does the organization
  maintain a current inventory of all AI tools in use? — kısmen mevcut". The
  cause was structural rather than a missing translation: `question_text` was a
  bare `str`, so there was nowhere for a translation to live, and no validation
  could see the problem because a string is a string.

  All 59 questions are now translated into Turkish and French. The locale
  contract mirrors category names exactly — every entry in `SUPPORTED_LOCALES`
  is required — rather than introducing a second, weaker rule for questions.
  `QuestionTemplate.text(locale)` is the accessor the PDF builder calls; it
  falls back to English so a locale gap degrades one line rather than failing
  the job, though the validator makes that unreachable for a shipped catalog.

- Three guards on the shipped catalog: every question carries every supported
  locale; no locale merely repeats the English string (copying is the cheapest
  way to satisfy a coverage check while rendering exactly as badly); and
  `text()` returns the requested locale rather than silently falling back.

- **Narrative generation is streamed.** Rendering Turkish failed outright: every
  attempt hit the 45s `HARD_TIMEOUT_SECONDS` and surfaced as
  `narrative_validation_failed`, which named the wrong thing entirely. The
  Turkish narrative takes 57.1s; English finished just under the line, so the
  failure looked locale-specific and was not. The call now streams and assembles
  with `get_final_message()`, and the ceiling moved to 180s as a genuine bound on
  a stuck stream rather than one the happy path runs into.

- Sample reports regenerated from this catalog: English 21pp, Turkish 20pp.

### Engine 2.1.0 / Catalog 1.5.0 — 2026-08-30

#### Added

- **Regulatory Timeline section.** Twelve dated milestones, each carrying a
  `basis` and a named source. CONFIRMED dates render plainly; anything not
  verified to a primary source renders with the same muted, bracketed
  treatment an unestablished citation gets, plus a footnote. Restores a
  section the previously published sample had and this codebase did not.
- **Regulatory Horizon section.** The upcoming obligations that bear on *this*
  client, derived from the catalog's `activates_on` dates and the client's own
  answers. A client with no generative systems is not shown the
  machine-readable marking deadline; a client who left those questions
  unanswered still is, because silence is a gap rather than a disclaimer.
- **Deterministic maturity band** under the gauge, with a legend stating its
  own derivation. Boundaries are read from the configured `risk_thresholds`
  rather than restated, so a band label can never contradict the exposure
  level computed from the same number. Band boundaries are also ticked onto
  the gauge itself.
- Locale-specific narrative quality checks (`LOCALE_QUALITY_PATTERNS`) and
  hardened Turkish prompt guidance. A shipped report contained
  "kontrollerin ve politikaların çok ötesine geçmiş", which reads as praise
  when the finding was that adoption had outrun governance. The check is a
  retryable validation failure, so the model gets another attempt rather than
  the report shipping with an inverted finding.

#### Fixed

- **A factual error in the published sample.** It stated that the Article 57
  Member State regulatory sandbox obligation had been deferred from 2 August
  2026 to 2 August 2027. It had not: the Commission's AI Act Service Desk text
  reads "operational by 2 August 2026", and the Omnibus deferred the Annex III
  and Annex I high-risk regimes instead. Corrected, with the source recorded.
- Timeline milestones are sorted at render time, so an out-of-order
  declaration cannot produce a table showing 2027 below 2030. Caught by its
  own test.
- Category headings: "Why it matters" became "Current state and assessment",
  since the narrative under it describes current state as well as risk;
  "Gaps identified" became "Gaps and partial controls identified", since it
  lists partial controls too. All three locales.

#### Changed

- Version block unified into four labelled axes; the phantom `glossary v…`
  and `EU AI Act timeline v…` axes are gone. See **Version axes** above.
- Report page count 11 → 13 (timeline + horizon).
- Unresolved regulatory mapping cells render muted and bracketed in the PDF,
  matching the public `/evidence` page.
- Table padding, and category headers bound to their first content so a
  heading is never orphaned at a page break.
- The Acme demo fixture covers the current 59-question catalog.

- **Article 50(4) carve-out now requires item-level evidence.** Calibrated from
  a practitioner exchange with EU legal counsel on 30 August 2026. The carve-out
  is assessed as an explicit two-question test: **Q1** — does a documented human
  review process exist (system level); **Q2** — for the specific item, was the
  named editor a person with authority to stop publication (item level).

  Q1 alone no longer evidences anything. A process established at system level,
  including a spot-check of a sample, yields **NEEDS-EVIDENCE** with the finding
  *"control exists, item accountability not evidenced."* From outside, Q2 is not
  observable at all, so a claimed carve-out with a named editor is
  NEEDS-EVIDENCE and never PASS however complete the public editorial policy
  looks.

  Touches `products/article50-quick-check/RUNBOOK.md` Step 5 and §3 of both
  findings-note templates. **The catalog is deliberately unchanged** — this
  raises what we require as evidence, not what `trn_03` means, so it is not a
  report-comparability event and `template_version` does not move.

- **`compliance/editorial-review-log.md`** — new. Our assessment guidance plus
  the client-facing template for the per-item review log, both stating the two
  requirements the evidence turns on: the named editor must hold authority to
  stop publication, and every published item needs its own entry. Gaps revert
  the claim to unevidenced for the items they cover; systemic gaps also
  undermine the Q1 process claim, since a process not followed is not in force.

- **`VERIFICATION_LOG.md` gained a "Practitioner input" section**, deliberately
  outside the graded verification table. Expert readings that calibrate an
  evidence threshold are recorded there and are explicitly *not* a regulatory
  source: they carry no verification grade and never become citations in
  `regulatory_mapping.json`. The CONFIRMED verbatim Article 50(4) text remains
  the sole citation basis for A5, unchanged.

- 12 tests (242 → 254) holding the threshold in place, including a guard that
  the calibration did not leak into the catalog question wording, and one that
  the practitioner-input section keeps saying what it is not.


### Catalog 1.3.0 — 2026-08-30

#### Added

- **Article 50(4) AI generation notice in the Expert Report.** The report's
  narrative sections are model-drafted and delivered to paying clients, and the
  report disclosed nothing about it. Control `trn_03` tests exactly that
  situation, so the report failed a control we sell. Found in the cynify.io
  site audit as finding A-1.

  The notice is authored per locale in `en`/`tr`/`fr` (translate-don't-regenerate)
  and is precise about which half is which: the executive summary, category
  explanations and action wording are AI-drafted; the scores, findings,
  severities, action ranking/phasing/due dates and every article reference are
  computed deterministically and cannot be altered by the model. A vague "this
  report used AI" would have been worse than useless — it would imply the
  findings are model-authored when they structurally are not.

  It **declines** the Article 50(4) editorial-responsibility exemption rather
  than claiming it. Claiming the carve-out needs per-report evidence of human
  review, which the engine cannot assert; an unevidenced carve-out claim is what
  `trn_03` fails a client for.

- **The disclosure appears at the point of exposure, not only in the
  methodology** — the same Article 50(5) timing logic the engine applies to
  clients, applied to the report itself: a marker on the cover, the full notice
  in the methodology section, and a marker on the executive summary where it is
  actually read.

- 16 tests (171 → 187), including end-to-end assertions against extracted PDF
  text in all three locales, and a test that each locale's notice names both
  halves precisely rather than gesturing at "AI".

#### Changed

- Report page count 10 → 11. Pinned deliberately in `test_pdf_rendering.py` and
  `test_jobs.py`: a silent page change usually means a section was dropped or
  duplicated.


### Catalog 1.2.0 — 2026-08-30

#### Changed

- **Citation basis split onto two axes.** `review_status` now records legal
  sign-off only; a new `verification_status` records how the underlying fact
  was established. A reference is displayable on **either** basis, and reports
  render which one applies.

  The 12 Article 50 / Article 5 references added in catalog 1.1.0 were
  previously marked `counsel_reviewed`, which overstated their basis: they were
  checked against primary sources by engineering, not signed off by counsel.
  They are now `review_status: pending_review` +
  `verification_status: primary_source_verified`, each carrying `verified_on`
  and a named `verification_source`. Pre-existing references keep
  `counsel_reviewed` and are unaffected.

  `RegulatoryReference` now refuses a verification claim that lacks a date and
  a named source — our own thesis applied to ourselves.

- Regulatory mapping snapshot `regmap_2026_08_v2` → `regmap_2026_08_v3`.

#### Added

- `ReferenceBasis` on the resolution layer, and a **basis note** rendered under
  the regulatory mapping table in all three locales, stating e.g. *"verified
  against Commission Guidelines C(2026) 5054 final, 20 Jul 2026, 2026-08-30.
  Source-verified, not a legal opinion; consult legal counsel where
  interpretation is required."*
- 12 tests (159 → 171), including an end-to-end assertion against extracted
  PDF text in each locale — a basis that exists only in the data layer does not
  discharge the obligation to state it.

---

### Catalog 1.1.0 — 2026-08-30

#### Added

- **Phase A EU AI Act control catalog (A1–A11).** 6 → 7 categories, 45 → 59
  questions. New `ai_act_transparency` category (weight 20, `trn_01`–`trn_09`)
  covering the Article 50 cluster; A1, A2 and A10 joined `ai_tool_inventory`,
  `policy_governance` and `training_awareness`.
- `QuestionTemplate.access` (`outside_in` | `evidence`) and `.activates_on`,
  with `AssessmentTemplate.questions_by_access()`. The OUTSIDE_IN subset
  (`pol_10`, `trn_01`, `trn_02`, `trn_03`) is the Article 50 Quick Check's
  scope, derived from the catalog rather than duplicated product-side.
- `QuestionState.NOT_YET_IN_FORCE`. `pol_11` and `trn_06` activate on
  **2026-12-02**; activation is evaluated against `assessment.audit_date`, never
  the wall clock. The 2 Dec 2026 flip is a JSON edit, not a code change.
- `RegulatoryReference.penalty_tier` (Article 99 band) as report context only,
  and `.tr_annotation` as Phase D schema support, shipping empty.
- `docs/regulatory/`: the methodology roadmap, a verification log covering all
  ten "verify before building" items, and the Phase B/C/D backlog.
- 35 tests (124 → 159).

#### Changed

- **Total category weight is now 120, not 100.** Weights are normalised by
  their sum, so each pre-existing category's relative pull drops by one sixth.
  Rescaling instead would have silently re-weighted an instrument already used
  for issued reports. **Reports generated under catalog 1.0.0 are not directly
  comparable with 1.1.0+.**

#### Fixed

- Four factual corrections found before anything was hardcoded — see
  `docs/regulatory/VERIFICATION_LOG.md`. Most consequential: the 2 Feb 2027
  watermark-detection interoperability deadline is a **voluntary Code of
  Practice commitment, not an Article 50(2) statutory duty**, so A6 can never
  return FAIL on that basis.

#### Security

- A test greps the shipped catalog, mapping and all three locale files for the
  fabricated "€47M first fines" and "CNIL 14 credit-scoring investigations"
  claims. Both are unverified, legally implausible, and actively circulating on
  SEO blogs; they must never reach client-facing content.

---

## Catalog 1.0.0

Baseline: 6 categories, 45 questions, `regmap_2026_08_v1`.
