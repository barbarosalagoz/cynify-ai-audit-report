# EU AI Act Audit Methodology — State of Play (Late August 2026) and Phased Control-Catalog Roadmap

> Source of truth for the Cynify audit engine's regulatory catalog expansion.
> Produced 30 Aug 2026 from a multi-source research pass. Facts flagged in
> "Verify before building" MUST be checked against official sources before
> being hardcoded into regulatory_mapping.json.

## Legal baseline (post-Digital Omnibus)

Digital Omnibus on AI = Regulation (EU) 2026/1744, published OJ 24 Jul 2026, in force 27 Jul 2026. Amends (does not replace) Regulation (EU) 2024/1689. Risk architecture, GPAI track, conformity-assessment regime unchanged.

| Cluster | Legal basis | Status (late Aug 2026) | Date |
|---|---|---|---|
| AI literacy | Art. 4 | Applicable (Omnibus softened "ensure" → "take measures to support") | since 2 Feb 2025 |
| Prohibited practices | Art. 5 | Applicable | since 2 Feb 2025 |
| New prohibitions (NCII "nudifiers"; CSAM generation/manipulation) | Art. 5 (amended) | Future | 2 Dec 2026 |
| GPAI model obligations | Arts. 51–56 | Applicable; enforcement live | rules 2 Aug 2025; enforcement 2 Aug 2026; legacy models 2 Aug 2027 |
| Transparency | Art. 50 | Applicable | since 2 Aug 2026 |
| Machine-readable marking, generative systems pre-dating 2 Aug 2026 | Art. 50(2) | Grace period | until 2 Dec 2026 |
| High-risk stand-alone (Annex III) | Arts. 8–27 | Deferred (fixed date, not conditional) | 2 Dec 2027 |
| High-risk embedded (Annex I) | Arts. 8–27 | Deferred | 2 Aug 2028 |
| Legacy high-risk used by public authorities | Art. 111 route | Deferred | 2 Aug 2030 (VERIFY) |
| Penalties framework | Art. 99 | Applicable | since 2 Aug 2025 |

Penalties (Art. 99): €35M/7% (Art. 5) · €15M/3% (most other breaches incl. Art. 50, GPAI) · €7.5M/1% (misleading info to authorities) — each the HIGHER of sum/percentage, except SMEs where the LOWER applies. Art. 99(7) lists ten mitigating factors rewarding documented compliance and voluntary correction — this is the evidentiary value proposition of an audit.

Other Omnibus changes to reflect: "safety component" clarification (assist/optimise-only systems not auto-captured if failure creates no health/safety risk; machinery removed from full high-risk set pending separate legislation); SME/SMC relief (simplified tech docs, proportionate QMS, mitigated penalties, sandbox priority); AI Office powers extended (GPAI-based systems, DSA VLOP-integrated systems); single conformity-assessment application across AI Act + sectoral law; Art. 111 grandfathering (non-GPAI systems pre-dating application: relief until 2 Aug 2027 unless significantly changed; NO transitional exception for Art. 5; none for GPAI models).

## Official guidance to test against

- Guidelines on prohibited practices (Commission, 4 Feb 2025): cumulative-conditions test per prohibition; primary interpretive reference for A2.
- Guidelines on AI system definition (6 Feb 2025): scoping/triage.
- Art. 4 AI Literacy Q&A + Living Repository (AI Office): literacy is role-contextual; single onboarding video insufficient; documentation expected; repository replication grants NO presumption. Art. 26 separately requires trained overseers for high-risk deployers.
- Art. 50 Transparency Guidelines (adopted 20 Jul 2026): four categories — (1) direct interaction (provider), (2) synthetic content marking (provider), (3) emotion recognition/biometric categorisation notice (deployer), (4) deepfakes + AI-generated public-interest text labelling (deployer). Carve-outs: assistive/standard editing not substantially altering input; law-enforcement authorisation; personal non-professional use; scientific R&D. Open-source systems NOT exempt. Content generated and published before 2 Aug 2026 needs no retroactive label; generated before but published after → label.
- Code of Practice on Transparency of AI-Generated Content: voluntary; ~190 signatories by end-Jul 2026 (VERIFY current count); Commission position: no single marking technique suffices → multi-layered baseline (metadata + watermark + provenance).
- GPAI Code of Practice (10 Jul 2025): 26 full signatories; xAI safety-chapter-only; Meta declined.
- High-risk classification guidelines: still pending as of mid-2026 — track; refine B1 when published.

## Standards & frameworks

