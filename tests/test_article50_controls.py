"""Phase A EU AI Act control-catalog tests (A1-A11).

Covers the four properties the Phase A controls are relied on for:

  1. Verdict logic -- which answers become findings, at which severity,
     through the same deterministic path every other control uses.
  2. Citation integrity -- a displayed article reference is always
     counsel-reviewed; anything else resolves to REQUIRES_REVIEW rather
     than to an invented article number.
  3. Date activation -- a control that is not yet law is dormant, and the
     2 Dec 2026 flip is data rather than a code branch.
  4. The OUTSIDE_IN group -- the subset the Article 50 Quick Check sells,
     derived from the catalog itself.

Unlike the synthetic conftest fixtures, most of these load the REAL
shipped catalog from the repo root, because the point is to assert facts
about what we actually ship to clients.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from cynify_engine.applicability import QuestionState, classify
from cynify_engine.findings import derive_findings
from cynify_engine.i18n import category_description
from cynify_engine.jobs import build_report_snapshot
from cynify_engine.models import (
    AccessMode,
    ApplicabilityStatus,
    AssessmentSnapshot,
    AssessmentTemplate,
    CategoryTemplate,
    ExposureLevel,
    PenaltyTier,
    QuestionTemplate,
    RegulatoryFramework,
    RegulatoryMappingSnapshot,
    RegulatoryReference,
    Response,
    SUPPORTED_LOCALES,
    ReviewStatus,
    VerificationStatus,
)
from cynify_engine.narrative import build_prompt
from cynify_engine.regulatory import MappingStatus, resolve_category_mapping
from cynify_engine.scoring import score_assessment

REPO_ROOT = Path(__file__).resolve().parent.parent

# The 2 Dec 2026 activation date, in one place. Both the catalog and these
# tests must agree on it; test_activation_date_matches_catalog pins that.
NEW_PROHIBITIONS_DATE = date(2026, 12, 2)
BEFORE_ACTIVATION = date(2026, 8, 30)
AFTER_ACTIVATION = date(2026, 12, 2)

# Phase A controls as shipped, keyed by their roadmap ID.
PHASE_A_CONTROLS = {
    "A1": ("ai_tool_inventory", "inv_08"),
    "A2": ("policy_governance", "pol_09"),
    "A2-outside-in": ("policy_governance", "pol_10"),
    "A2-new-prohibitions": ("policy_governance", "pol_11"),
    "A3": ("ai_act_transparency", "trn_01"),
    "A4": ("ai_act_transparency", "trn_02"),
    "A5": ("ai_act_transparency", "trn_03"),
    "A6": ("ai_act_transparency", "trn_04"),
    "A7": ("ai_act_transparency", "trn_05"),
    "A7-post-grace": ("ai_act_transparency", "trn_06"),
    "A8": ("ai_act_transparency", "trn_07"),
    "A9": ("ai_act_transparency", "trn_08"),
    "A10": ("training_awareness", "tra_08"),
    "A11": ("ai_act_transparency", "trn_09"),
}

OUTSIDE_IN_EXPECTED = ["pol_10", "trn_01", "trn_02", "trn_03"]


# ---------------------------------------------------------------------------
# Fixtures over the real shipped catalog
# ---------------------------------------------------------------------------


def _load_root(name: str) -> dict:
    with (REPO_ROOT / name).open("r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def catalog() -> AssessmentTemplate:
    return AssessmentTemplate.model_validate(_load_root("assessment_template.json"))


@pytest.fixture
def catalog_mapping() -> RegulatoryMappingSnapshot:
    return RegulatoryMappingSnapshot.model_validate(_load_root("regulatory_mapping.json"))


def _assessment(responses: list[Response], audit_date: date = BEFORE_ACTIVATION) -> AssessmentSnapshot:
    return AssessmentSnapshot(
        assessment_id="asmt_a50",
        org_id="org_a50",
        client_name="Test Client",
        audit_date=audit_date,
        template_id="cynify_ai_usage_risk_audit",
        # Read from the catalog rather than pinned: a version bump is a
        # routine catalog event and must not require editing every test.
        template_version=_load_root("assessment_template.json")["template_version"],
        responses=responses,
    )


# ---------------------------------------------------------------------------
# 1. Catalog integrity
# ---------------------------------------------------------------------------


def test_every_phase_a_control_is_present(catalog):
    index = catalog.question_index()
    for roadmap_id, (category_id, question_id) in PHASE_A_CONTROLS.items():
        assert category_id in index, f"{roadmap_id}: category {category_id} missing"
        assert question_id in index[category_id], f"{roadmap_id}: {question_id} missing from {category_id}"


def test_article_50_category_is_trilingual(catalog):
    """Category names ship translated in the template; the model never
    translates them at run time (translate-don't-regenerate)."""
    category = next(c for c in catalog.categories if c.category_id == "ai_act_transparency")
    assert set(category.name) == {"en", "tr", "fr"}
    assert len(set(category.name.values())) == 3, "a locale is duplicating another's text"
    # Glossary rules: TR uses "yapay zekâ" and "Madde N"; FR lowercases "article N".
    assert "yapay zekâ" in category.name["tr"].lower()
    assert "Madde 50" in category.name["tr"]
    assert "article 50" in category.name["fr"]


def test_catalog_and_mapping_still_load_and_resolve(catalog, catalog_mapping):
    mapping = resolve_category_mapping(catalog, catalog_mapping, "ai_act_transparency")
    assert mapping.status(RegulatoryFramework.EU_AI_ACT) == MappingStatus.RESOLVED
    assert any("Art. 50" in ref for ref in mapping.refs(RegulatoryFramework.EU_AI_ACT))


# ---------------------------------------------------------------------------
# 2. The OUTSIDE_IN group -- the Quick Check's scope
# ---------------------------------------------------------------------------


def test_outside_in_group_is_exactly_the_quick_check_scope(catalog):
    """A2-partial + A3 + A4 + A5, per the roadmap. If this list changes,
    the Quick Check runbook's scope has changed with it and both must move
    together."""
    found = [q.question_id for _, q in catalog.questions_by_access(AccessMode.OUTSIDE_IN)]
    assert found == OUTSIDE_IN_EXPECTED


def test_outside_in_group_excludes_controls_not_yet_in_force(catalog):
    """A Quick Check run today must not scope in an obligation that does
    not yet apply."""
    before = [q.question_id for _, q in catalog.questions_by_access(AccessMode.OUTSIDE_IN, as_of=BEFORE_ACTIVATION)]
    assert before == OUTSIDE_IN_EXPECTED
    assert all(q.is_active(BEFORE_ACTIVATION) for _, q in catalog.questions_by_access(AccessMode.OUTSIDE_IN))


def test_evidence_is_the_default_access_mode(catalog):
    """Controls predating the access field must not silently become
    outside-in and leak into the Quick Check's scope."""
    evidence_ids = {q.question_id for _, q in catalog.questions_by_access(AccessMode.EVIDENCE)}
    assert "inv_01" in evidence_ids
    assert evidence_ids.isdisjoint(set(OUTSIDE_IN_EXPECTED))


# ---------------------------------------------------------------------------
# 3. Date activation -- pre / post 2 Dec 2026
# ---------------------------------------------------------------------------


def test_activation_date_matches_catalog(catalog):
    index = catalog.question_index()
    assert index["policy_governance"]["pol_11"].activates_on == NEW_PROHIBITIONS_DATE
    assert index["ai_act_transparency"]["trn_06"].activates_on == NEW_PROHIBITIONS_DATE


def test_controls_are_dormant_before_activation_and_live_after(catalog):
    index = catalog.question_index()
    for category_id, question_id in [("policy_governance", "pol_11"), ("ai_act_transparency", "trn_06")]:
        question = index[category_id][question_id]
        assert not question.is_active(BEFORE_ACTIVATION)
        assert not question.is_active(NEW_PROHIBITIONS_DATE - __import__("datetime").timedelta(days=1))
        assert question.is_active(AFTER_ACTIVATION)


def test_dormant_control_produces_no_finding_even_when_answered_no(catalog):
    """The obligation is what is dormant, not the client's diligence: an
    early 'no' on a control that is not yet law must not become a gap."""
    responses = [Response(category_id="policy_governance", question_id="pol_11", answer="no")]
    classifications = classify(catalog, _assessment(responses, audit_date=BEFORE_ACTIVATION))
    pol_11 = next(c for c in classifications if c.question_id == "pol_11")
    assert pol_11.state == QuestionState.NOT_YET_IN_FORCE

    findings = derive_findings(catalog, _assessment(responses, audit_date=BEFORE_ACTIVATION))
    assert not any(f.question_id == "pol_11" for f in findings)


def test_same_answer_becomes_a_finding_once_the_control_activates(catalog):
    """The identical assessment, moved past 2 Dec 2026, produces the
    finding. This is the whole point of the activation date being data."""
    responses = [Response(category_id="policy_governance", question_id="pol_11", answer="no")]

    before = derive_findings(catalog, _assessment(responses, audit_date=BEFORE_ACTIVATION))
    after = derive_findings(catalog, _assessment(responses, audit_date=AFTER_ACTIVATION))

    assert not any(f.question_id == "pol_11" for f in before)
    pol_11_finding = next(f for f in after if f.question_id == "pol_11")
    assert pol_11_finding.severity == ExposureLevel.HIGH
    assert pol_11_finding.basis == "no"


def test_dormant_control_does_not_depress_maturity(catalog, catalog_mapping):
    """A dormant control carries no weight, so a client is never scored
    down for an obligation that has not started."""
    responses = [Response(category_id="policy_governance", question_id="pol_09", answer="yes")]
    score = score_assessment(catalog, _assessment(responses, audit_date=BEFORE_ACTIVATION), catalog_mapping)
    governance = score.categories["policy_governance"]

    pol_11_component = next(c for c in governance.components if c.label == "pol_11")
    assert pol_11_component.weight == 1.5
    assert pol_11_component.contribution == 0.0
    assert "not yet in force" in pol_11_component.explanation.lower()

    # The decisive comparison: scoring the same assessment against a catalog
    # with pol_11 deleted outright gives the identical maturity. A dormant
    # control is therefore weightless in both the numerator and the
    # denominator -- it cannot drag a score down just by existing.
    without_pol_11 = AssessmentTemplate.model_validate(
        {
            **_load_root("assessment_template.json"),
            "categories": [
                {**c, "questions": [q for q in c["questions"] if q["question_id"] != "pol_11"]}
                for c in _load_root("assessment_template.json")["categories"]
            ],
        }
    )
    baseline = score_assessment(
        without_pol_11, _assessment(responses, audit_date=BEFORE_ACTIVATION), catalog_mapping
    )
    assert governance.maturity == baseline.categories["policy_governance"].maturity
    assert governance.coverage == baseline.categories["policy_governance"].coverage


def test_activation_is_read_from_audit_date_not_the_wall_clock(catalog):
    """Re-running a report for a past audit must reproduce that audit's
    verdicts, whatever today's date happens to be."""
    responses = [Response(category_id="policy_governance", question_id="pol_11", answer="no")]
    for audit_date, expect_finding in [(date(2026, 1, 1), False), (date(2027, 6, 1), True)]:
        findings = derive_findings(catalog, _assessment(responses, audit_date=audit_date))
        assert any(f.question_id == "pol_11" for f in findings) is expect_finding


# ---------------------------------------------------------------------------
# 4. Verdict logic -- PASS / FAIL / N-A / NEEDS-EVIDENCE
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "answer,expect_finding,expected_severity",
    [
        ("yes", False, None),  # PASS
        ("no", True, ExposureLevel.HIGH),  # FAIL
        ("partial", True, ExposureLevel.MEDIUM),  # NEEDS-EVIDENCE
        ("not_applicable", False, None),  # N-A
    ],
)
def test_verdict_paths_for_the_timing_control(catalog, answer, expect_finding, expected_severity):
    """A3 (trn_01) is the timing test -- the Article 50(5) control the whole
    Quick Check rests on. It must run through the same deterministic
    severity derivation as every other control, with no special-casing."""
    responses = [Response(category_id="ai_act_transparency", question_id="trn_01", answer=answer)]
    findings = derive_findings(catalog, _assessment(responses))
    matching = [f for f in findings if f.question_id == "trn_01"]

    assert bool(matching) is expect_finding
    if expect_finding:
        assert matching[0].severity == expected_severity


