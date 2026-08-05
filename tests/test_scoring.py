"""Scoring regression, not_applicable/coverage handling, and
evidence-confidence tests (spec section 5/14)."""
from __future__ import annotations

from cynify_engine.models import ExposureLevel
from cynify_engine.scoring import risk_level, score_assessment


def test_scoring_regression_known_values(small_template, small_assessment):
    """Hand-computed expected values for the small_template/small_assessment
    fixture, pinned as a regression check. cat_a: a_01=yes(w2, notes),
    a_02=partial(w1, no notes), a_03=not_applicable(w1, excluded),
    a_04=text(w1, excluded) -> maturity = (2*1 + 1*0.5) / (2+1) * 100 = 83.3,
    coverage = 2 answered / 2 applicable(=answered, since a_03/a_04 excluded)
    * 100 = 100.0, evidence = 2*1 (a_01 weight) / (2+1 weighted answered) *
    100 = 66.7. cat_b: b_01=no(w1.5), b_02 not_assessed(w1) -> maturity =
    0 / (1.5+1) * 100 = 0.0, coverage = 1 answered / 2 applicable * 100 =
    50.0, evidence = 0 / 1.5 * 100 = 0.0 (b_01 has no notes)."""
    score = score_assessment(small_template, small_assessment)

    cat_a = score.categories["cat_a"]
    assert cat_a.maturity == 83.3
    assert cat_a.coverage == 100.0
    assert round(cat_a.evidence_confidence, 1) == 66.7
    assert cat_a.answered_count == 2
    assert cat_a.not_applicable_count == 1
    assert cat_a.informational_count == 1
    assert cat_a.not_assessed_count == 0

    cat_b = score.categories["cat_b"]
    assert cat_b.maturity == 0.0
    assert cat_b.coverage == 50.0
    assert cat_b.evidence_confidence == 0.0
    assert cat_b.answered_count == 1
    assert cat_b.not_assessed_count == 1

    # overall_maturity: weighted by category_weight (cat_a=60, cat_b=40)
    expected_overall = round((83.3 * 60 + 0.0 * 40) / 100, 1)
    assert score.overall_maturity == expected_overall


def test_not_applicable_excluded_from_maturity_and_coverage(small_template, small_assessment):
    """a_03 is not_applicable: it must not lower cat_a's maturity or
    coverage, and must not appear as a gap anywhere in the deterministic
    findings (see test_findings.py)."""
    score = score_assessment(small_template, small_assessment)
    cat_a = score.categories["cat_a"]
    # If a_03 were treated as a failed control, maturity would drop and the
    # applicable denominator would grow -- coverage would no longer be 100.
    assert cat_a.coverage == 100.0
    assert cat_a.not_applicable_count == 1


def test_not_assessed_never_conflated_with_verified_failure(small_template, small_assessment):
    """not_assessed and 'no' both score 0 for maturity purposes, but only
    coverage/not_assessed_count distinguish "nothing was answered" from
    "the client affirmatively said no". This test asserts the distinction
    survives into the CategoryScore output, not that b_01 vs b_02 look
    identical."""
    score = score_assessment(small_template, small_assessment)
    cat_b = score.categories["cat_b"]
    assert cat_b.not_assessed_count == 1
    assert cat_b.answered_count == 1
    # coverage < 100 signals incompleteness; maturity alone could not
    # distinguish "audited and failing" from "never audited".
    assert cat_b.coverage < 100.0


def test_risk_level_thresholds():
    assert risk_level(0) == ExposureLevel.HIGH
    assert risk_level(39) == ExposureLevel.HIGH
    assert risk_level(40) == ExposureLevel.MEDIUM
    assert risk_level(69) == ExposureLevel.MEDIUM
    assert risk_level(70) == ExposureLevel.LOW
    assert risk_level(100) == ExposureLevel.LOW


def test_regulatory_exposure_differs_from_inherent_when_mapping_provided(small_template, small_assessment, regulatory_mapping):
    """With no regulatory mapping, regulatory_exposure falls back to the
    inherent-style weighted average. With a mapping that concentrates
    reviewed, applicable regulatory hooks on the worse-performing
    category, regulatory_exposure should diverge from inherent_exposure
    (or at least be computed via a different, mapping-aware path) -- this
    test asserts the two calculations are NOT silently identical calls to
    the same function on the same weights when a mapping is supplied that
    only touches cat_a."""
    score_without_mapping = score_assessment(small_template, small_assessment)
    score_with_mapping = score_assessment(small_template, small_assessment, regulatory_mapping)

    # a_01 (cat_a) is the only APPLICABLE+reviewed reference, so regulatory
    # exposure should be driven entirely by cat_a's maturity (83.3), not
    # the category-weight-blended overall maturity.
    assert score_with_mapping.regulatory_exposure == risk_level(83.3)
    assert score_without_mapping.regulatory_exposure == score_without_mapping.inherent_exposure