- CEN-CENELEC JTC 21 under M/593 as amended by M/613 (request expires 28 Feb 2027). Oct 2025 "exceptional package" targets prioritised deliverables Q4 2026. NOTHING cited in OJEU yet → NO presumption of conformity from any standard today. prEN 18286 most advanced (Approval stage) — likely first citation. Controls must distinguish "aligned to draft" (readiness evidence) from "presumption of conformity" (only after OJEU citation).
- ISO/IEC 42001:2023 = certifiable AIMS de facto baseline (cert bodies per ISO/IEC 42006:2025; AWS, Anthropic, Microsoft certified). Practitioner estimate: ~60–70% coverage of an AI Act programme (indicative, not official). Related: ISO/IEC 23894 (risk), 42005 (impact assessment).
- NIST AI RMF crosswalks widely published (e.g. Art. 9/10 ↔ Govern/Map/Manage ↔ ISO 42001 Cl. 6/8/9; Art. 17 ↔ Govern 2.1/4.2–4.3; Art. 73 ↔ Govern 4.3 ↔ A.8.4). Pattern: one unified control library, evidence collected once, mapped three ways.
- Open tools worth mapping: COMPL-AI (LLM benchmark vs Act, on UK AISI Inspect), capAI, Z-Inspection, Holistic AI open tools. Platforms: Credo AI (most Act-specific policy packs), Holistic AI, Vanta, OneTrust, Trail, Luminos, appliedAI.

## Enforcement reality (critical for honest marketing)

- Complaint + whistleblower channels live since 2 Aug 2026. MSAs can demand correction within ≤15 working days, fine, order withdrawal.
- Designation lagging: 8/27 single contact points as of Mar 2026 (EPRS briefing 18 Mar 2026). Germany → Bundesnetzagentur; Spain → AESIA (16 practical guides); Ireland → ~15-authority model.
- **NO publicly confirmed monetary fines as of late Aug 2026.** The "€47M first fines" and "CNIL 14 credit-scoring investigations" stories circulating on SEO blogs are unverified/fabricated and legally implausible (high-risk obligations deferred). NEVER cite them. CNIL's real 2026 priorities: recruitment, electoral register, sports federations (press release 3 Apr 2026); May 2026 creditworthiness *recommendation* is guidance, not enforcement.
- Inventory (A1) is not a strict legal requirement under Art. 5/50 — position it as the defensible baseline needed to answer an MSA within 15 working days, and as an Art. 99(7) mitigation asset.
- Market: Big 4 readiness = 3–6 months, mid-six figures; boutiques = 2–4 weeks, ~$25k–75k. Cynify's slot: deterministic, evidence-grounded, trilingual, between Big 4 price and generic scanners, with outside-in quick check as lead product.

## Türkiye layer

- AI Action Plan 2026–2030 (Presidential Circular 2026/9, Resmî Gazete No. 33344, 18 Aug 2026; "Fark Et, İstifade Et, Üret, Yönet", 16 priority actions). Governance content: graduated obligations — checklists (low risk), short-form Algorithmic Impact Assessment (medium), extended AIA + public Model Cards + technical files (high-impact: health, education, employment, social benefits, credit scoring, biometrics, law enforcement/justice, children/vulnerable). National AI Ethics Board; sandboxes in ≥5 sectors; audit tooling. Policy commitments, NOT yet binding law (VERIFY operational detail against Resmî Gazete text).
- Parliament: Bill 2/2234 (horizontal AI law: risk classes, high-risk registration, internal audit, turnover fines, National AI Registry) + Bill 2/3358 (unlabelled AI content → TCK 217/A, deepfake takedowns). Mar 2026 commission report recommends national AI authority. None binding yet; slow progress.
- KVKK (Law 6698) binding TODAY: AI recommendations (privacy by design, minimisation, lawful basis for training data), sectoral guidance, 2026 Agentic AI guidance (derived/inferred data = personal data; accountability allocation across multi-agent architectures; accuracy as lawfulness requirement).
- Türkiye→EU sellers: EU AI Act applies now via extraterritorial reach (output used in EU). Dual-annotation convergence points: transparency/labelling, human oversight, risk/impact assessment, data governance, documentation, public-sector AIA.

## Phased control-catalog roadmap

Design principles: deterministic PASS / FAIL / N-A / NEEDS-EVIDENCE verdicts; every control cites article/guidance/standard; each flagged [OUTSIDE-IN] (no client system access — powers quick check) or [EVIDENCE]; severity derived per engine convention, with Art. 99 tier stored as metadata.

### Phase A — enforceable now (ship first; paid core)

