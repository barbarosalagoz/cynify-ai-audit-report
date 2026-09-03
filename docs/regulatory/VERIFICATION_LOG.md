# Regulatory Verification Log

Verification pass over the "Verify before building" list in
[`EU_AI_ACT_ROADMAP_2026-08.md`](./EU_AI_ACT_ROADMAP_2026-08.md), carried out
before any citation was hardcoded into `regulatory_mapping.json`.

**Rules applied (from the engine's own philosophy, `regulatory.py`):**

- Only `CONFIRMED` facts become hardcoded citations in `regulatory_mapping.json`.
- `UNRESOLVED` items use the existing `MappingStatus.REQUIRES_REVIEW`. A guessed
  article number is never allowed to fill a gap.
- `CORRECTED-TO-X` items are hardcoded in their corrected form only.

**Pass date:** 2026-08-30 · **Verifier:** Cynify engineering (Claude Code session)

A note on evidence grade. Items marked *primary* were read from the legal text or
the issuing institution's own page. Items marked *secondary* rest on legal
practitioner commentary that agrees across independent firms; they are good enough
to act on but are flagged so a later reader knows the difference. Two fetches were
blocked by infrastructure rather than by absence of a source — recorded as such
rather than as a negative finding.

---

## Summary

| # | Item | Conclusion | Grade |
|---|---|---|---|
| 1 | Art. 5 NCII/CSAM sub-paragraph numbering | **CORRECTED-TO** points (ba) and (bb) | primary |
| 2 | 2 Feb 2027 watermark-detection interoperability | **CORRECTED-TO** Code of Practice commitment, not Art. 50(2) duty | secondary |
| 3 | "€47M fines" / "CNIL 14 investigations" | **CONFIRMED FABRICATED** — never cite | primary |
| 4 | Transparency CoP signatory count | **CONFIRMED** (~190, end-Jul 2026); rolling — do not hardcode | primary |
| 5 | MSA designation status | **CORRECTED / UNRESOLVED** — roadmap figures not corroborated | primary |
| 6 | prEN 18286 / JTC 21 stage | **CONFIRMED** on the operative point (no OJEU citation) | secondary |
| 7 | Turkish AIA / Model Card operational detail | **UNRESOLVED** — primary text inaccessible | — |
| 8 | ISO 42001 "~60–70% coverage" | **UNRESOLVED** as a figure; qualitative claim CONFIRMED | secondary |
| 9 | Art. 99(6) SME penalty inversion | **CONFIRMED** at Regulation level; per-state detail UNRESOLVED | primary |
| 10 | 2 Aug 2030 public-authority legacy deadline | **CONFIRMED** (Art. 111) | primary |

Four additional foundational facts were verified because the Phase A controls cite
them directly; see [Additional verifications](#additional-verifications).

Separately, and kept out of the table above on purpose:
[Practitioner input](#practitioner-input--not-a-regulatory-source) records expert
readings that calibrate *evidence thresholds*. Those entries carry no grade and
never become citations.

---

## 1. Art. 5 NCII/CSAM sub-paragraph numbering — CORRECTED-TO (ba), (bb)

- **Checked:** 2026-08-30
- **Source:** Consolidated text of Regulation (EU) 2026/1744, EUR-Lex —
  <https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ%3AL_202601744>
  (primary); corroborated by Taylor Wessing, *New Prohibited AI Practices under
  Article 5* (Aug 2026) —
  <https://www.taylorwessing.com/en/insights-and-events/insights/2026/08/new-prohibited-ai-practices>

**Conclusion.** The roadmap left the numbering unspecified. The prohibitions are
inserted as **points (ba) and (bb) of Article 5(1), first subparagraph**:

- **(ba)** — AI systems generating or manipulating realistic material depicting an
  identifiable natural person's intimate parts without consent (NCII).
- **(bb)** — AI systems generating or manipulating child sexual abuse material
  within the meaning of Article 2, points (c) and (e), of Directive 2011/93/EU.

The provider/deployer asymmetry is material for A2's verdict logic: the provider
prohibition attaches to **intended purpose or foreseeable, reproducible
capabilities**, whereas the deployer prohibition attaches only where the deployer
uses the system **specifically for that purpose**. A2 must not fail a deployer
merely for using a general-purpose image generator.

**Application date: 2 December 2026.** Uniformly reported across independent legal
sources. The final applicability Article was truncated in the EUR-Lex HTML
retrieval, so this date is graded *secondary*; the sub-paragraph lettering above is
*primary*. Because A2's date-activation is data-driven, correcting this date later
is a config edit, not a code change.

## 2. Watermark-detection interoperability (2 Feb 2027) — CORRECTED

- **Checked:** 2026-08-30
- **Sources:** Stibbe, *Watermarking the machine* —
  <https://www.stibbe.com/publications-and-insights/water-marking-the-machine-making-ai-generated-content-detectable>;
  DLA Piper and Freshfields commentary on the final Code of Practice.

**Conclusion.** The deadline is real but the roadmap attributed it to the wrong
instrument. It is a **commitment under the Code of Practice on Transparency of
AI-Generated Content**, which is *voluntary* — not a statutory obligation flowing
from Article 50(2) itself.

**Consequence for A6:** a client who has not achieved detector interoperability by
2 Feb 2027 is **not thereby in breach of the AI Act**. A6 must therefore never
return FAIL on this basis. It returns NEEDS-EVIDENCE and reports the gap as a
Code-of-Practice readiness signal. Wording that implies statutory breach here would
be exactly the sort of overclaim the grounding gate exists to prevent.

## 3. Enforcement claims — CONFIRMED FABRICATED

- **Checked:** 2026-08-30
- **Sources:** European Commission, *Safer and more transparent AI* (2 Aug 2026) —
  <https://commission.europa.eu/news-and-media/news/safer-and-more-transparent-ai-2026-08-02_en>;
  CNIL, *Les contrôles en 2026* — <https://www.cnil.fr/fr/controles-prioritaires-2026>

**Conclusion. The roadmap is correct: these stories are fabricated. They must
appear nowhere in catalog text, findings language, or marketing copy.**

Three independent grounds:

1. **No official announcement exists.** The Commission's own 2 August 2026
   announcement describes only *potential* penalties ("fines up to €15 million, or
   3% of global annual turnover"). It announces no fines, no enforcement actions,
   and names no companies.
2. **The alleged fines are legally impossible on their stated facts.** They are
   reported as penalties for missing conformity assessment documentation and Annex
   III documentation — high-risk obligations which do not apply until **2 December
   2027** (Annex III) and **2 August 2028** (Annex I). No authority can fine an
   organisation in August 2026 for breaching a duty that does not yet bind it.
3. **The attributed enforcer is wrong.** The stories credit the AI Office with
   fining deployers of high-risk systems. The AI Office's direct fining power runs
   to GPAI model providers (Article 101); high-risk enforcement sits with national
   market surveillance authorities.

**CNIL, separately: CONFIRMED as the roadmap states.** CNIL's published 2026
priorities are recruitment, the *répertoire électoral unique*, and sports
federations. There are no "14 credit-scoring investigations". CNIL's own page notes
the recruitment theme prefigures its future role as market surveillance authority
in the employment field under the AI Act — which is a genuine and more useful fact
than the fabricated one.

**Standing instruction:** the €47M and CNIL-14 claims are actively circulating on
SEO blogs, several of which surfaced during this very pass asserting them as fact.
Anyone re-running this verification will meet them again. They remain fabricated.

## 4. Transparency CoP signatory count — CONFIRMED, but not to be hardcoded

- **Checked:** 2026-08-30
- **Source:** European Commission, *Strong backing for the Code of Practice on
  Transparency of AI-generated Content* —
  <https://digital-strategy.ec.europa.eu/en/news/strong-backing-code-practice-transparency-ai-generated-content>

**Conclusion.** ~190 signatories as of end-July 2026. CoP released 10 June 2026;
assessed adequate by the Commission and the AI Board; initial-signatory deadline
27 July 2026.

The figure is **rolling**. It is recorded here as a dated observation and is
deliberately *not* stored in `regulatory_mapping.json`. No control's verdict may
depend on it.

## 5. MSA designation status — CORRECTED / UNRESOLVED

- **Checked:** 2026-08-30
- **Source:** European Commission, *Market Surveillance Authorities under the AI
  Act* —
  <https://digital-strategy.ec.europa.eu/en/policies/market-surveillance-authorities-under-ai-act>

**Conclusion.** The roadmap's figures are **not corroborated** by the Commission's
own list. That page — self-dated **26 September 2025** — shows only **three**
Member States with fully designated and notified authorities and published single
points of contact (Cyprus, Italy, Latvia), plus three pending final adoption
(Luxembourg, Slovenia, Spain).

Specific corrections:

- The roadmap's "8/27 single contact points as of Mar 2026" is not supported by the
  official list. It may derive from the cited EPRS briefing using a different
  counting basis, or the official page may simply be stale. Either way it is not
  verifiable against the primary source today.
- **Germany → Bundesnetzagentur is not on the official list**; no German authority
  is listed on that page.
- **Ireland** is listed as the Minister for Enterprise, Tourism and Employment —
  not the "~15-authority model" the roadmap describes.
- **Spain → AESIA** is corroborated, but marked *pending final adoption*.

**Consequence:** MSA designation is a **per-engagement research item**, never a
hardcoded catalog fact. No Phase A control depends on it. Where a report needs to
name a client's supervisory authority, that resolves through `REQUIRES_REVIEW`.

## 6. prEN 18286 / JTC 21 stage — CONFIRMED on the operative point

- **Checked:** 2026-08-30
- **Sources:** JTC 21, *prEN 18286 Reaches Enquiry Stage* —
  <https://jtc21.eu/pren-18286-reaches-enquiry-stage-a-milestone-for-ai-quality-management-in-europe/>;
  CEN-CENELEC, *Decision to Accelerate the Development of Standards for AI* —
  <https://www.cencenelec.eu/news-events/news/2025/brief-news/2025-10-23-ai-standardization/>

**Conclusion.** The operative fact is **CONFIRMED**: **no AI Act harmonised
standard is cited in the OJEU, so nothing today confers an Article 40 presumption
of conformity.**

The precise stage is **UNRESOLVED-MINOR**: sources variously describe prEN 18286 as
at Enquiry and at Approval (Formal Vote). This is immaterial — no control depends
on the stage, only on the absence of an OJEU citation. Controls must keep
distinguishing *"aligned to draft"* (readiness evidence) from *"presumption of
conformity"* (available only after OJEU citation). That distinction is Phase C's
job; recorded here so it is not lost.

## 7. Turkish AIA / Model Card operational detail — UNRESOLVED

- **Checked:** 2026-08-30
- **Sources attempted:** <https://www.sanayi.gov.tr/yapayzekaeylemplani> (returned
  an access-rejected page); <https://www.resmigazete.gov.tr/eskiler/2026/08/20260818-8.pdf>
  (TLS chain not verifiable from this environment; direct download also blocked);
  Türkiye Belediyeler Birliği circular notice —
  <https://www.tbb.gov.tr/tr/mevzuat-duyurulari/turkiye-yapay-zeka-eylem-plani-2026-2030-ile-ilgili-20269-sayili-cumhurbaskanligi-genelgesi>

**CONFIRMED (publication metadata):** Presidential Circular **2026/9**, Türkiye
Yapay Zekâ Eylem Planı (2026–2030), **Resmî Gazete 18 August 2026, No. 33344**.
Prepared under the coordination of the Ministry of Industry and Technology.

**UNRESOLVED (operational governance detail):** the 16 priority actions, the
"Fark Et, İstifade Et, Üret, Yönet" motto, the National AI Ethics Board, sandboxes
in ≥5 sectors, and above all the **graduated AIA / Model Card / technical file
tiers** could not be verified against the primary text. The two official sources
were blocked by infrastructure, not found absent — this is a retrieval failure, not
evidence that the content does not exist.

Critically unverified: **whether the circular binds private companies or only
instructs public institutions.** A circular (*genelge*) is ordinarily an
instruction to the public administration, which would make it policy rather than
binding private-sector law — consistent with the roadmap's own "policy commitments,
NOT yet binding law". But this is not verified and must not be asserted.

**Consequence:** this blocks Phase D *content*. Per instruction, Phase D lands as
**schema support only** (an optional `tr_annotation` field), with no Turkish
regulatory content asserted. Re-run this item from a network that can reach
resmigazete.gov.tr.

## 8. ISO 42001 "~60–70% coverage" — UNRESOLVED as a figure

- **Checked:** 2026-08-30
- **Sources:** ISMS.online, *ISO 42001 gap analysis for EU AI Act* —
  <https://www.isms.online/frameworks/iso-42001/iso-42001-gap-analysis-for-eu-ai-act-compliance/>;
  A-LIGN; Vanta ISO 42001 / EU AI Act collections.

**The 60–70% figure is UNRESOLVED.** No authoritative source states it. It is a
practitioner estimate and must be presented as indicative only, or dropped. It must
not appear as a catalog fact.

**The qualitative claim is CONFIRMED**, and is the part worth keeping:

- ISO/IEC 42001 does **not** cover the full set of AI Act quality-management
  requirements — CEN-CENELEC JTC 21 is developing prEN 18286 precisely to fill that
  gap.
- The two measure **different risk subjects**: Article 9 concerns risk to the
  health, safety and fundamental rights of persons *external* to the provider,
  while ISO/IEC 42001 manages risk *to the organisation*.
- ISO 42001 certification is an **organisational signal, never a legal presumption
  of conformity**.

## 9. Art. 99(6) SME penalty inversion — CONFIRMED

- **Checked:** 2026-08-30
- **Source:** Article 99, EU AI Act —
  <https://artificialintelligenceact.eu/article/99/>; AI Act Service Desk (European
  Commission) — <https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-99>

**Conclusion.** Confirmed at Regulation level. Article 99(6): for SMEs including
start-ups, each fine is capped at "the percentages or amount referred to in
paragraphs 3, 4 and 5, **whichever thereof is lower**" — the exact inverse of the
"whichever is higher" rule applying to everyone else.

The tiers are confirmed as the roadmap states: €35M/7% (Article 5), €15M/3% (most
other breaches including Article 50 and GPAI), €7.5M/1% (misleading information to
authorities).

**UNRESOLVED per client:** how each Member State has implemented its penalty regime
under Article 99(1). The Regulation-level rule is uniform; national implementation
is not, and is a per-engagement research item.

## 10. 2 Aug 2030 public-authority legacy deadline — CONFIRMED

- **Checked:** 2026-08-30
- **Source:** Article 111, EU AI Act —
  <https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-111> (Commission AI
  Act Service Desk); <https://artificialintelligenceact.eu/article/111/>

**Conclusion.** Confirmed. Providers and deployers of high-risk AI systems intended
to be used by public authorities must comply by **2 August 2030**, and — unlike the
general legacy route — this applies regardless of whether the system has undergone
significant change.

Two refinements to the roadmap, both worth carrying into Phase B:

- **Annex X large-scale IT systems** placed on the market before 2 August 2027 have
  until **31 December 2030** — a distinct deadline the roadmap did not record.
- The **general** legacy rule is narrower than "relief until 2 Aug 2027": operators
  of other high-risk systems placed on the market before 2 August 2026 are caught
  only if the system undergoes **significant design changes** after that date.

---

## Additional verifications

Not on the roadmap's list, but verified because Phase A controls cite them directly.

### Regulation (EU) 2026/1744 — CONFIRMED

Regulation of 8 July 2026 amending Regulations (EU) 2024/1689, (EU) 2018/1139 and
(EU) 2023/1230. Published in the OJ **24 July 2026**; in force **27 July 2026**.
Amends rather than replaces the AI Act. Source (primary):
<https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng>

### Article 50 Transparency Guidelines — CONFIRMED, citable

**C(2026) 5054 final, Brussels, 20 July 2026.** This is a precise, quotable
citation and is used in `regulatory_mapping.json` for A3, A4, A5 and A11.
Source (primary): [Guidelines on the implementation of the transparency obligations
for certain AI systems under Article 50](https://ai-act-service-desk.ec.europa.eu/sites/default/files/2026-07/guidelines_on_the_implementation_of_the_transparency_obligations_for_certain_ai_systems_under_article_50_of_the_ai_act_bzptwqhk0ikg1dtlddap41psfy_131215.pdf)

The four categories are confirmed as the roadmap describes: (1) direct interaction —
provider; (2) synthetic content marking — provider; (3) emotion recognition /
biometric categorisation notice — deployer; (4) deepfakes and AI-generated
public-interest text — deployer.

### Article 50(4) editorial carve-out — CONFIRMED verbatim

This is the wording A5's carve-out branch is built on. The disclosure obligation
does not apply where the AI-generated text

> "has undergone a process of human review or editorial control and where a natural
> or legal person holds editorial responsibility for the publication of the
> content."

Two conditions, **both** required: a review process *and* an identified person
holding editorial responsibility. A5 tests for evidence of both. Also confirmed:
the artistic/creative/satirical/fictional limitation (disclosure in a manner not
hampering enjoyment of the work) and the law-enforcement authorisation exception.
Source (primary): [Commission Article 50 FAQ](https://digital-strategy.ec.europa.eu/en/faqs/transparency-obligations-under-article-50-ai-act)

### Article 50(2) marking grace period — CONFIRMED

Regulation (EU) 2026/1744 provides "a transitional period of four months for
providers who have already placed their systems on the market before the 2 August
2026" — i.e. **2 December 2026**, as the roadmap states. This is A7's activation
date. Source (primary): EUR-Lex text of Reg. (EU) 2026/1744.

---

## Practitioner input — not a regulatory source

Entries below are **expert input, not verified regulatory facts.** They record
where a practitioner's reading has calibrated an *evidence threshold* — what we
require before treating something as evidenced. They establish nothing about
what the law says, they carry no verification grade, and **nothing here becomes
a citation in `regulatory_mapping.json`.** The citation rules above are
unaffected: a hardcoded reference still needs a CONFIRMED primary source.

The distinction matters because the two are easy to conflate. A practitioner
saying "I would want to see X before I accepted that claim" is guidance about
sufficiency of evidence. It is not authority for a proposition of law, and
recording it in the same table as a verified Article number would make it look
like one.

### Article 50(4) carve-out — item-level accountability

- **Recorded:** 2026-08-30
- **Source:** practitioner exchange with EU legal counsel, 30 Aug 2026
- **Nature:** expert input informing evidence thresholds — **not** a regulatory
  source, and not a citation basis
- **Underlying legal text:** unchanged; see
  [Article 50(4) editorial carve-out](#article-504-editorial-carve-out--confirmed-verbatim),
  which remains the CONFIRMED verbatim basis for A5

**The calibration.** Counsel's point was about what the second statutory
condition actually requires in evidence. Article 50(4) places editorial
responsibility on a person holding it *for the publication of the content* — so
the evidence attaches to each published item, not to the publishing operation.
Two consequences we had not drawn sharply enough:

1. **Stop-authority.** A named reviewer who could comment or advise, but could
   not withhold the item, does not hold editorial responsibility for its
   publication. Naming such a person does not evidence the condition.
2. **Per-item entries.** A documented process, or a system-level spot-check of a
   sample, establishes the process and nothing about accountability for any
   individual item. Gaps revert the claim to unevidenced for the items they
   cover; systemic gaps also undermine the Q1 process claim, since a process not
   followed is not in force.

**What changed as a result.** Evidence thresholds only — the control's meaning,
its Article reference and its catalog wording are untouched, and
`assessment_template.json` is not modified by this calibration:

- `products/article50-quick-check/RUNBOOK.md` Step 5 — restructured as an
  explicit two-question test (Q1 system-level, Q2 item-level), with the rule
  that a claimed carve-out with a named editor is NEEDS-EVIDENCE and never PASS
  from outside.
- `products/article50-quick-check/findings-note-template.{en,tr}.md` §3 — the
  condition table became the two-question table, plus standard wording for the
  new outcome: *"Control exists, item accountability not evidenced."*
- `compliance/editorial-review-log.md` — new; the guidance and the client
  template for the per-item log, both stating the stop-authority requirement and
  the per-item entry requirement.

**Limits of this entry.** One practitioner's reading, recorded as such. It
raises the bar we apply to evidence, which is the safe direction to move in — a
client assessed under it is told they need more, not less. It should not be
cited to a client as an authority, and it does not license any statement about
what Article 50(4) requires beyond the CONFIRMED verbatim text.

### Article 50(4) carve-out — the log begins with a scope entry

- **Recorded:** 2026-09-01
- **Source:** practitioner exchange with EU legal counsel, 1 Sep 2026
  (follow-up to the 30 Aug exchange above)
- **Nature:** expert input informing evidence thresholds — **not** a regulatory
  source, and not a citation basis
- **Underlying legal text:** unchanged; see
  [Article 50(4) editorial carve-out](#article-504-editorial-carve-out--confirmed-verbatim)

**The calibration.** An editorial review log's first entry must be a scope
statement — start date, what the log covers, and why it begins there — never
its first item. Without it, the log's silence is ambiguous: an item with no
entry could be a gap, could predate the process, or could be out of scope, and
the log cannot say which. The scope entry bounds the claim explicitly and makes
the NEEDS-EVIDENCE status of pre-start items a recorded fact rather than an
inference.

**What changed as a result.** Evidence thresholds only, as before —
`assessment_template.json` and the control catalog are untouched:

- `compliance/editorial-review-log.md` — new §3.3 stating the scope-entry rule
  for assessment, and the same rule added to the §5 client template.
- Site repo `cynify-trust-guardian:compliance/editorial-review-log.md` — scope
  statement added as entry #1: start date 30 Aug 2026, coverage (AI-assisted
  published content on cynify.io: blog, service pages, notices), and the
  NEEDS-EVIDENCE status of items published before the start date.

**Limits of this entry.** Same as the entry above: one practitioner's reading,
raising the evidence bar in the safe direction. Not an authority to cite to a
client, and no statement about what Article 50(4) requires beyond the
CONFIRMED verbatim text.

### Article 50(4) carve-out — scope entry splits into "Covers" and "Kept since"

- **Recorded:** 2026-09-01
- **Source:** practitioner exchange with EU legal counsel, 1 Sep 2026 —
  refinement within the same exchange as the scope-entry calibration above
- **Nature:** expert input informing evidence thresholds — **not** a
  regulatory source, and not a citation basis
- **Underlying legal text:** unchanged; see
  [Article 50(4) editorial carve-out](#article-504-editorial-carve-out--confirmed-verbatim)

**The calibration.** The scope entry must carry **two separate fields**, not
one sentence: **Covers** (what the log records) and **Kept since** (the date
from which entries have been maintained). They must be separate because they
fail differently: coverage can be tested and corrected against the
publication record at any time, while the Kept-since date fixes the start of
the retention clock and cannot be reconstructed later — attested after the
fact, it is just a claim.

**What changed as a result.** Evidence thresholds only, as before:

- `compliance/editorial-review-log.md` §3.3 — the scope-entry rule now
  requires the two named fields, with the failure-mode rationale; §5 client
  template updated to match.
- Site repo `cynify-trust-guardian:compliance/editorial-review-log.md` —
  entry #1 restructured into **Covers** / **Kept since** (30 August 2026)
  plus the why-it-begins-there statement.

**Limits of this entry.** As above: one practitioner's reading, recorded as
such, raising the evidence bar in the safe direction. Not an authority to
cite to a client, and no statement about what Article 50(4) requires beyond
the CONFIRMED verbatim text.

### Article 26 deployer readiness — evidence cannot be created retroactively

- **Recorded:** 2026-09-01
- **Source:** EU legal counsel, LinkedIn, 1 Sep 2026 — informs evidence
  thresholds, **not** a regulatory citation
- **Nature:** expert input informing evidence thresholds — not a regulatory
  source, and not a citation basis
- **Underlying legal text:** not re-verified by this entry. Article 26, Annex
  III and the 2 December 2027 applicability date all remain subject to the
  citation rules above: any hardcoded reference the implementation ships needs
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
version bump, `assessment_template.json` and `regulatory_mapping.json`
untouched:

- `docs/regulatory/BACKLOG.md` — new "Deployer Readiness (Article 26)"
  section: four controls dep_01–dep_04 (all EVIDENCE, readiness-status,
  `activates_on: 2027-12-02`), the Horizon note on the deferral not deferring
  evidence, and a TR annotation hook (dep_01/dep_02 as `Action-Plan-policy`
  candidates for the public-sector algorithmic impact assessment).
- Implementation scheduled after 6 September 2026.

**Limits of this entry.** As above: one practitioner's reading, recorded as
such, raising the evidence bar in the safe direction. Not an authority to cite
to a client, and no statement about what Article 26 requires beyond what a
CONFIRMED source will support at implementation time.

### Turkish AIA ↔ Article 27 FRIA — versioning duty in the superset + annex structure

- **Recorded:** 2026-09-03
- **Source:** EU legal counsel, LinkedIn, 3 Sep 2026 — informs evidence
  thresholds, **not** a regulatory citation
- **Nature:** expert input informing evidence thresholds — not a regulatory
  source, and not a citation basis
- **Underlying legal text:** not re-verified by this entry. Article 35(11)
  GDPR, Article 27(3) and the Turkish AIA sources remain subject to the
  citation rules above: any hardcoded reference the implementation ships
  needs a CONFIRMED primary source first.

**The calibration.** The superset + annex structure for the Turkish
public-sector AIA and the Article 27 FRIA keeps two documents with different
review rhythms in one file. DPIA re-review is **event-driven** — Article
35(11) GDPR, review on change of the risk — while the FRIA is
**decision-driven**: it attaches to the deployment decision, and carries an
external consequence the DPIA does not, since the results are notified to the
market surveillance authority (Article 27(3)). One file, two clocks: the
annex can age silently while the base keeps being revised. Recommendation
adopted: a change log at the front of the document, recording per version the
layer touched, the date, and the oversight assignment that version relies on.

**What changed as a result.** Specification only — no engine code, no tests,
no catalog change, no version bump:

- `docs/regulatory/BACKLOG.md` Phase D — new "Turkish AIA ↔ Article 27 FRIA —
  superset + annex" subsection: the front-matter change log with its fixed
  per-version header, and the "annex may be stale" rule (annex whose last
  trigger date is older than the base document's is flagged in the report).
- Implementation remains scheduled after 6 September 2026.

**Limits of this entry.** As above: one practitioner's reading, recorded as
such, raising the evidence bar in the safe direction. Not an authority to
cite to a client, and no statement about what Article 27 or Article 35 GDPR
requires beyond what a CONFIRMED source will support at implementation time.

### Turkish AIA ↔ Article 27 FRIA — notification enum and provider-documentation trigger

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

- `docs/regulatory/BACKLOG.md` Phase D — the change-log header amended to the
  closed enum, the "provider documentation version relied on" column added,
  and the provider-documentation trigger rule recorded with its dep_04
  cross-reference.
- Implementation remains scheduled after 6 September 2026.

**Limits of this entry.** As above: one practitioner's reading, recorded as
such, raising the evidence bar in the safe direction. Not an authority to
cite to a client, and no statement about what Article 27 or Article 26
requires beyond what a CONFIRMED source will support at implementation time.

---

## Items to re-check on the next pass

| Item | Trigger | Why |
|---|---|---|
| 7 — Turkish operational detail | Network able to reach resmigazete.gov.tr | Blocks all Phase D content |
| 1 — 2 Dec 2026 application date | Full applicability Article of Reg. 2026/1744 | Currently *secondary* grade only |
| 5 — MSA designation | Commission list updated past 26 Sep 2025 | Official list is stale |
| 6 — prEN 18286 | Any OJEU citation | Would enable presumption flags (Phase C) |
| 4 — CoP signatories | Any quotation in client-facing copy | Rolling figure |
