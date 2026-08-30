"""Pydantic model rejection-rule tests (spec section 4/14): duplicate
IDs, unknown response values/control IDs, oversized notes, missing
records, modified question text from client input, control characters,
invalid locale/report type."""
from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError

from cynify_engine.models import (
    MAX_NOTE_LENGTH,
    AssessmentSnapshot,
    AssessmentTemplate,
    CategoryTemplate,
    NarrativeActionWording,
    NarrativeCategoryExplanation,
    NarrativeOutput,
    QuestionTemplate,
    SUPPORTED_LOCALES,
    ReportArtifact,
    ReportJob,
    ReportJobStatus,
    ReportType,
    Response,
)



def qtext(text: str) -> dict[str, str]:
    """Localized question text for a synthetic control.

    question_text is a per-locale dict, so every supported locale must be
    present. Structure is what these tests assert, not wording."""
    return {loc: text for loc in SUPPORTED_LOCALES}


def test_duplicate_question_id_within_category_rejected():
    with pytest.raises(ValidationError, match="duplicate question_id"):
        CategoryTemplate(
            category_id="cat_a",
            name={"en": "A", "tr": "A", "fr": "A"},
            category_weight=10,
            questions=[
                QuestionTemplate(question_id="q1", question_text=qtext("Q1?"), weight=1),
                QuestionTemplate(question_id="q1", question_text=qtext("Q1 again?"), weight=1),
            ],
        )


def test_duplicate_category_id_rejected(small_template):
    dup_category = small_template.categories[0]
    with pytest.raises(ValidationError, match="duplicate category_id"):
        AssessmentTemplate(
            template_id="tmpl_dup", template_version="1.0.0",
            categories=[dup_category, dup_category],
        )


def test_category_missing_locale_rejected():
    with pytest.raises(ValidationError, match="missing locale"):
        CategoryTemplate(
            category_id="cat_a",
            name={"en": "A"},  # missing tr, fr
            category_weight=10,
            questions=[QuestionTemplate(question_id="q1", question_text=qtext("Q1?"), weight=1)],
        )


def test_duplicate_response_rejected(small_template):
    with pytest.raises(ValidationError, match="duplicate"):
        AssessmentSnapshot(
            assessment_id="a1", org_id="org1", client_name="Client",
            audit_date=date(2026, 1, 1), template_id="tmpl_test", template_version="1.0.0",
            responses=[
                Response(category_id="cat_a", question_id="a_01", answer="yes"),
                Response(category_id="cat_a", question_id="a_01", answer="no"),
            ],
        )


def test_response_to_unknown_question_id_rejected(small_template, small_assessment):
    bad_assessment = small_assessment.model_copy(
        update={"responses": small_assessment.responses + [Response(category_id="cat_a", question_id="a_99", answer="yes")]}
    )
    with pytest.raises(ValueError, match="unknown question_id"):
        bad_assessment.validate_against_template(small_template)


def test_response_to_unknown_category_id_rejected(small_template, small_assessment):
    bad_assessment = small_assessment.model_copy(
        update={"responses": small_assessment.responses + [Response(category_id="cat_z", question_id="a_01", answer="yes")]}
    )
    with pytest.raises(ValueError, match="unknown category_id"):
        bad_assessment.validate_against_template(small_template)


def test_template_version_mismatch_rejected(small_template, small_assessment):
    other_version = small_template.model_copy(update={"template_version": "2.0.0"})
    with pytest.raises(ValueError, match="references template"):
        small_assessment.validate_against_template(other_version)


def test_oversized_notes_rejected():
    with pytest.raises(ValidationError):
        Response(category_id="cat_a", question_id="a_01", answer="yes", notes="x" * (MAX_NOTE_LENGTH + 1))


def test_control_characters_in_notes_rejected():
    with pytest.raises(ValidationError, match="control characters"):
        Response(category_id="cat_a", question_id="a_01", answer="yes", notes="line one\x07line two")


def test_control_characters_in_client_name_rejected():
    with pytest.raises(ValidationError, match="control characters"):
        AssessmentSnapshot(
            assessment_id="a1", org_id="org1", client_name="Bad\x00Name",
            audit_date=date(2026, 1, 1), template_id="tmpl_test", template_version="1.0.0",
            responses=[Response(category_id="cat_a", question_id="a_01", answer="yes")],
        )


def test_control_characters_in_question_text_rejected():
    with pytest.raises(ValidationError, match="control characters"):
        QuestionTemplate(question_id="q1", question_text=qtext("Bad\x1ftext?"), weight=1)


def test_response_has_no_question_text_field():
    """Structural guarantee (models.py's Response docstring): canonical
    question text can never enter through client-submitted input because
    the field doesn't exist on the model at all."""
    with pytest.raises(ValidationError):
        Response(category_id="cat_a", question_id="a_01", answer="yes", question_text="Injected canonical text?")


def test_invalid_locale_on_report_job_rejected():
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    with pytest.raises(ValidationError, match="unsupported locale"):
        ReportJob(
            job_id="job1", org_id="org1", assessment_id="a1", report_id="r1",
            report_type=ReportType.AI_USAGE_RISK_AUDIT, locale="de",
            idempotency_key="idem1", status=ReportJobStatus.QUEUED,
            correlation_id="cor1", created_at=now, updated_at=now,
        )


def test_invalid_report_type_rejected():
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    with pytest.raises(ValidationError):
        ReportJob(
            job_id="job1", org_id="org1", assessment_id="a1", report_id="r1",
            report_type="not_a_real_report_type", locale="en",
            idempotency_key="idem1", status=ReportJobStatus.QUEUED,
            correlation_id="cor1", created_at=now, updated_at=now,
        )


def test_narrative_output_rejects_extra_score_field():
    """The narrative contract: Claude may never return a score/risk/phase
    field, enforced structurally by extra='forbid'."""
    with pytest.raises(ValidationError):
        NarrativeOutput.model_validate(
            {
                "executive_summary": "Summary.",
                "category_explanations": [{"category_id": "cat_a", "explanation": "Explanation.", "score": 42}],
                "action_wording": [],
            }
        )


def test_narrative_output_rejects_top_level_extra_field():
    with pytest.raises(ValidationError):
        NarrativeOutput.model_validate(
            {
                "executive_summary": "Summary.",
                "category_explanations": [{"category_id": "cat_a", "explanation": "Explanation."}],
                "action_wording": [],
                "risk": "High",
            }
        )


def test_narrative_output_rejects_duplicate_category_explanations():
    with pytest.raises(ValidationError, match="duplicate category_id"):
        NarrativeOutput(
            executive_summary="Summary.",
            category_explanations=[
                NarrativeCategoryExplanation(category_id="cat_a", explanation="One."),
                NarrativeCategoryExplanation(category_id="cat_a", explanation="Two."),
            ],
            action_wording=[],
        )


def test_narrative_output_rejects_unsupported_translated_locale():
    with pytest.raises(ValidationError, match="unsupported translated_locale"):
        NarrativeOutput(
            executive_summary="Summary.",
            category_explanations=[NarrativeCategoryExplanation(category_id="cat_a", explanation="One.")],
            action_wording=[],
            translated_locale="de",
        )


def test_report_artifact_rejects_malformed_sha256():
    from datetime import datetime, timezone

    with pytest.raises(ValidationError, match="sha256"):
        ReportArtifact(
            report_id="r1", job_id="j1", org_id="o1", assessment_id="a1",
            storage_path="o1/a1/r1.pdf", sha256="not-a-valid-hash",
            page_count=5, byte_size=1000, locale="en", engine_version="2.0.0",
            generated_at=datetime.now(timezone.utc),
        )