def test_unanswered_transparency_control_is_a_gap_not_a_verified_failure(catalog):
    """NEEDS-EVIDENCE: silence scores conservatively but is recorded as
    'not_assessed', never as a proven breach."""
    findings = derive_findings(
        catalog, _assessment([Response(category_id="ai_tool_inventory", question_id="inv_01", answer="yes")])
    )
    trn_09 = next(f for f in findings if f.question_id == "trn_09")
    assert trn_09.basis == "not_assessed"
    assert trn_09.severity == ExposureLevel.MEDIUM


def test_carve_out_control_answered_no_is_a_finding(catalog):
    """A5's carve-out branch: claiming the Article 50(4) editorial exemption
    without the evidence behind it lands as a finding like any other 'no'.
    The engine states the gap; it does not opine on the exemption."""
    responses = [Response(category_id="ai_act_transparency", question_id="trn_03", answer="no")]
    findings = derive_findings(catalog, _assessment(responses))
    trn_03 = next(f for f in findings if f.question_id == "trn_03")
    assert trn_03.severity == ExposureLevel.HIGH
    assert trn_03.basis == "no"


# ---------------------------------------------------------------------------
# 5. Citation integrity
# ---------------------------------------------------------------------------


def test_every_shipped_question_is_translated_into_every_locale(catalog):
    """The report prints question text verbatim to the client, so a missing
    translation is not a cosmetic gap -- it is English control questions under
    Turkish headings with Turkish verdicts.

    That shipped: the Turkish sample rendered all 68 of its control questions
    in English because question_text was a bare `str` with nowhere to put a
    translation. Structural validation passed the whole time, because a string
    is a string. This asserts the thing that actually matters."""
    for category in catalog.categories:
        for q in category.questions:
            missing = [loc for loc in SUPPORTED_LOCALES if loc not in q.question_text]
            assert not missing, f"{q.question_id} missing locale(s): {missing}"


