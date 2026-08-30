"""Deterministic scoring: maturity, coverage, evidence confidence, and an
inherent/regulatory exposure split -- computed entirely from
(template, assessment[, regulatory_mapping]), reproducible byte-for-byte
from those inputs plus `score_version`. Nothing in this module calls the
model; scoring never depends on narrative output.

"Not assessed" is scored conservatively for maturity purposes (as if the
control were absent) but is never described to a reader as a verified
failure -- see the distinct `coverage` figure, which tracks how much of
the audit was actually answered, and each category's `not_assessed_count`.
"Not applicable" is excluded from both maturity and coverage entirely: an
inapplicable control is not a gap.
"""
from __future__ import annotations

from .applicability import QuestionState, by_category, classify
from .models import (
    AnswerValue,
    ApplicabilityStatus,
    AssessmentSnapshot,
    AssessmentTemplate,
    CategoryScore,
    ComponentScore,
    DeterministicScore,
    ExposureLevel,
    RegulatoryMappingSnapshot,
    ReviewStatus,
    SCORE_VERSION,
)

ANSWER_POINTS: dict[AnswerValue, float] = {
    AnswerValue.YES: 1.0,
    AnswerValue.PARTIAL: 0.5,
    AnswerValue.NO: 0.0,
}

DEFAULT_RISK_THRESHOLDS = {"high_risk_max_score": 39, "medium_risk_max_score": 69}


def risk_level(score: float, thresholds: dict | None = None) -> ExposureLevel:
    t = thresholds or DEFAULT_RISK_THRESHOLDS
    if score <= t.get("high_risk_max_score", 39):
        return ExposureLevel.HIGH
    if score <= t.get("medium_risk_max_score", 69):
        return ExposureLevel.MEDIUM
    return ExposureLevel.LOW


# Maturity bands. The two lower boundaries are READ FROM the configured risk
# thresholds rather than restated, so a band label can never contradict the
# exposure level computed from the same number: everything Kritik is High
# exposure, everything Zayif is Medium, and the Low band is split in two for
# granularity at the top end. Hard-coding 24/49 here would have produced a
# report saying "Weak" beside "High exposure" for a score of 30.
STRONG_BAND_MIN = 85


def maturity_band(score: float, thresholds: dict | None = None) -> str:
    """Deterministic band key for a 0-100 maturity score. Returns a key, not a
    label: rendering is the caller's job via i18n, so the band is translated
    rather than regenerated per locale."""
    t = thresholds or {}
    high_max = t.get("high_risk_max_score", 39)
    medium_max = t.get("medium_risk_max_score", 69)
    if score <= high_max:
        return "critical"
    if score <= medium_max:
        return "weak"
    if score < STRONG_BAND_MIN:
        return "developing"
    return "strong"


def _score_one_category(category_id: str, classifications: list) -> CategoryScore:
    weighted_points = 0.0
    weighted_total = 0.0
    evidence_weighted = 0.0
    evidence_total = 0.0
    answered = not_assessed = not_applicable = informational = 0
    components: list[ComponentScore] = []

    for c in classifications:
        w = c.question.weight
        if c.state == QuestionState.ANSWERED:
            answered += 1
            value = ANSWER_POINTS[c.response.answer]
            weighted_points += value * w
            weighted_total += w
            evidence_total += w
            has_notes = bool(c.response.notes.strip())
            if has_notes:
                evidence_weighted += w
            components.append(
                ComponentScore(
                    label=c.question_id,
                    value=value,
                    weight=w,
                    contribution=value * w,
                    explanation=(
                        f"Answered '{c.response.answer.value}' (weight {w}); "
                        f"{'supported by notes' if has_notes else 'no supporting notes provided'}."
                    ),
                )
            )
        elif c.state == QuestionState.NOT_ASSESSED:
            not_assessed += 1
            weighted_total += w
            components.append(
                ComponentScore(
                    label=c.question_id,
                    value=0.0,
                    weight=w,
                    contribution=0.0,
                    explanation=(
                        "Not assessed (no response provided) -- scored conservatively as 0 "
                        "for maturity, but not presented as a verified failure."
                    ),
                )
            )
        elif c.state in (QuestionState.NOT_APPLICABLE, QuestionState.NOT_YET_IN_FORCE):
            # Both are excluded from maturity and coverage identically: they
            # carry no weight and cannot lower a score. They share
            # not_applicable_count because CategoryScore's shape is part of
            # the report contract; the ComponentScore explanation below keeps
            # the two distinguishable in the evidence trail.
            not_applicable += 1
            components.append(
                ComponentScore(
                    label=c.question_id,
                    value=0.0,
                    weight=w,
                    contribution=0.0,
                    explanation=(
                        "Not yet in force on the audit date -- excluded from maturity "
                        "and coverage; not a gap."
                        if c.state == QuestionState.NOT_YET_IN_FORCE
                        else "Marked not applicable -- excluded from maturity and coverage."
                    ),
                )
            )
        else:  # INFORMATIONAL
            informational += 1
            components.append(
                ComponentScore(
                    label=c.question_id,
                    value=0.0,
                    weight=w,
                    contribution=0.0,
                    explanation="Free-text/informational response -- excluded from maturity scoring.",
                )
            )

    maturity = (weighted_points / weighted_total * 100) if weighted_total > 0 else 0.0
    applicable_count = answered + not_assessed
    coverage = (answered / applicable_count * 100) if applicable_count > 0 else 100.0
    evidence_confidence = (evidence_weighted / evidence_total * 100) if evidence_total > 0 else 0.0

    return CategoryScore(
        category_id=category_id,
        maturity=round(maturity, 1),
        coverage=round(coverage, 1),
        evidence_confidence=round(evidence_confidence, 1),
        answered_count=answered,
        not_assessed_count=not_assessed,
        not_applicable_count=not_applicable,
        informational_count=informational,
        components=components,
    )


