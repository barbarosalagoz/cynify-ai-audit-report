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

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [Unreleased]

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
