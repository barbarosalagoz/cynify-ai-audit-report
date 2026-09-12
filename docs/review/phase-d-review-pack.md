# Cynify — Phase D review pack

**Commit 883ab2d · 4 September 2026 · confidential draft**

Prepared for external practitioner review. This pack reproduces the current
Phase D specification, the Deployer Readiness control definitions, and the
practitioner-input section of the regulatory verification log. Nothing in
this pack is implemented; all of it is specification text under review.
Internal working notes and repository references have been removed for
external circulation.

---

## 1. Phase D — Turkish AIA ↔ Article 27 FRIA: superset + annex

The working structure for the Türkiye AI Action Plan's public-sector
**algorithmic impact assessment (AIA)** and the **Article 27 FRIA** is a
single document: a base AIA (the superset) with a FRIA annex, so a
public-sector deployer answers once. **Specification only** — nothing in
this section is implemented.

### 1.1 Required element: a front-matter change log

The two layers run on different clocks. DPIA re-review is **event-driven** —
Article 35(11) GDPR, change of the risk — while the FRIA is
**decision-driven**: it attaches to the deployment decision, and carries an
external consequence the DPIA does not (results notified to the market
surveillance authority, Article 27(3)). Keeping both in one file therefore
lets the annex age silently while the base keeps being revised. The change
log at the front of the document records, per version, this fixed header:

> version · date · layer touched (base / FRIA annex) · trigger (risk change /
> deployment decision / oversight reassignment) · oversight owner the version
> relies on · provider documentation version relied on · notification status:
> `notified <date>` | `due` | `not notifiable`

### 1.2 The three rules

1. **Notification status is a closed enum.** `not notifiable` applies
   **only** to base-document edits that leave the annex untouched; a blank
   value is invalid — a blank is indistinguishable from "not yet considered."
2. **Staleness rule.** An annex whose last trigger date is older than the
   base document's is flagged **"annex may be stale"** in the report.
3. **Provider-documentation rule.** A provider documentation version newer
   than the one recorded in the current change-log row registers as a
   **trigger** — the deployer-side counterpart of dep_04 (provider change
   notification) in the Deployer Readiness group (Section 2).

Source: practitioner input, 3 September 2026 — recorded in the verification
log's practitioner-input section (Section 3 of this pack); evidence
thresholds, not citations. Any article reference the implementation ships
requires a CONFIRMED primary source under the standing citation rules.

---

## 2. Deployer Readiness (Article 26) — dep_01–dep_04

A control group for **deployers** — organisations using AI systems, not
providing them. All four controls are `EVIDENCE` access (none is assessable
from outside), framed as **readiness-status**, and carry an activation date
of **2 December 2027** (Annex III stand-alone high-risk applicability) so
that no live breach finding is possible before enforceability.

### dep_01 — Classification record

- **Question:** Has an Annex III classification been made **in writing** for
  every AI system in use?
- **Expected evidence:** classification document — dated, and recording who
  made it.
- **Activation date:** 2 December 2027 (readiness-status before that date).
- **Legal-basis reference:** Article 6 + Annex III; the written-evidence form
  of the Phase B classification triage control (B1).

### dep_02 — Named deployer responsible

- **Question:** If the system turns out high-risk, who is responsible **by
  name** for the Article 26 obligations — and do they hold authority to stop
  the system?
- **Expected evidence:** role definition / assignment record.
- **Activation date:** 2 December 2027 (readiness-status before that date).
- **Legal-basis reference:** Article 26; the stop-authority principle from
  the Article 50(4) practitioner calibration — the same test.

### dep_03 — Log accessibility

- **Question:** Where are the logs, how long are they retained, and who can
  retrieve them **without asking the provider**?
- **Expected evidence:** retention policy + evidence of access.
- **Activation date:** 2 December 2027 (readiness-status before that date).
- **Legal-basis reference:** Article 26(6), Article 12.

### dep_04 — Provider change notification

- **Question:** When the provider changes the model, who is informed and
  what happens next?
- **Expected evidence:** contract clause + internal procedure. *"Release
  notes are a mailing list, not a process."*
- **Activation date:** 2 December 2027 (readiness-status before that date).
- **Legal-basis reference:** Article 26 + contractual.

### Assessable now, enforceable later

This group is **assessable today**: readiness verdicts render now, while the
activation date guarantees they cannot escalate into a live breach finding
before 2 December 2027.

**Horizon note — the deferral does not defer these.** The Annex III deferral
moves **enforceability** to 2 December 2027. It does not move these controls,
because **evidence cannot be created retroactively**: a classification
record, a named assignment, log access, and a change-notification clause
dated December 2027 evidence nothing about the systems the deployer ran in
2026–27. The obligation arrives on a date; the record has to already exist
when it does.

