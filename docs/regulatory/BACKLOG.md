# Control Catalog Backlog — Phases B, C, D

Phases B, C and D from [`EU_AI_ACT_ROADMAP_2026-08.md`](./EU_AI_ACT_ROADMAP_2026-08.md),
held as specification rather than code. Phase A shipped in the
`feature/article50-controls` branch; nothing below is implemented.

Two standing constraints carry over from Phase A and apply to everything here:

- **No citation without verification.** A control gets a hardcoded article
  reference only once the fact behind it is `CONFIRMED` in
  [`VERIFICATION_LOG.md`](./VERIFICATION_LOG.md). Otherwise it carries
  `pending_review` and renders as `REQUIRES_REVIEW`.
- **Severity stays derived.** `findings.py` derives severity from the client's
  answer. Nothing in Phase B, C or D may introduce a declared per-control
  severity, and `penalty_tier` stays report context.

Last updated: 2026-09-03

---

## Phase B — high-risk readiness

**Sell as readiness, not compliance.** Every B control addresses an obligation
that is **deferred**: 2 December 2027 for Annex III stand-alone high-risk
systems, 2 August 2028 for Annex I embedded. A client cannot be in breach of
these today, and no B finding may imply otherwise. The commercial framing is
lead time, not exposure.

All Phase B controls are `EVIDENCE` access — none is assessable from outside.

| ID | Tests | Evidence required | Verdict logic | Article |
|---|---|---|---|---|
| B1 | Classification triage | System descriptions, intended purpose, deployment context | Deterministic decision tree → HIGH-RISK / NOT / NEEDS-REVIEW | Art. 6 + Annexes I & III |
| B2 | Risk management system | RMS documentation, iteration records | FAIL if absent or not maintained across the lifecycle | Art. 9 |
| B3 | Data governance | Training/validation/test data provenance, bias examination | FAIL if governance not documented per dataset | Art. 10 |
| B4 | Technical documentation | Annex IV sections 1–8 | Missing sections enumerated individually | Art. 11 + Annex IV |
| B5 | Logging | Log retention design, traceability records | FAIL if events not automatically recorded | Art. 12 |
| B6 | Human oversight | Oversight design, named and trained overseers | FAIL if measures absent or overseers untrained | Arts. 14, 26 |
| B7 | Accuracy, robustness, cybersecurity | Declared metrics, test results | FAIL if metrics undeclared or untested | Art. 15 |
| B8 | Quality management system | QMS documentation, SME-proportionate | NEEDS-EVIDENCE if SME simplification claimed without basis | Art. 17 |
| B9 | Registration and conformity readiness | Registration records, CA route selection | FAIL if no route identified | Arts. 16–27, 43, 47–49 |
| B10 | Post-market monitoring and incident reporting | PMM plan, reporting procedure | FAIL if no plan | Arts. 72–73 |
| B11 | FRIA where applicable | Completed FRIA per deployment | N-A if not a listed deployer; FAIL if listed and absent | Art. 27 |

### Implementation notes

**B1 is the gate.** Every other B control's applicability depends on B1's
verdict, so it must run first and its NEEDS-REVIEW branch must be usable as a
terminal state — the Commission's high-risk classification guidelines were
still pending as of this pass, and B1 must not manufacture a classification
the guidelines have not yet supported. Two Omnibus changes feed the tree: the
**"safety component" clarification** (assist/optimise-only systems are not
auto-captured where failure creates no health or safety risk) and the
**removal of machinery** from the full high-risk set pending separate
legislation.

**B8 and SME proportionality.** Article 99(6)'s SME penalty inversion is
`CONFIRMED` (VERIFICATION_LOG item 9), but Member State implementation is not
uniform. B8 must not assert a client's SME relief; it records the claim and
its basis.

**Activation dates.** Phase B controls should ship with `activates_on` set to
their deferred dates so they are dormant until enforceable, exactly as pol_11
and trn_06 are today. That makes them visible in a readiness report while
structurally incapable of producing a live breach finding — which is the
honest way to sell readiness. Legacy routes to reflect: **2 August 2030** for
high-risk systems intended for use by public authorities (regardless of
significant change), and **31 December 2030** for Annex X large-scale IT
systems placed before 2 August 2027. The general legacy rule is narrower than
the roadmap stated: systems placed before 2 August 2026 are caught only on
**significant design change**.

---

## Deployer Readiness (Article 26) — dep_01–dep_04