| ID | Tests | Evidence | Pass/Fail logic | Source | Access |
|---|---|---|---|---|---|
| A1 | AI system inventory exists & current | Register: system, model, purpose, role, tier | FAIL if absent/incomplete | implied by Art. 5/50; Art. 99(7) mitigation | EVIDENCE |
| A2 | Art. 5 prohibited-use scan (8 cats; +2 on 2 Dec 2026) | Inventory + use descriptions | FAIL if cumulative conditions met w/o valid exception | Art. 5; Guidelines 4 Feb 2025 | EVIDENCE (partial OUTSIDE-IN for public systems) |
| A3 | Interaction disclosure present & timely | Live UI first-contact state | FAIL if user not informed pre-first-exchange and not otherwise obvious | Art. 50(1); Guidelines 20 Jul 2026 | OUTSIDE-IN |
| A4 | Deepfake/synthetic media labelling | Published content sample | FAIL if unlabelled at first exposure | Art. 50(4) | OUTSIDE-IN |
| A5 | AI-generated public-interest text labelling | Published articles | FAIL if unlabelled w/o evidenced editorial carve-out | Art. 50(4) | OUTSIDE-IN |
| A6 | Machine-readable marking readiness | Provider technical description | PASS if multi-layered (metadata+watermark+provenance); NEEDS-EVIDENCE if single-technique | Art. 50(2); Transparency CoP | EVIDENCE |
| A7 | Marking grace-period timing | Market-placement date | pre-2 Aug 2026 generative → deadline 2 Dec 2026; else immediate | Art. 50(2) + Omnibus | EVIDENCE |
| A8 | Emotion/biometric categorisation notice | Deployment description | FAIL if exposed persons uninformed | Art. 50(3) | EVIDENCE |
| A9 | Deployer preserves provider watermarks | Front-end config | FAIL if suppressed | Art. 50 | EVIDENCE |
| A10 | AI literacy measures documented | Training records, role mapping, dates, versions | PASS if role-contextual & documented; FAIL if single video/none | Art. 4 (softened); Q&A + Living Repository | EVIDENCE |
| A11 | Art. 50 decision file / carve-out justification | Written rationale per system | FAIL if exception claimed w/o documented basis | Art. 50 carve-outs; Guidelines | EVIDENCE |

Outside-in quick check product = A2(partial) + A3 + A4 + A5 on public surfaces only.

Reconciliation with existing work: A50-T1 → A3 (timing logic absorbed); A50-D1 → A11; A50-E1 → A5's carve-out branch.

### Phase B — high-risk readiness (build now, sell as readiness; 2 Dec 2027 / 2 Aug 2028)

B1 classification triage (Art. 6 + Annexes + Omnibus safety-component clarification; deterministic decision tree → HIGH-RISK/NOT/NEEDS-REVIEW) · B2 risk management system (Art. 9) · B3 data governance (Art. 10) · B4 technical documentation vs Annex IV 8 sections (Art. 11) · B5 logging (Art. 12) · B6 human oversight + trained overseers (Arts. 14, 26) · B7 accuracy/robustness/cybersecurity metrics (Art. 15) · B8 QMS, SME-proportionate (Art. 17) · B9 registration + conformity readiness (Arts. 16–27, 43, 47–49) · B10 post-market monitoring + incident reporting plan (Arts. 72–73) · B11 FRIA where applicable (Art. 27). All EVIDENCE.

### Phase C — crosswalks

Per Phase B control, store: AI Act article ↔ ISO/IEC 42001 clause/Annex A ↔ NIST AI RMF function ↔ prEN 18286 draft clause (flag: "no OJEU presumption yet"). ISO 42001 cert = organisational signal, NOT legal presumption.

### Phase D — Türkiye dual annotation

KVKK annotation (binding now) on A2, A3, A8, B3, B6. Action Plan annotation (policy; public-sector clients) on B1/B11 (AIA tiers, Model Cards, tech files) and A4/A5 (pending TCK 217/A). "TR-pending" flag on controls that become binding if Bill 2/2234 passes.

### Update triggers

1. 2 Dec 2026: add two new Art. 5 sub-controls to A2; flip A6/A7 readiness → enforceable.
2. OJEU citation of prEN 18286: re-baseline B controls; enable presumption flags.
3. Commission high-risk classification guidelines: refine B1 tree.
4. Bill 2/2234 enactment: promote TR-pending annotations to binding.

## Verify before building

1. Exact renumbered Art. 5 sub-paragraphs for NCII/CSAM prohibitions — check consolidated text on EUR-Lex before hardcoding citations.
2. Reported 2 Feb 2027 watermark-detection interoperability requirement under Art. 50(2) — verify against final CoP/Guidelines before A6 sub-logic.
3. Enforcement claims: re-check official Commission/MSA sources; treat "€47M fines" / "CNIL 14 investigations" as fabricated.
4. Transparency CoP signatory count/list — rolling updates; confirm on Commission page before quoting.
5. MSA designation status per client target market — IAPP directory / Commission list.
6. prEN 18286 / JTC 21 current stage before any presumption claim.
7. Turkish AIA/Model Card operational detail vs Resmî Gazete 18 Aug 2026 No. 33344 text.
8. ISO 42001 ~60–70% coverage = practitioner estimate; present as indicative only.
9. Art. 99(6) SME inversion in the client's Member State implementation.
10. 2 Aug 2030 public-authority legacy deadline — confirm in consolidated Reg. 2026/1744 text.
