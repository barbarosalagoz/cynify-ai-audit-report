"""Shared fixtures for the cynify_engine test suite.

All fixture data here is synthetic -- no real client names, no real
regulatory citations beyond what's publicly published article numbers,
and no real assessment content. See tests/fixtures/ for the on-disk JSON
equivalents used by the CLI-level and rendering tests.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from cynify_engine.models import (
    SUPPORTED_LOCALES,  # noqa: E402
    ApplicabilityStatus,
    AssessmentSnapshot,
    AssessmentTemplate,
    CategoryTemplate,
    NarrativeActionWording,
    NarrativeCategoryExplanation,
    NarrativeOutput,
    QuestionTemplate,
    RegulatoryFramework,
    RegulatoryMappingSnapshot,
    RegulatoryReference,
    Response,
    ReviewStatus,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def qtext(text: str) -> dict[str, str]:
    """Localized question text for synthetic fixtures.

    question_text is a per-locale dict like category names, so the fixtures
    have to supply every supported locale. These are test controls with no
    real translation, so the same string stands in for all three -- what is
    under test here is scoring and structure, not wording.
    """
    return {loc: text for loc in SUPPORTED_LOCALES}


@pytest.fixture
def small_template() -> AssessmentTemplate:
    return AssessmentTemplate(
        template_id="tmpl_test",
        template_version="1.0.0",
        categories=[
            CategoryTemplate(
                category_id="cat_a",
                name={"en": "Category A", "tr": "Kategori A", "fr": "Catégorie A"},
                category_weight=60,
                questions=[
                    QuestionTemplate(question_id="a_01", question_text=qtext("Is control A1 in place?"), weight=2.0),
                    QuestionTemplate(question_id="a_02", question_text=qtext("Is control A2 in place?"), weight=1.0),
                    QuestionTemplate(question_id="a_03", question_text=qtext("Is control A3 applicable at all?"), weight=1.0),
                    QuestionTemplate(question_id="a_04", question_text=qtext("Describe any additional context."), weight=1.0),
                ],
            ),
            CategoryTemplate(
                category_id="cat_b",
                name={"en": "Category B", "tr": "Kategori B", "fr": "Catégorie B"},
                category_weight=40,
                questions=[
                    QuestionTemplate(question_id="b_01", question_text=qtext("Is control B1 in place?"), weight=1.5),
                    QuestionTemplate(question_id="b_02", question_text=qtext("Is control B2 in place?"), weight=1.0),
                ],
            ),
        ],
    )


@pytest.fixture
def small_assessment(small_template: AssessmentTemplate) -> AssessmentSnapshot:
    """Covers every answer/applicability state on purpose: a_01=yes (with
    notes), a_02=partial (no notes), a_03=not_applicable, a_04=text
    (informational), b_01=no, and b_02 left unanswered (not_assessed)."""
    return AssessmentSnapshot(
        assessment_id="assess_test_001",
        org_id="org_test",
        client_name="Test Org Ltd.",
        audit_date=date(2026, 6, 1),
        template_id="tmpl_test",
        template_version="1.0.0",
        responses=[
            Response(category_id="cat_a", question_id="a_01", answer="yes", notes="Verified via config export."),
            Response(category_id="cat_a", question_id="a_02", answer="partial", notes=""),
            Response(category_id="cat_a", question_id="a_03", answer="not_applicable", notes="No such system deployed."),
            Response(category_id="cat_a", question_id="a_04", answer="text", notes="Some free-text context."),
            Response(category_id="cat_b", question_id="b_01", answer="no", notes=""),
            # b_02 deliberately omitted -> not_assessed
        ],
    )


@pytest.fixture
def regulatory_mapping() -> RegulatoryMappingSnapshot:
    """a_01: one reviewed+applicable ref (RESOLVED). a_02: reviewed but
    not_applicable (em dash). b_01: never reviewed (REQUIRES_REVIEW)."""
    return RegulatoryMappingSnapshot(
        snapshot_id="regmap_test_001",
        references=[
            RegulatoryReference(
                control_id="a_01", framework=RegulatoryFramework.GDPR, source_version="2016/679",
                article_ref="Art. 32", applicability_status=ApplicabilityStatus.APPLICABLE,
                review_status=ReviewStatus.COUNSEL_REVIEWED,
            ),
            RegulatoryReference(
                control_id="a_02", framework=RegulatoryFramework.GDPR, source_version="2016/679",
                article_ref="N/A", applicability_status=ApplicabilityStatus.NOT_APPLICABLE,
                review_status=ReviewStatus.COUNSEL_REVIEWED,
            ),
        ],
    )


@pytest.fixture
def brand() -> dict:
    logo_path = REPO_ROOT / "assets" / "logo.png"
    return {
        # Brand palette aligned to the site (#0B1B33 / #38A8E8); the previous
        # values were Lovable-era Tailwind defaults, not chosen brand colours.
        "primary_color": "#0B1B33",
        "accent_color": "#38A8E8",
        "text_on_dark": "#f8fafc",
        "muted_text": "#64748b",
        "logo_path": str(logo_path) if logo_path.is_file() else None,
    }


@pytest.fixture
def report_config() -> dict:
    return {
        "consultancy_name": "Cynify",
        "contact_email": "hello@cynify.io",
        "next_steps": {
            "en": "Contact us at {contact_email}.",
            "tr": "{contact_email} adresinden bize ulaşın.",
            "fr": "Contactez-nous à {contact_email}.",
        },
    }


class StubNarrativeClient:
    """Deterministic stand-in for NarrativeClient.generate -- no network
    call. Produces exactly the shape NarrativeOutput requires for
    whatever snapshot it's given, so tests don't depend on live model
    output for anything except narrative.py's own unit tests."""

    def __init__(self, translated_locale: str | None = None):
        self.translated_locale = translated_locale
        self.calls = 0

    def generate(self, snapshot, correlation_id):
        self.calls += 1
        return NarrativeOutput(
            executive_summary="Stub executive summary for automated tests.",
            category_explanations=[
                NarrativeCategoryExplanation(category_id=c.category_id, explanation="Stub category explanation.")
                for c in snapshot.template.categories
            ],
            action_wording=[
                NarrativeActionWording(action_id=a.action_id, title="Stub action title", description="Stub action description.")
                for a in snapshot.actions
            ],
            translated_locale=self.translated_locale,
        )


@pytest.fixture
def stub_narrative_client() -> StubNarrativeClient:
    return StubNarrativeClient()