def test_no_locale_merely_copies_the_english_question(catalog):
    """A dict with the English string repeated under every key satisfies the
    locale-coverage validator and renders exactly as badly as the bug did.
    Copying is the cheapest way to make this 'pass', so it is what the guard
    is aimed at."""
    for category in catalog.categories:
        for q in category.questions:
            english = q.question_text["en"]
            for locale in SUPPORTED_LOCALES:
                if locale == "en":
                    continue
                assert q.question_text[locale] != english, (
                    f"{q.question_id}[{locale}] is the English text verbatim -- untranslated"
                )
                assert q.question_text[locale].strip(), f"{q.question_id}[{locale}] is blank"


def test_localized_question_text_is_what_the_report_renders(catalog):
    """text() is the accessor the PDF builder calls; it must return the
    requested locale rather than silently falling back while a translation
    exists."""
    trn_03 = next(
        q for c in catalog.categories for q in c.questions if q.question_id == "trn_03"
    )
    assert trn_03.text("tr") == trn_03.question_text["tr"]
    assert trn_03.text("en") == trn_03.question_text["en"]
    assert trn_03.text("tr") != trn_03.text("en")
    # An unknown locale degrades to English rather than failing the job.
    assert trn_03.text("de") == trn_03.question_text["en"]


VERIFICATION_LOG = REPO_ROOT / "docs" / "regulatory" / "VERIFICATION_LOG.md"