**TR annotation hook.** When Phase D content is written, dep_01 and dep_02
are candidates for the `Action-Plan-policy` annotation class: the Türkiye AI
Action Plan's public-sector algorithmic impact assessment commitment covers
exactly written classification and named accountability for public-sector
deployers. Policy class only, not binding — the Phase D class-separation
rules apply unchanged.

---

## 3. Verification log — practitioner input (in full)

*Reproduced verbatim from the regulatory verification log, with repository
file references replaced by descriptive names for external circulation.*

Entries below are **expert input, not verified regulatory facts.** They
record where a practitioner's reading has calibrated an *evidence
threshold* — what we require before treating something as evidenced. They
establish nothing about what the law says, they carry no verification grade,
and **nothing here becomes a citation in the regulatory mapping snapshot.**
The citation rules are unaffected: a hardcoded reference still needs a
CONFIRMED primary source.

The distinction matters because the two are easy to conflate. A practitioner
saying "I would want to see X before I accepted that claim" is guidance
about sufficiency of evidence. It is not authority for a proposition of law,
and recording it in the same table as a verified Article number would make
it look like one.

### 3.1 Article 50(4) carve-out — item-level accountability

- **Recorded:** 2026-08-30
- **Source:** practitioner exchange with EU legal counsel, 30 Aug 2026
- **Nature:** expert input informing evidence thresholds — **not** a
  regulatory source, and not a citation basis
- **Underlying legal text:** unchanged; the CONFIRMED verbatim text of the
  Article 50(4) editorial carve-out remains the basis for the related
  control.

**The calibration.** Counsel's point was about what the second statutory
condition actually requires in evidence. Article 50(4) places editorial
responsibility on a person holding it *for the publication of the content* —
so the evidence attaches to each published item, not to the publishing
operation. Two consequences we had not drawn sharply enough:

1. **Stop-authority.** A named reviewer who could comment or advise, but
   could not withhold the item, does not hold editorial responsibility for
   its publication. Naming such a person does not evidence the condition.
2. **Per-item entries.** A documented process, or a system-level spot-check
   of a sample, establishes the process and nothing about accountability for
   any individual item. Gaps revert the claim to unevidenced for the items
   they cover; systemic gaps also undermine the Q1 process claim, since a
   process not followed is not in force.

**What changed as a result.** Evidence thresholds only — the control's
meaning, its Article reference and its catalog wording are untouched, and
the control catalog template is not modified by this calibration:

- The Article 50 Quick Check runbook, Step 5 — restructured as an explicit
  two-question test (Q1 system-level, Q2 item-level), with the rule that a
  claimed carve-out with a named editor is NEEDS-EVIDENCE and never PASS
  from outside.
- The Quick Check findings-note templates (EN and TR), §3 — the condition
  table became the two-question table, plus standard wording for the new
  outcome: *"Control exists, item accountability not evidenced."*
- The editorial review log methodology — new; the guidance and the client
  template for the per-item log, both stating the stop-authority requirement
  and the per-item entry requirement.

**Limits of this entry.** One practitioner's reading, recorded as such. It
raises the bar we apply to evidence, which is the safe direction to move
in — a client assessed under it is told they need more, not less. It should
not be cited to a client as an authority, and it does not license any
statement about what Article 50(4) requires beyond the CONFIRMED verbatim
text.

### 3.2 Article 50(4) carve-out — the log begins with a scope entry

- **Recorded:** 2026-09-01
- **Source:** practitioner exchange with EU legal counsel, 1 Sep 2026
  (follow-up to the 30 Aug exchange above)
- **Nature:** expert input informing evidence thresholds — **not** a
  regulatory source, and not a citation basis
- **Underlying legal text:** unchanged (Article 50(4), CONFIRMED verbatim)

**The calibration.** An editorial review log's first entry must be a scope
statement — start date, what the log covers, and why it begins there —
never its first item. Without it, the log's silence is ambiguous: an item
with no entry could be a gap, could predate the process, or could be out of
scope, and the log cannot say which. The scope entry bounds the claim
explicitly and makes the NEEDS-EVIDENCE status of pre-start items a recorded
fact rather than an inference.

**What changed as a result.** Evidence thresholds only, as before — the
control catalog template and the control catalog are untouched:

- The editorial review log methodology — a new section stating the
  scope-entry rule for assessment, and the same rule added to the client
  template.
- Cynify's own editorial review log (site) — scope statement added as entry
  #1: start date 30 Aug 2026, coverage (AI-assisted published content on
  cynify.io: blog, service pages, notices), and the NEEDS-EVIDENCE status of
  items published before the start date.