**Status: specification only.** No catalog changes and no version bump carry
this section — `assessment_template.json` and `regulatory_mapping.json` are
untouched. Implementation is scheduled **after 6 September 2026**. Source:
practitioner input, EU legal counsel via LinkedIn, 1 Sep 2026 — recorded in
[`VERIFICATION_LOG.md`](./VERIFICATION_LOG.md), practitioner-input section; it
informs evidence thresholds, not citations, and the citation rule at the top
of this file applies unchanged at implementation time.

A control group for **deployers** — organisations using AI systems, not
providing them. All four controls are `EVIDENCE` access, framed as
**readiness-status**, and ship with `activates_on: 2027-12-02` (Annex III
stand-alone high-risk applicability) so that no live breach finding is
possible before enforceability.

| ID | Control | What it asks | Evidence required | Basis |
|---|---|---|---|---|
| dep_01 | Classification record | Has an Annex III classification been made **in writing** for every AI system in use? | Classification document — dated, and recording who made it | Art. 6 + Annex III; the written-evidence form of B1 |
| dep_02 | Named deployer responsible | If the system turns out high-risk, who is responsible **by name** for the Art. 26 obligations — and do they hold authority to stop the system? | Role definition / assignment record | Art. 26; the stop-authority principle from the Article 50(4) practitioner calibration — the same test |
| dep_03 | Log accessibility | Where are the logs, how long are they retained, and who can retrieve them **without asking the provider**? | Retention policy + evidence of access | Art. 26(6), Art. 12 |
| dep_04 | Provider change notification | When the provider changes the model, who is informed and what happens next? | Contract clause + internal procedure | Art. 26 + contractual; *"release notes are a mailing list, not a process"* |

### Assessable now, enforceable later

Unlike Phase B's dormant-until-date framing, this group is **assessable
today**: the readiness verdicts render now, while `activates_on` guarantees
they cannot escalate into a live breach finding before 2 December 2027.
Implementation note: `pol_11`/`trn_06` semantics make an inactive control
dormant, which is *not* what this spec requires — the implementation must
resolve pre-activation findings into a readiness rendering rather than
silence. That distinction is part of the post-6-Sep work, not a data tweak.

### Horizon note — the deferral does not defer these

The Annex III deferral moves **enforceability** to 2 December 2027. It does
not move these controls, because **evidence cannot be created retroactively**:
a classification record, a named assignment, log access, and a change-
notification clause dated December 2027 evidence nothing about the systems the
deployer ran in 2026–27. The obligation arrives on a date; the record has to
already exist when it does. That is the same asymmetry as the editorial-log
scope entry — a claim's evidenced period starts when the record starts, and no
later backfill extends it.

### TR annotation hook

When Phase D content is written, **dep_01 and dep_02** are candidates for the
`Action-Plan-policy` class: the Türkiye AI Action Plan's **public-sector
algorithmic impact assessment** commitment covers exactly written
classification and named accountability for public-sector deployers. Policy
class only, not binding — the Phase D class-separation rules apply unchanged.

---

## Phase C — crosswalks

Per Phase B control, store the mapping to three external frameworks. The
operating pattern is **one unified control library, evidence collected once,
mapped three ways** — the client answers once and the answer serves an AI Act
report, an ISO 42001 audit, and a NIST AI RMF conversation.

### Schema sketch

Not yet implemented. Proposed as a sibling snapshot file, `crosswalk.json`,
resolved like `regulatory_mapping.json` rather than embedded in the template —
the crosswalk changes on standards-body timelines, not on catalog timelines,
and must be independently versionable.

```jsonc
{
  "snapshot_id": "crosswalk_2026_08_v1",
  "entries": [
    {
      "control_id": "b02_01",                    // a question_id
      "ai_act_article": "Art. 9 (risk management system)",
      "iso_42001": ["Clause 6.1", "Annex A.6"],  // clause / Annex A control
      "nist_ai_rmf": ["MAP 1.1", "MANAGE 2.1"],  // function.category.subcategory
      "pren_18286_draft": "Clause 8.2",
      "presumption_of_conformity": false,        // MUST stay false until OJEU citation
      "review_status": "counsel_reviewed"
    }
  ]
}
```

### The one rule that matters

`presumption_of_conformity` is `false` for every entry, and must stay `false`
until prEN 18286 is **cited in the OJEU**. As of this pass, **zero** AI Act
harmonised standards are cited, so nothing today confers an Article 40
presumption (VERIFICATION_LOG item 6). The field exists so that the day a
citation lands, enabling presumption flags is a data change.