def test_practitioner_input_is_quarantined_from_the_citation_basis():
    """Expert input that calibrates an evidence threshold is not authority for
    a proposition of law. Recorded in the verification log, it sits next to
    CONFIRMED primary-source findings and would be trivially misread as one --
    so the section has to say what it is not, in its own words."""
    text = VERIFICATION_LOG.read_text(encoding="utf-8")
    assert "## Practitioner input — not a regulatory source" in text
    section = text.split("## Practitioner input — not a regulatory source")[1]
    section = section.split("## Items to re-check")[0].lower()
    assert "expert input, not verified regulatory facts" in section
    assert "carry no verification grade" in section
    assert "regulatory_mapping.json" in section


def test_carve_out_calibration_left_the_catalog_wording_untouched(catalog):
    """The 30 Aug 2026 counsel exchange raised what we require as evidence, not
    what the control means. If it had edited the catalog question it would have
    been a report-comparability event and a citation change; it is neither."""
    trn_03 = next(
        q for c in catalog.categories for q in c.questions if q.question_id == "trn_03"
    )
    text = trn_03.text("en").lower()
    # Still the statutory two conditions, in the statute's own terms.
    assert "human review process" in text
    assert "editorial responsibility" in text
    # The evidence threshold lives in the product docs, not in the catalog.
    assert "stop publication" not in text


def test_no_displayed_reference_lacks_an_establishing_basis(catalog, catalog_mapping):
    """The core citation invariant: anything the report shows rests on one of
    the two accepted bases -- counsel sign-off, or the fact verified against
    a primary source. Everything else resolves to REQUIRES_REVIEW."""
    establishable = {
        r.article_ref
        for r in catalog_mapping.references
        if r.is_displayable
        and r.applicability_status
        in (ApplicabilityStatus.APPLICABLE, ApplicabilityStatus.POTENTIALLY_APPLICABLE)
    }
    for category in catalog.categories:
        mapping = resolve_category_mapping(catalog, catalog_mapping, category.category_id)
        for shown in mapping.refs(RegulatoryFramework.EU_AI_ACT):
            assert shown in establishable, (
                f"{category.category_id} displays reference {shown!r} with no establishing basis"
            )


def test_new_references_claim_source_verification_not_counsel_review(catalog_mapping):
    """Counsel has not signed these off. Claiming counsel_reviewed would be
    the same unevidenced assertion the engine refuses from clients."""
    new_control_ids = {"pol_09", "pol_10", "pol_11", "tra_08"} | {f"trn_0{n}" for n in range(1, 10)}
    new_refs = [r for r in catalog_mapping.references if r.control_id in new_control_ids]
    assert len(new_refs) == 13

    verified = [r for r in new_refs if r.verification_status == VerificationStatus.PRIMARY_SOURCE_VERIFIED]
    assert len(verified) == 12, "12 references were verified against primary sources"
    assert all(r.review_status == ReviewStatus.PENDING_REVIEW for r in new_refs), (
        "no new reference may claim counsel sign-off"
    )
    # A9 is unverified on both axes and therefore stays hidden.
    unverified = [r for r in new_refs if r.verification_status == VerificationStatus.UNVERIFIED]
    assert [r.control_id for r in unverified] == ["trn_08"]
    assert not unverified[0].is_displayable


def test_pre_existing_references_keep_counsel_review(catalog_mapping):
    """The rename must not retroactively downgrade references that genuinely
    were counsel-reviewed."""
    legacy = [r for r in catalog_mapping.references if r.control_id in ("inv_04", "pol_04", "tra_01", "data_02")]
    assert legacy
    assert all(r.review_status == ReviewStatus.COUNSEL_REVIEWED for r in legacy)
    assert all(r.is_displayable for r in legacy)


def test_a_verification_claim_must_carry_its_own_evidence():
    """Our own thesis applied to ourselves: a claim of verification without
    a date and a named source is refused at the model."""
    with pytest.raises(ValueError, match="requires verified_on"):
        RegulatoryReference(
            control_id="x",
            framework=RegulatoryFramework.EU_AI_ACT,
            source_version="Regulation (EU) 2024/1689",
            article_ref="Art. 50(1) (AI interaction disclosure)",
            applicability_status=ApplicabilityStatus.APPLICABLE,
            review_status=ReviewStatus.PENDING_REVIEW,
            verification_status=VerificationStatus.PRIMARY_SOURCE_VERIFIED,
        )