**Limits of this entry.** Same as the entry above: one practitioner's
reading, raising the evidence bar in the safe direction. Not an authority to
cite to a client, and no statement about what Article 50(4) requires beyond
the CONFIRMED verbatim text.

### 3.3 Article 50(4) carve-out — scope entry splits into "Covers" and "Kept since"

- **Recorded:** 2026-09-01
- **Source:** practitioner exchange with EU legal counsel, 1 Sep 2026 —
  refinement within the same exchange as the scope-entry calibration above
- **Nature:** expert input informing evidence thresholds — **not** a
  regulatory source, and not a citation basis
- **Underlying legal text:** unchanged (Article 50(4), CONFIRMED verbatim)

**The calibration.** The scope entry must carry **two separate fields**, not
one sentence: **Covers** (what the log records) and **Kept since** (the date
from which entries have been maintained). They must be separate because they
fail differently: coverage can be tested and corrected against the
publication record at any time, while the Kept-since date fixes the start of
the retention clock and cannot be reconstructed later — attested after the
fact, it is just a claim.

**What changed as a result.** Evidence thresholds only, as before:

- The editorial review log methodology — the scope-entry rule now requires
  the two named fields, with the failure-mode rationale; the client template
  updated to match.
- Cynify's own editorial review log (site) — entry #1 restructured into
  **Covers** / **Kept since** (30 August 2026) plus the why-it-begins-there
  statement.

**Limits of this entry.** As above: one practitioner's reading, recorded as
such, raising the evidence bar in the safe direction. Not an authority to
cite to a client, and no statement about what Article 50(4) requires beyond
the CONFIRMED verbatim text.

### 3.4 Article 26 deployer readiness — evidence cannot be created retroactively

- **Recorded:** 2026-09-01
- **Source:** EU legal counsel, LinkedIn, 1 Sep 2026 — informs evidence
  thresholds, **not** a regulatory citation
- **Nature:** expert input informing evidence thresholds — not a regulatory
  source, and not a citation basis
- **Underlying legal text:** not re-verified by this entry. Article 26,
  Annex III and the 2 December 2027 applicability date all remain subject to
  the citation rules: any hardcoded reference the implementation ships needs
  a CONFIRMED primary source first.

**The calibration.** The Annex III deferral moves enforceability, not the
evidence: a deployer's classification record, named-responsible assignment,
log access and provider-change clause dated December 2027 evidence nothing
about the systems run in 2026–27, because evidence cannot be created
retroactively. Deployer readiness is therefore assessable now even though
nothing in the group is enforceable before 2 December 2027 — the same
asymmetry as the editorial-log scope entry, where a claim's evidenced period
starts when the record starts. The stop-authority test from the 30 Aug
calibration recurs here at dep_02: a named responsible who cannot stop the
system does not carry the responsibility.

**What changed as a result.** Specification only — no catalog change, no
version bump, the control catalog template and the regulatory mapping
snapshot untouched:

- The control catalog backlog — new "Deployer Readiness (Article 26)"
  section: four controls dep_01–dep_04 (all EVIDENCE, readiness-status,
  activation date 2 December 2027), the Horizon note on the deferral not
  deferring evidence, and a TR annotation hook (dep_01/dep_02 as
  `Action-Plan-policy` candidates for the public-sector algorithmic impact
  assessment).
- Implementation scheduled after 6 September 2026.

**Limits of this entry.** As above: one practitioner's reading, recorded as
such, raising the evidence bar in the safe direction. Not an authority to
cite to a client, and no statement about what Article 26 requires beyond
what a CONFIRMED source will support at implementation time.

### 3.5 Turkish AIA ↔ Article 27 FRIA — versioning duty in the superset + annex structure

- **Recorded:** 2026-09-03
- **Source:** EU legal counsel, LinkedIn, 3 Sep 2026 — informs evidence
  thresholds, **not** a regulatory citation
- **Nature:** expert input informing evidence thresholds — not a regulatory
  source, and not a citation basis
- **Underlying legal text:** not re-verified by this entry. Article 35(11)
  GDPR, Article 27(3) and the Turkish AIA sources remain subject to the
  citation rules: any hardcoded reference the implementation ships needs a
  CONFIRMED primary source first.

**The calibration.** The superset + annex structure for the Turkish
public-sector AIA and the Article 27 FRIA keeps two documents with different
review rhythms in one file. DPIA re-review is **event-driven** — Article
35(11) GDPR, review on change of the risk — while the FRIA is
**decision-driven**: it attaches to the deployment decision, and carries an
external consequence the DPIA does not, since the results are notified to
the market surveillance authority (Article 27(3)). One file, two clocks: the
annex can age silently while the base keeps being revised. Recommendation
adopted: a change log at the front of the document, recording per version
the layer touched, the date, and the oversight assignment that version
relies on.