Controls must keep distinguishing:

- **"aligned to draft"** — readiness evidence, what a client can have today.
- **"presumption of conformity"** — a legal effect available only after OJEU
  citation.

Collapsing those two is the single most likely way this engine could make an
overclaim, which is why the distinction is a schema field rather than a
convention.

**ISO 42001 framing.** Certification is an organisational signal, **never** a
legal presumption. The "~60–70% coverage" figure has no authoritative source
(VERIFICATION_LOG item 8) and must not appear in client-facing output; if
coverage is discussed at all, it is as an indicative practitioner estimate.
The confirmed and more useful point is that ISO 42001 and the AI Act measure
**different risk subjects** — Article 9 concerns risk to persons *external* to
the provider, ISO 42001 manages risk *to the organisation*.

### Related standards worth mapping later

ISO/IEC 23894 (risk), ISO/IEC 42005 (impact assessment), ISO/IEC 42006:2025
(requirements for certification bodies). Open tooling worth tracking for
benchmark evidence: COMPL-AI, capAI, Z-Inspection, Holistic AI open tools.

---

## Phase D — Türkiye dual annotation

**Schema support is in place; content is not.** `RegulatoryReference` carries
an optional `tr_annotation` field as of the Phase A commit, and it ships
`None` on every reference. Phase D can therefore be filled in without a
migration.

**Why it is empty.** The Turkish operational sources could not be reached
during the verification pass — `sanayi.gov.tr` returned an access-rejected
page and `resmigazete.gov.tr` could not be fetched (TLS chain unverifiable
from that environment). Only the publication metadata is confirmed:
Presidential Circular **2026/9**, Resmî Gazete **18 August 2026, No. 33344**.
An unverified annotation is exactly what this engine refuses to emit
(VERIFICATION_LOG item 7).

### The three annotation classes

| Class | Meaning | Binding today? | Target controls |
|---|---|---|---|
| **KVKK-now** | Law No. 6698 obligations that bind already | **Yes** | A2, A3, A8, B3, B6 |
| **Action-Plan-policy** | Türkiye AI Action Plan commitments; relevant to public-sector clients | No — policy | B1, B11 (AIA tiers, Model Cards, technical files); A4, A5; dep_01, dep_02 (public-sector algorithmic impact assessment — see the Deployer Readiness TR annotation hook) |
| **TR-pending** | Becomes binding only if Bill 2/2234 is enacted | No | Controls promoted on enactment |

### Before any Phase D content is written

1. **Re-run VERIFICATION_LOG item 7** from a network that can reach
   resmigazete.gov.tr. Establish above all whether the circular **binds
   private companies or only instructs public institutions** — a *genelge* is
   ordinarily an instruction to the public administration, which would make it
   policy rather than private-sector law, but this is **not verified** and must
   not be asserted either way.
2. **Verify the KVKK-now items independently.** KVKK (Law 6698) genuinely
   binds today, including the 2026 Agentic AI guidance (derived and inferred
   data as personal data; accountability across multi-agent architectures;
   accuracy as a lawfulness requirement). These were not verified in this pass,
   so no KVKK reference was added to any Phase A control.
3. **Keep the classes visibly separate in output.** A client reading a Turkish
   annotation must be able to tell binding law from policy commitment from
   pending bill. Merging them would be the Turkish-layer equivalent of citing
   an uncited standard as conferring presumption.

### Turkish AIA ↔ Article 27 FRIA — superset + annex

The working structure for the Action Plan's public-sector **algorithmic
impact assessment (AIA)** and the **Article 27 FRIA** is a single document: a
base AIA (the superset) with a FRIA annex, so a public-sector deployer
answers once. **Spec only** — nothing in this subsection is implemented
before 6 September 2026.

**Required element: a front-matter change log.** The two layers run on
different clocks. DPIA re-review is **event-driven** — Art. 35(11) GDPR,
change of the risk — while the FRIA is **decision-driven**: it attaches to
the deployment decision, and carries an external consequence the DPIA does
not (results notified to the market surveillance authority, Art. 27(3)).
Keeping both in one file therefore lets the annex age silently while the base
keeps being revised. The change log at the front of the document records, per
version, this fixed header:

> version · date · layer touched (base / FRIA annex) · trigger (risk change /
> deployment decision / oversight reassignment) · oversight owner the version
> relies on · provider documentation version relied on · notification status:
> `notified <date>` | `due` | `not notifiable`

**Notification status is a closed enum.** `not notifiable` applies **only**
to base-document edits that leave the annex untouched; a blank value is
invalid — a blank is indistinguishable from "not yet considered."

**Staleness rule.** An annex whose last trigger date is older than the base
document's is flagged **"annex may be stale"** in the report.

**Provider-documentation rule.** A provider documentation version newer than
the one recorded in the current change-log row registers as a **trigger** —
this is the deployer-side counterpart of **dep_04** (provider change
notification) in the [Deployer Readiness (Article 26)](#deployer-readiness-article-26--dep_01dep_04)
group above.

Source: practitioner input, 3 Sep 2026 — recorded in
[`VERIFICATION_LOG.md`](./VERIFICATION_LOG.md), practitioner-input section;
evidence thresholds, not citations, and the citation rule at the top of this
file applies unchanged at implementation time.

**Extraterritorial note (already true, no annotation needed).** For Türkiye→EU
sellers the EU AI Act applies *now* via output used in the EU. Convergence
points between the two regimes: transparency and labelling, human oversight,
risk and impact assessment, data governance, documentation, and public-sector
impact assessment.

---

## Update triggers

Each trigger names what changes and where. Item 1 is the nearest and is
already wired as data.

### 1. 2 December 2026 — new prohibitions and marking

**Status: already implemented as data.** `pol_11` and `trn_06` carry
`activates_on: 2026-12-02` and are dormant until that date;
`classify()` evaluates activation against `assessment.audit_date`. **No code
change is required on the day.** What remains manual:

- Confirm the application date against the final applicability Article of
  Regulation (EU) 2026/1744 — currently *secondary* evidence grade only
  (VERIFICATION_LOG item 1). If it moves, it is a one-line JSON edit.
- Re-read A6/A7 wording once the grace period closes: `trn_05` (recording the
  market-placement date) becomes historical, while `trn_06` (marking actually
  implemented) becomes the live control.

### 2. OJEU citation of prEN 18286

Re-baseline the Phase B controls and enable `presumption_of_conformity` on
affected crosswalk entries. **Until this happens, no control may claim
presumption of conformity from any standard.** Watch: the CEN-CENELEC M/593
request (as amended by M/613) expires **28 February 2027**, and the October
2025 "exceptional package" targeted prioritised deliverables for Q4 2026.

### 3. Commission high-risk classification guidelines

Refine B1's decision tree. Still pending as of this pass. Until published,
B1's NEEDS-REVIEW branch is load-bearing and must not be optimised away.

### 4. Enactment of Bill 2/2234

Promote `TR-pending` annotations to binding, and add controls for its
distinctive requirements: risk classes, high-risk registration, internal
audit, turnover-based fines, and the National AI Registry. Bill 2/3358
(unlabelled AI content under TCK 217/A, deepfake takedowns) would bear on A4
and A5. Neither is binding today, and progress has been slow.

---

## Engine hygiene

### Migrate engine terminology to the site style contract

The engine and the site currently disagree, and the engine is internally
consistent with itself rather than with the shared glossary:

| | Engine today | Site contract (`.lovable/memory/style/terminology.md`) |
|---|---|---|
| Spelling | "organization" (US) | "organisation" (UK/EU) |
| Article refs | "Art. 50" | "Article 50" — never "Art." |

Deferred deliberately, not overlooked. Mixing forms inside
`regulatory_mapping.json` would render badly in the mapping table, so this is
an all-at-once migration touching `assessment_template.json` (6 occurrences),
all 30 `article_ref` values, and the three locale files. `article_ref` has a
64-character limit; the longest current value is 47 characters, so the
"Art." → "Article" expansion (+4) stays within it. Checked, not assumed.

Not to be done in the Phase A PR.

---

## Standing watch items

Not triggers, but facts with a shelf life. Re-check before quoting any of them
in client-facing output.

| Item | Why it moves |
|---|---|
| Transparency CoP signatory count (~190, end-Jul 2026) | Rolling; deliberately not stored in the mapping |
| MSA designation per client market | Commission's own list was self-dated 26 Sep 2025 and is stale |
| Enforcement actions | **No publicly confirmed monetary fines as of late Aug 2026.** The "€47M" and "CNIL 14 investigations" stories are fabricated and still circulating; a catalog test now blocks them from shipped content |