def test_unverified_pending_reference_still_never_displays(catalog, catalog_mapping):
    """The dual basis must not have widened what gets shown: a reference
    that is neither counsel-reviewed nor primary-source-verified is still
    treated exactly as 'never reviewed'."""
    mapping = resolve_category_mapping(catalog, catalog_mapping, "ai_act_transparency")
    assert "Art. 50 (transparency obligations)" in mapping.refs(RegulatoryFramework.EU_AI_ACT)
    # trn_09 supplies that reference on a verified basis; trn_08 does not.
    trn_08 = next(r for r in catalog_mapping.references if r.control_id == "trn_08")
    assert not trn_08.is_displayable


def test_report_renders_the_true_basis_per_reference(catalog, catalog_mapping):
    """A displayed article carries its basis, and the two bases do not read
    identically."""
    mapping = resolve_category_mapping(catalog, catalog_mapping, "ai_act_transparency")
    bases = mapping.reference_bases(RegulatoryFramework.EU_AI_ACT)
    assert bases
    assert all(not b.counsel_reviewed for b in bases)
    assert all(b.verification_status == VerificationStatus.PRIMARY_SOURCE_VERIFIED for b in bases)
    assert all(b.verified_on == date(2026, 8, 30) for b in bases)
    assert all(b.verification_source for b in bases)

    legacy = resolve_category_mapping(catalog, catalog_mapping, "ai_tool_inventory")
    legacy_bases = legacy.reference_bases(RegulatoryFramework.EU_AI_ACT)
    assert legacy_bases and all(b.counsel_reviewed for b in legacy_bases)


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_basis_strings_exist_and_differ_per_locale(locale):
    from cynify_engine.i18n import t

    title = t("basis_note_title", locale)
    counsel = t("basis_counsel_reviewed", locale)
    verified = t("basis_primary_source_verified", locale)
    assert title and title != "basis_note_title"
    assert "{articles}" in counsel
    assert all(token in verified for token in ("{articles}", "{source}", "{date}"))
    # The weaker basis must not borrow the stronger one's authority.
    assert counsel != verified


def test_source_verified_basis_disclaims_legal_opinion():
    """No legal-advice language: a source check is stated as a source check,
    and points the reader at counsel where interpretation is needed."""
    from cynify_engine.i18n import t

    assert "not a legal opinion" in t("basis_primary_source_verified", "en").lower()
    assert "consult legal counsel" in t("basis_primary_source_verified", "en").lower()
    assert "hukuki görüş değildir" in t("basis_primary_source_verified", "tr").lower()
    assert "non avis juridique" in t("basis_primary_source_verified", "fr").lower()


def test_deployer_watermark_control_is_not_given_an_unverified_citation(catalog_mapping):
    """A9 (trn_08): no verified provision squarely imposes mark-preservation
    on a deployer, so its reference stays pending_review and never renders."""
    refs = [r for r in catalog_mapping.references if r.control_id == "trn_08"]
    assert refs, "trn_08 should carry a reference, held back from display"
    assert all(r.review_status == ReviewStatus.PENDING_REVIEW for r in refs)


def test_inventory_control_claims_no_article(catalog_mapping):
    """A1: no article mandates an AI inventory. Inventing one is exactly
    the failure the mapping layer exists to prevent."""
    ai_act_refs = [
        r
        for r in catalog_mapping.references
        if r.control_id == "inv_08" and r.framework == RegulatoryFramework.EU_AI_ACT
    ]
    assert ai_act_refs == []


def test_decision_file_and_outside_in_scan_are_only_potentially_applicable(catalog_mapping):
    """A11 evidences Article 50's conditions rather than being mandated by
    an article; A2's outside-in variant yields indications, not a
    determination under Article 5's cumulative tests."""
    for control_id in ("trn_09", "pol_10"):
        refs = [r for r in catalog_mapping.references if r.control_id == control_id]
        assert refs, f"{control_id} has no reference"
        assert all(r.applicability_status == ApplicabilityStatus.POTENTIALLY_APPLICABLE for r in refs)


def test_new_prohibitions_cite_the_amending_regulation(catalog_mapping):
    """Sub-paragraph lettering verified against the consolidated text; see
    docs/regulatory/VERIFICATION_LOG.md item 1."""
    refs = [r for r in catalog_mapping.references if r.control_id == "pol_11"]
    assert len(refs) == 1
    assert refs[0].source_version == "Regulation (EU) 2026/1744"
    assert "(ba)" in refs[0].article_ref and "(bb)" in refs[0].article_ref


FABRICATED_CLAIMS = [
    "47M",
    "47 million",
    "€47",
    "14 credit-scoring",
    "14 credit scoring",
    "first fines",
]