**What changed as a result.** Specification only — no engine code, no tests,
no catalog change, no version bump:

- The Phase D specification — new "Turkish AIA ↔ Article 27 FRIA — superset
  + annex" subsection: the front-matter change log with its fixed
  per-version header, and the "annex may be stale" rule (annex whose last
  trigger date is older than the base document's is flagged in the report).
- Implementation remains scheduled after 6 September 2026.

**Limits of this entry.** As above: one practitioner's reading, recorded as
such, raising the evidence bar in the safe direction. Not an authority to
cite to a client, and no statement about what Article 27 or Article 35 GDPR
requires beyond what a CONFIRMED source will support at implementation time.

### 3.6 Turkish AIA ↔ Article 27 FRIA — notification enum and provider-documentation trigger

- **Recorded:** 2026-09-03
- **Source:** EU legal counsel, LinkedIn, 3 Sep 2026 — refinement within the
  same exchange as the entry above; informs evidence thresholds, **not** a
  regulatory citation
- **Nature:** expert input informing evidence thresholds — not a regulatory
  source, and not a citation basis
- **Underlying legal text:** unchanged from the entry above; the same
  citation rules apply at implementation time.

**The calibration.** Two refinements to the front-matter change log:

1. **Notification status is a closed enum** — `notified <date>` | `due` |
   `not notifiable` — replacing the open "not required / pending / notified"
   wording. `not notifiable` applies **only** to base-document edits that
   leave the annex untouched, and a blank value is invalid: a blank is
   indistinguishable from "not yet considered."
2. **Each version records the provider documentation version it relies on**,
   as a header column. A provider documentation version newer than the
   recorded one registers as a trigger — the deployer-side counterpart of
   dep_04 (provider change notification) in the Article 26 backlog group.

**What changed as a result.** Specification only, as above:

- The Phase D specification — the change-log header amended to the closed
  enum, the "provider documentation version relied on" column added, and the
  provider-documentation trigger rule recorded with its dep_04
  cross-reference.
- Implementation remains scheduled after 6 September 2026.

**Limits of this entry.** As above: one practitioner's reading, recorded as
such, raising the evidence bar in the safe direction. Not an authority to
cite to a client, and no statement about what Article 27 or Article 26
requires beyond what a CONFIRMED source will support at implementation time.

---

## Appendix — Glossary and forbidden-pattern list

### Glossary (v1.0.0, 2026-08-09 — current version)

*Note for reviewers: v1.0.0 is the latest glossary version in force. No
v1.1.0 has been issued; an earlier "glossary v…" version axis printed in
reports was removed as unsourced.*

Tri-lingual terminology and typography rules for all Cynify copy:

- **EN** — UK/EU spelling (organisation, prioritise, programme, categorise).
  Article references "Article N", never "Art.". Currency €1,490.
- **TR** — never suffix the bare "AI" abbreviation (no *AI'ya* / *AI aracı*
  / *AI Yönetişimi*) — use "yapay zekâ". "Madde N", "Bölüm N". Currency
  €1.490. AI Omnibus = "YZ Omnibus'u" (first mention: *Yapay Zekâ Omnibus'u
  ((AB) 2026/1744 sayılı Tüzük)*). Never "Dijital Omnibus paketi".
- **FR** — sentence-case headings; narrow no-break space (U+202F) before
  ? ! : ; » and after «. "article N", "chapitre N". Currency €1 490
  (U+202F). "contrôle humain", not "supervision humaine"; "prestataire" for
  vendors ("fournisseur" only for the AI Act provider); "catégories
  particulières de données", not "données sensibles". "Omnibus IA".
- **All languages** — em dash (—), never double hyphen. Prose dates
  localised; table dates ISO 8601.

### Forbidden-pattern list

Fabricated enforcement claims, confirmed fabricated in the verification log
and actively circulating on SEO blogs. An automated catalog test asserts
that none of these strings appears in any shipped content (the control
catalog template, the regulatory mapping snapshot, or the report chrome in
any language):

| # | Pattern |
|---|---|
| 1 | `47M` |
| 2 | `47 million` |
| 3 | `€47` |
| 4 | `14 credit-scoring` |
| 5 | `14 credit scoring` |
| 6 | `first fines` |

Context for reviewers: there were **no publicly confirmed monetary fines**
under the AI Act as of late August 2026. The "€47M first fines" and "CNIL 14
credit-scoring investigations" stories are fabricated; CNIL's actual
published 2026 control priorities are recruitment, the electoral register,
and sports federations.

---

*Cynify — Phase D review pack · commit 883ab2d · 4 September 2026 ·
confidential draft. Practitioner-input entries are expert input informing
evidence thresholds, not legal advice and not regulatory citations.*
