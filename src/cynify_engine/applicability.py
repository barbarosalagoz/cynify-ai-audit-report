"""Classifies each template-defined question against a client's responses
into exactly one bucket, so scoring.py and findings.py share a single
source of truth for what "not assessed" and "not applicable" mean instead
of each re-deriving it (and potentially disagreeing).

Callers must have already validated the assessment against the template
(AssessmentSnapshot.validate_against_template) -- this module trusts that
every response's category_id/question_id is known to the template and does
not re-check that here.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from .models import AnswerValue, AssessmentSnapshot, AssessmentTemplate, QuestionTemplate, Response


class QuestionState(str, Enum):
    ANSWERED = "answered"  # yes / no / partial
    NOT_ASSESSED = "not_assessed"  # no response object at all
    NOT_APPLICABLE = "not_applicable"  # response explicitly marked N/A
    INFORMATIONAL = "informational"  # free-text response
    NOT_YET_IN_FORCE = "not_yet_in_force"  # control's activation date is after audit_date


@dataclass(frozen=True)
class QuestionClassification:
    category_id: str
    question_id: str
    question: QuestionTemplate
    state: QuestionState
    response: Optional[Response]


def classify(template: AssessmentTemplate, assessment: AssessmentSnapshot) -> list[QuestionClassification]:
    """Activation is evaluated against `assessment.audit_date` -- never
    against the wall clock -- so that re-running a report for a past audit
    reproduces the verdicts that audit reached, and so a control that
    activates tomorrow never silently appears in yesterday's findings."""
    response_index = {(r.category_id, r.question_id): r for r in assessment.responses}
    out: list[QuestionClassification] = []
    for category in template.categories:
        for question in category.questions:
            response = response_index.get((category.category_id, question.question_id))
            # Checked before the response is read at all: a control that is
            # not yet law cannot be a gap, and must not become one merely
            # because nobody answered a question about it. Answering it early
            # doesn't change that either -- the obligation is what is dormant,
            # not the client's diligence.
            if not question.is_active(assessment.audit_date):
                state = QuestionState.NOT_YET_IN_FORCE
            elif response is None:
                state = QuestionState.NOT_ASSESSED
            elif response.answer == AnswerValue.NOT_APPLICABLE:
                state = QuestionState.NOT_APPLICABLE
            elif response.answer == AnswerValue.TEXT:
                state = QuestionState.INFORMATIONAL
            else:
                state = QuestionState.ANSWERED
            out.append(QuestionClassification(category.category_id, question.question_id, question, state, response))
    return out


def by_category(classifications: list[QuestionClassification]) -> dict[str, list[QuestionClassification]]:
    grouped: dict[str, list[QuestionClassification]] = {}
    for c in classifications:
        grouped.setdefault(c.category_id, []).append(c)
    return grouped