def test_fabricated_enforcement_claims_appear_nowhere_in_shipped_content():
    """The '€47M first fines' and 'CNIL 14 investigations' stories are
    fabricated (VERIFICATION_LOG.md item 3) and actively circulating. They
    must never reach catalog text, citations, or report chrome."""
    shipped = [
        REPO_ROOT / "assessment_template.json",
        REPO_ROOT / "regulatory_mapping.json",
        REPO_ROOT / "src" / "cynify_engine" / "locales" / "en.json",
        REPO_ROOT / "src" / "cynify_engine" / "locales" / "tr.json",
        REPO_ROOT / "src" / "cynify_engine" / "locales" / "fr.json",
    ]
    for path in shipped:
        text = path.read_text(encoding="utf-8").lower()
        for claim in FABRICATED_CLAIMS:
            assert claim.lower() not in text, f"fabricated enforcement claim {claim!r} found in {path.name}"


# ---------------------------------------------------------------------------
# 6. Penalty tier is context, never severity
# ---------------------------------------------------------------------------


def test_penalty_tier_is_recorded_for_the_article_5_controls(catalog_mapping):
    art5 = [r for r in catalog_mapping.references if r.control_id in ("pol_09", "pol_10", "pol_11")]
    assert art5
    assert all(r.penalty_tier == PenaltyTier.ART_5_PROHIBITED for r in art5)

    art50 = [r for r in catalog_mapping.references if r.control_id.startswith("trn_")]
    assert all(r.penalty_tier == PenaltyTier.GENERAL for r in art50)


def test_severity_derivation_never_reads_penalty_tier():
    """Source-level guard. A penalty ceiling is a fact about the article,
    not evidence about this client's control -- letting it raise severity
    would manufacture urgency the assessment data does not support."""
    for module in ("findings.py", "scoring.py", "applicability.py"):
        source = (REPO_ROOT / "src" / "cynify_engine" / module).read_text(encoding="utf-8")
        assert "penalty_tier" not in source, (
            f"{module} reads penalty_tier; severity must stay derived from the answer alone"
        )


def test_identical_answers_score_identically_regardless_of_penalty_tier():
    """Behavioural counterpart to the source guard: the highest and lowest
    penalty tiers on the same control produce the same finding."""
    template = AssessmentTemplate(
        template_id="tmpl_tier",
        template_version="1.0.0",
        categories=[
            CategoryTemplate(
                category_id="cat_a",
                name={"en": "A", "tr": "A", "fr": "A"},
                category_weight=100,
                questions=[QuestionTemplate(question_id="a_01", question_text={loc: "Is it in place?" for loc in SUPPORTED_LOCALES}, weight=1.0)],
            )
        ],
    )
    assessment = AssessmentSnapshot(
        assessment_id="a",
        org_id="o",
        client_name="C",
        audit_date=BEFORE_ACTIVATION,
        template_id="tmpl_tier",
        template_version="1.0.0",
        responses=[Response(category_id="cat_a", question_id="a_01", answer="no")],
    )

    def score_with(tier: PenaltyTier):
        mapping = RegulatoryMappingSnapshot(
            snapshot_id="m",
            references=[
                RegulatoryReference(
                    control_id="a_01",
                    framework=RegulatoryFramework.EU_AI_ACT,
                    source_version="Regulation (EU) 2024/1689",
                    article_ref="Art. 50(1) (AI interaction disclosure)",
                    applicability_status=ApplicabilityStatus.APPLICABLE,
                    review_status=ReviewStatus.COUNSEL_REVIEWED,
                    penalty_tier=tier,
                )
            ],
        )
        score = score_assessment(template, assessment, mapping)
        finding = derive_findings(template, assessment)[0]
        return score.overall_maturity, score.regulatory_exposure, finding.severity

    assert score_with(PenaltyTier.ART_5_PROHIBITED) == score_with(PenaltyTier.MISLEADING_INFO)


def test_tr_annotation_ships_empty_pending_verified_sources(catalog_mapping):
    """Phase D is schema support only: the Turkish operational sources could
    not be verified (VERIFICATION_LOG.md item 7), and an unverified
    annotation is exactly what this engine refuses to emit."""
    assert all(r.tr_annotation is None for r in catalog_mapping.references)


# ---------------------------------------------------------------------------
# 7. Trilingual flow (translate-don't-regenerate)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_new_category_has_authored_description_in_every_locale(locale):
    """Static report chrome is translated in the locale files, never
    produced by the model at run time."""
    description = category_description("ai_act_transparency", locale)
    assert description, f"no description for locale {locale}"
    assert description != "ai_act_transparency"