def _weighted_average(category_scores: dict[str, CategoryScore], category_weights: dict[str, float], attr: str) -> float:
    total_weight = sum(category_weights.values())
    if total_weight <= 0:
        return 0.0
    return sum(getattr(category_scores[cid], attr) * w for cid, w in category_weights.items()) / total_weight


def _regulatory_exposure(
    category_scores: dict[str, CategoryScore],
    category_weights: dict[str, float],
    regulatory_mapping: RegulatoryMappingSnapshot | None,
    question_to_category: dict[str, str],
    thresholds: dict | None,
) -> ExposureLevel:
    """Weights category maturity by how much counsel-reviewed, applicable
    regulatory exposure touches that category, instead of by the ordinary
    category_weight. A category with no reviewed regulatory findings
    contributes nothing to regulatory exposure even if its maturity is
    low: low maturity with no regulatory hook is inherent risk, not
    regulatory risk. Falls back to the inherent-exposure calculation if no
    reviewed, applicable mappings exist anywhere -- there's nothing
    regulatory-specific yet to weight by.
    """
    reg_weight: dict[str, int] = {cid: 0 for cid in category_weights}
    if regulatory_mapping is not None:
        for ref in regulatory_mapping.references:
            if ref.review_status != ReviewStatus.COUNSEL_REVIEWED:
                continue
            if ref.applicability_status == ApplicabilityStatus.NOT_APPLICABLE:
                continue
            cat = question_to_category.get(ref.control_id)
            if cat in reg_weight:
                reg_weight[cat] += 1

    total_reg_weight = sum(reg_weight.values())
    if total_reg_weight == 0:
        return risk_level(_weighted_average(category_scores, category_weights, "maturity"), thresholds)

    weighted_maturity = sum(category_scores[cid].maturity * w for cid, w in reg_weight.items() if w > 0)
    return risk_level(weighted_maturity / total_reg_weight, thresholds)


def score_assessment(
    template: AssessmentTemplate,
    assessment: AssessmentSnapshot,
    regulatory_mapping: RegulatoryMappingSnapshot | None = None,
    thresholds: dict | None = None,
) -> DeterministicScore:
    assessment.validate_against_template(template)
    classifications = classify(template, assessment)
    grouped = by_category(classifications)

    category_weights = {c.category_id: c.category_weight for c in template.categories}
    question_to_category = {q.question_id: c.category_id for c in template.categories for q in c.questions}

    category_scores: dict[str, CategoryScore] = {
        category.category_id: _score_one_category(category.category_id, grouped.get(category.category_id, []))
        for category in template.categories
    }

    overall_maturity = _weighted_average(category_scores, category_weights, "maturity")
    overall_coverage = _weighted_average(category_scores, category_weights, "coverage")
    overall_evidence = _weighted_average(category_scores, category_weights, "evidence_confidence")

    return DeterministicScore(
        score_version=SCORE_VERSION,
        overall_maturity=round(overall_maturity, 1),
        overall_coverage=round(overall_coverage, 1),
        overall_evidence_confidence=round(overall_evidence, 1),
        inherent_exposure=risk_level(overall_maturity, thresholds),
        regulatory_exposure=_regulatory_exposure(
            category_scores, category_weights, regulatory_mapping, question_to_category, thresholds
        ),
        categories=category_scores,
    )