def test_category_descriptions_are_genuinely_distinct_per_locale():
    """Guards the silent i18n failure mode: falling back to English and
    shipping it as if it were a translation."""
    descriptions = {locale: category_description("ai_act_transparency", locale) for locale in ("en", "tr", "fr")}
    assert len(set(descriptions.values())) == 3
    assert "yapay zekâ" in descriptions["tr"].lower()
    assert " :" in descriptions["fr"], "FR must use the glossary's U+202F before a colon"


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_two_representative_controls_flow_through_the_pipeline_in_each_locale(
    catalog, catalog_mapping, brand, locale
):
    """A3 (trn_01, the timing test) and A11 (trn_09, the decision file) --
    the two controls the Article 50 work rests on -- must reach the prompt
    with localized category names, while article references stay out of it
    entirely."""
    responses = [
        Response(category_id="ai_act_transparency", question_id="trn_01", answer="no"),
        Response(category_id="ai_act_transparency", question_id="trn_09", answer="partial"),
    ]
    snapshot = build_report_snapshot(catalog, _assessment(responses), catalog_mapping, brand, locale)

    assert {f.question_id for f in snapshot.findings} >= {"trn_01", "trn_09"}

    system, user = build_prompt(snapshot)

    localized_name = next(c for c in catalog.categories if c.category_id == "ai_act_transparency").name[locale]
    assert localized_name in user

    # Article references are never sent to the model: it has no field to
    # return them in and no opportunity to alter them.
    assert "Art. 50(1)" not in user
    assert "Art. 50(4)" not in user

    # The system instructions are the locale's own, not an English fallback.
    assert system.startswith("SYSTEM INSTRUCTIONS")
    if locale == "tr":
        assert "uyum raporu" in system.lower()
    elif locale == "fr":
        assert "conformité" in system.lower()


# ---------------------------------------------------------------------------
# 8. The basis actually reaches the rendered page
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_rendered_report_states_the_source_verified_basis(
    catalog, catalog_mapping, brand, report_config, tmp_path, locale
):
    """End-to-end: a reader of the PDF can see that the Article 50 citations
    rest on a dated source check rather than on counsel sign-off. Asserted
    against extracted PDF text, because a basis that exists only in the data
    layer does not discharge the obligation to state it."""
    import pypdf

    from cynify_engine.charts import generate_charts
    from cynify_engine.models import NarrativeActionWording, NarrativeCategoryExplanation, NarrativeOutput
    from cynify_engine.pdf_builder import build_pdf

    responses = [
        Response(category_id="ai_act_transparency", question_id="trn_01", answer="no"),
        Response(category_id="ai_act_transparency", question_id="trn_09", answer="partial"),
    ]
    snapshot = build_report_snapshot(catalog, _assessment(responses), catalog_mapping, brand, locale)
    narrative = NarrativeOutput(
        executive_summary="Test executive summary.",
        category_explanations=[
            NarrativeCategoryExplanation(category_id=c.category_id, explanation="Test explanation.")
            for c in snapshot.template.categories
        ],
        action_wording=[
            NarrativeActionWording(action_id=a.action_id, title="Test title", description="Test description.")
            for a in snapshot.actions
        ],
    )
    chart_paths = generate_charts(catalog, snapshot.score, locale, brand, str(tmp_path / "charts"))
    out_path = tmp_path / f"report_{locale}.pdf"
    build_pdf(str(out_path), snapshot, narrative, chart_paths, report_config)

    text = "\n".join(page.extract_text() for page in pypdf.PdfReader(str(out_path)).pages)
    normalised = " ".join(text.split())

    from cynify_engine.i18n import t

    assert t("basis_note_title", locale) in normalised
    assert "2026-08-30" in normalised
    assert "C(2026) 5054" in normalised


# ---------------------------------------------------------------------------
# 9. Our own Article 50(4) disclosure (finding A-1)
# ---------------------------------------------------------------------------
#
# The narrative sections of this report are model-drafted and delivered to
# paying clients. Control trn_03 tests exactly that situation, so the report
# has to satisfy the control we sell. These tests assert the disclosure
# reaches the rendered page, in every locale, at the point of exposure.


def _render(catalog, catalog_mapping, brand, report_config, tmp_path, locale):
    import pypdf

    from cynify_engine.charts import generate_charts
    from cynify_engine.models import NarrativeActionWording, NarrativeCategoryExplanation, NarrativeOutput
    from cynify_engine.pdf_builder import build_pdf

    responses = [Response(category_id="ai_act_transparency", question_id="trn_01", answer="no")]
    snapshot = build_report_snapshot(catalog, _assessment(responses), catalog_mapping, brand, locale)
    narrative = NarrativeOutput(
        executive_summary="Test executive summary.",
        category_explanations=[
            NarrativeCategoryExplanation(category_id=c.category_id, explanation="Test explanation.")
            for c in snapshot.template.categories
        ],
        action_wording=[
            NarrativeActionWording(action_id=a.action_id, title="Test title", description="Test description.")
            for a in snapshot.actions
        ],
    )
    chart_paths = generate_charts(catalog, snapshot.score, locale, brand, str(tmp_path / "charts"))
    out_path = tmp_path / f"ai_notice_{locale}.pdf"
    build_pdf(str(out_path), snapshot, narrative, chart_paths, report_config)
    text = "\n".join(page.extract_text() for page in pypdf.PdfReader(str(out_path)).pages)
    return " ".join(text.split())


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_report_discloses_that_narrative_sections_are_ai_generated(
    catalog, catalog_mapping, brand, report_config, tmp_path, locale
):
    from cynify_engine.i18n import methodology, t

    rendered = _render(catalog, catalog_mapping, brand, report_config, tmp_path, locale)

    assert t("methodology_ai_notice_heading", locale) in rendered
    # A representative clause from the notice body, per locale.
    opening = " ".join(methodology(locale)["ai_generation_notice"].split())[:60]
    assert opening in rendered


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_ai_marker_appears_on_the_cover_at_first_exposure(
    catalog, catalog_mapping, brand, report_config, tmp_path, locale
):
    """Art. 50(5) timing logic applied to our own report: the reader meets the
    marker on the cover, not only if they reach the methodology page."""
    import pypdf

    from cynify_engine.charts import generate_charts
    from cynify_engine.i18n import t
    from cynify_engine.models import NarrativeActionWording, NarrativeCategoryExplanation, NarrativeOutput
    from cynify_engine.pdf_builder import build_pdf

    responses = [Response(category_id="ai_act_transparency", question_id="trn_01", answer="no")]
    snapshot = build_report_snapshot(catalog, _assessment(responses), catalog_mapping, brand, locale)
    narrative = NarrativeOutput(
        executive_summary="Test executive summary.",
        category_explanations=[
            NarrativeCategoryExplanation(category_id=c.category_id, explanation="Test explanation.")
            for c in snapshot.template.categories
        ],
        action_wording=[
            NarrativeActionWording(action_id=a.action_id, title="Test title", description="Test description.")
            for a in snapshot.actions
        ],
    )
    chart_paths = generate_charts(catalog, snapshot.score, locale, brand, str(tmp_path / "charts"))
    out_path = tmp_path / f"cover_{locale}.pdf"
    build_pdf(str(out_path), snapshot, narrative, chart_paths, report_config)

    cover_text = " ".join(pypdf.PdfReader(str(out_path)).pages[0].extract_text().split())
    marker = t("cover_ai_marker", locale)
    # Compare on the distinctive opening rather than the full string, since the
    # cover wraps and typographic quotes survive extraction inconsistently.
    assert " ".join(marker.split())[:40] in cover_text


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_executive_summary_is_marked_where_it_is_read(
    catalog, catalog_mapping, brand, report_config, tmp_path, locale
):
    """The executive summary is model-drafted, so it carries its own marker.
    Relying on the reader having reached the methodology page is the failure
    mode trn_01 exists to catch."""
    from cynify_engine.i18n import t

    rendered = _render(catalog, catalog_mapping, brand, report_config, tmp_path, locale)
    assert t("ai_drafted_marker", locale) in rendered


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_notice_names_both_halves_precisely(catalog, catalog_mapping, brand, report_config, tmp_path, locale):
    """The notice's value is precision about which half is which. A vague
    'this report used AI' would be worse than useless -- it would imply the
    findings are model-authored when they are structurally not."""
    from cynify_engine.i18n import methodology

    notice = methodology(locale)["ai_generation_notice"].lower()

    model_drafted = {
        "en": ["executive summary", "category explanations", "action"],
        "tr": ["yönetici", "kategori açıklamaları", "eylem"],
        "fr": ["synthèse", "explications par catégorie", "action"],
    }[locale]
    deterministic = {
        "en": ["deterministic", "severity", "article reference"],
        "tr": ["deterministik", "önem derecesi", "madde referansı"],
        "fr": ["déterministe", "gravité", "référence d'article"],
    }[locale]

    for token in model_drafted + deterministic:
        assert token in notice, f"{locale}: notice does not name {token!r}"


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_notice_does_not_claim_the_editorial_carve_out(locale):
    """We disclose rather than rely on the Art. 50(4) exemption. Claiming the
    carve-out would require per-report evidence of human review, which the
    engine cannot assert -- and an unevidenced carve-out claim is precisely
    what trn_03 fails a client for."""
    from cynify_engine.i18n import methodology

    notice = methodology(locale)["ai_generation_notice"]
    assert "50(4)" in notice, f"{locale}: notice should name the exemption it declines to rely on"

    declines = {
        "en": "rather than relying on",
        "tr": "dayanmak yerine",
        "fr": "plutôt que de s'appuyer",
    }[locale]
    assert declines in notice, f"{locale}: notice must state that the exemption is NOT relied on"


def test_notice_exists_in_every_pipeline_locale():
    """Translate-don't-regenerate: the notice is authored per locale in the
    locale files, never produced by the model at run time."""
    from cynify_engine.i18n import SUPPORTED_LANGUAGES, methodology

    texts = {loc: methodology(loc)["ai_generation_notice"] for loc in SUPPORTED_LANGUAGES}
    assert len(texts) == 3
    assert len(set(texts.values())) == 3, "a locale is falling back to another's text"
    assert "yapay zekâ" in texts["tr"].lower()
    assert "généré" in texts["fr"].lower() or "générées" in texts["fr"].lower()
