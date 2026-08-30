"""Regulatory timeline, forward-looking horizon, maturity bands, and the
unified version block.

The horizon's whole value is that it is profile-dependent: a client with no
generative systems must not be told about the machine-readable marking
deadline. That property is asserted here from both directions.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from cynify_engine import i18n
from cynify_engine.horizon import (
    TIMELINE,
    MilestoneBasis,
    controls_for,
    relevant_horizon,
    upcoming,
)
from cynify_engine.jobs import build_report_snapshot
from cynify_engine.models import (
    AssessmentSnapshot,
    AssessmentTemplate,
    RegulatoryMappingSnapshot,
    Response,
)
from cynify_engine.scoring import STRONG_BAND_MIN, maturity_band, score_assessment

REPO_ROOT = Path(__file__).resolve().parent.parent
AUDIT_DATE = date(2026, 8, 30)


def _load(name: str) -> dict:
    with (REPO_ROOT / name).open("r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def catalog() -> AssessmentTemplate:
    return AssessmentTemplate.model_validate(_load("assessment_template.json"))


@pytest.fixture
def catalog_mapping() -> RegulatoryMappingSnapshot:
    return RegulatoryMappingSnapshot.model_validate(_load("regulatory_mapping.json"))


@pytest.fixture
def thresholds() -> dict:
    return _load("config.json")["risk_thresholds"]


def _assessment(responses: list[Response], audit_date: date = AUDIT_DATE) -> AssessmentSnapshot:
    return AssessmentSnapshot(
        assessment_id="a",
        org_id="o",
        client_name="Test Client",
        audit_date=audit_date,
        template_id="cynify_ai_usage_risk_audit",
        template_version=_load("assessment_template.json")["template_version"],
        responses=responses,
    )


# ---------------------------------------------------------------------------
# Maturity bands
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "score,expected",
    [(0, "critical"), (23, "critical"), (39, "critical"),
     (40, "weak"), (69, "weak"),
     (70, "developing"), (84, "developing"),
     (85, "strong"), (100, "strong")],
)
def test_band_boundaries(score, expected, thresholds):
    assert maturity_band(score, thresholds) == expected


def test_bands_never_contradict_the_exposure_level(thresholds):
    """The reason the boundaries are read from config rather than restated:
    a report must never print 'Weak' beside 'High exposure'."""
    from cynify_engine.scoring import risk_level

    for score in range(0, 101):
        band = maturity_band(score, thresholds)
        risk = risk_level(score, thresholds).value
        if band == "critical":
            assert risk == "High", f"{score}: {band} vs {risk}"
        elif band == "weak":
            assert risk == "Medium", f"{score}: {band} vs {risk}"
        else:
            assert risk == "Low", f"{score}: {band} vs {risk}"


def test_band_derives_from_supplied_thresholds_not_defaults():
    """A client scored against custom thresholds must be banded against those
    same thresholds."""
    custom = {"high_risk_max_score": 10, "medium_risk_max_score": 20}
    assert maturity_band(15, custom) == "weak"
    assert maturity_band(15, None) == "critical"  # default 39/69


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_band_labels_and_legend_exist_per_locale(locale):
    labels = {i18n.t(f"band_{k}", locale) for k in ("critical", "weak", "developing", "strong")}
    assert len(labels) == 4, f"{locale}: band labels are not distinct"
    assert all(not lbl.startswith("band_") for lbl in labels)

    legend = i18n.t("band_legend", locale)
    for token in ("{high}", "{weak_from}", "{medium}", "{dev_from}", "{strong_to}", "{strong_from}"):
        assert token in legend, f"{locale}: legend missing {token}"


def test_band_legend_states_its_own_derivation(thresholds):
    """The legend has to say where the numbers come from, or the band is just
    another unexplained number on the page."""
    rendered = i18n.t("band_legend", "en").format(
        high=39, weak_from=40, medium=69, dev_from=70, strong_to=84, strong_from=85
    )
    assert "derive" in rendered.lower()
    assert "39" in rendered and "69" in rendered


# ---------------------------------------------------------------------------
# Timeline integrity
# ---------------------------------------------------------------------------


def test_timeline_is_ordered_and_every_milestone_names_a_source():
    dates = [m.on for m in TIMELINE]
    assert dates == sorted(dates), "timeline milestones must be in date order"
    for m in TIMELINE:
        assert m.source, f"{m.key} has no source"
        assert m.basis in (MilestoneBasis.CONFIRMED, MilestoneBasis.REQUIRES_REVIEW)


def test_sandbox_milestone_is_corrected_not_deferred():
    """An earlier build shipped this row claiming the Article 57 sandbox
    obligation was deferred to 2 Aug 2027. It was not: the Commission's AI Act
    Service Desk text reads 'operational by 2 August 2026', and the Omnibus
    deferred the Annex III and Annex I high-risk regimes instead."""
    sandbox = next(m for m in TIMELINE if m.key == "ms_sandbox_operational")
    assert sandbox.on == date(2026, 8, 2)
    assert sandbox.basis is MilestoneBasis.CONFIRMED
    assert "Article 57" in sandbox.source

    for locale in ("en", "tr", "fr"):
        text = i18n.milestone("ms_sandbox_operational", locale)
        assert "2027" not in text, f"{locale}: sandbox text still references 2027"


def test_unverified_milestones_carry_the_review_basis():
    """The Code of Practice interoperability date is reported but not read off
    a primary source, so it must not render as an established deadline."""
    interop = next(m for m in TIMELINE if m.key == "ms_interop_detection")
    assert interop.basis is MilestoneBasis.REQUIRES_REVIEW
    assert "voluntary" in interop.source.lower()
    assert "50(2)" in i18n.milestone("ms_interop_detection", "en")


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_every_milestone_has_authored_text_in_every_locale(locale):
    for m in TIMELINE:
        text = i18n.milestone(m.key, locale)
        assert text and text != m.key, f"{locale}: no text for {m.key}"


def test_milestone_text_is_genuinely_translated():
    """Guards the silent i18n failure of English falling through."""
    for m in TIMELINE:
        texts = {loc: i18n.milestone(m.key, loc) for loc in ("en", "tr", "fr")}
        assert len(set(texts.values())) == 3, f"{m.key} is not distinct across locales"


def test_upcoming_excludes_past_milestones():
    assert all(m.on > AUDIT_DATE for m in upcoming(AUDIT_DATE))
    assert any(m.on <= AUDIT_DATE for m in TIMELINE), "fixture assumption: some milestones are past"


# ---------------------------------------------------------------------------
# Horizon: profile dependence -- the point of the section
# ---------------------------------------------------------------------------


def test_client_without_generative_systems_is_not_shown_the_marking_deadline(catalog):
    """The explicit requirement. A deployer with no generative systems of its
    own must not be told about the machine-readable marking transitional
    period."""
    responses = [
        Response(category_id="ai_act_transparency", question_id="trn_04", answer="not_applicable"),
        Response(category_id="ai_act_transparency", question_id="trn_05", answer="not_applicable"),
    ]
    keys = {m.key for m in relevant_horizon(catalog, _assessment(responses))}
    assert "ms_marking_grace_ends" not in keys
    assert "ms_interop_detection" not in keys
    # But genuinely universal upcoming obligations still appear.
    assert "ms_new_prohibitions" in keys


def test_client_with_generative_systems_is_shown_the_marking_deadline(catalog):
    """The other direction, so the filter is proved to actually filter rather
    than to be permanently off."""
    responses = [
        Response(category_id="ai_act_transparency", question_id="trn_04", answer="partial"),
        Response(category_id="ai_act_transparency", question_id="trn_05", answer="no"),
    ]
    keys = {m.key for m in relevant_horizon(catalog, _assessment(responses))}
    assert "ms_marking_grace_ends" in keys
    assert "ms_interop_detection" in keys


def test_unanswered_control_still_counts_as_relevant(catalog):
    """Silence is a gap, not a disclaimer. A client who never answered the
    generative questions might have generative systems, so the obligation
    stays on their horizon."""
    responses = [Response(category_id="ai_tool_inventory", question_id="inv_01", answer="yes")]
    keys = {m.key for m in relevant_horizon(catalog, _assessment(responses))}
    assert "ms_marking_grace_ends" in keys


def test_horizon_excludes_timeline_only_context(catalog):
    """The public-authority legacy deadline is reference context; the catalog
    has no control establishing that a client is a public authority, so
    asserting it into their horizon would be a guess."""
    responses = [Response(category_id="ai_tool_inventory", question_id="inv_01", answer="yes")]
    keys = {m.key for m in relevant_horizon(catalog, _assessment(responses))}
    assert "ms_public_authority_legacy" not in keys
    assert any(m.key == "ms_public_authority_legacy" for m in TIMELINE), "still in the timeline"


def test_horizon_respects_the_audit_date(catalog):
    """Re-running a report for an earlier audit reproduces that audit's
    horizon, rather than today's."""
    responses = [Response(category_id="ai_tool_inventory", question_id="inv_01", answer="yes")]
    early = {m.key for m in relevant_horizon(catalog, _assessment(responses, date(2026, 1, 1)))}
    late = {m.key for m in relevant_horizon(catalog, _assessment(responses, date(2028, 1, 1)))}
    assert "ms_transparency_applicable" in early, "Art. 50 was still ahead in Jan 2026"
    assert "ms_transparency_applicable" not in late
    assert late < early


def test_horizon_control_references_exist_in_the_catalog(catalog):
    """A milestone naming a control the catalog has dropped must not print a
    dangling reference into a client report."""
    known = {q.question_id for c in catalog.categories for q in c.questions}
    for m in TIMELINE:
        for cid in controls_for(m, catalog):
            assert cid in known


def test_new_prohibitions_milestone_points_at_the_dormant_control(catalog):
    """The 2 Dec 2026 row and the dormant pol_11 control must agree: the
    milestone is what explains why that control is not yet scored."""
    m = next(x for x in TIMELINE if x.key == "ms_new_prohibitions")
    assert controls_for(m, catalog) == ["pol_11"]
    pol_11 = catalog.question_index()["policy_governance"]["pol_11"]
    assert pol_11.activates_on == m.on


# ---------------------------------------------------------------------------
# Version block
# ---------------------------------------------------------------------------


def test_catalog_version_is_ahead_of_the_previously_published_sample():
    """A shipped sample declared catalog 1.4.0. Numbering the new catalog
    below that would move backwards from what clients already hold."""
    version = _load("assessment_template.json")["template_version"]
    parts = tuple(int(p) for p in version.split("."))
    assert parts > (1, 4, 0), f"catalog {version} is not ahead of the published 1.4.0"


def test_four_version_axes_are_labelled_in_every_locale():
    from cynify_engine.models import ENGINE_VERSION, SCORE_VERSION

    # 2.2.0: the visual redesign. SCORE_VERSION deliberately does not move
    # with it -- the scoring maths is untouched, and bumping it would
    # re-band every previously issued report.
    assert ENGINE_VERSION == "2.2.0"
    assert SCORE_VERSION == "1.0.0", "scoring model did not change; do not bump it silently"

    for locale in ("en", "tr", "fr"):
        for key in ("label_engine_release", "label_control_catalog", "label_scoring_model",
                    "label_regulatory_snapshot", "label_version_note"):
            label = i18n.t(key, locale)
            assert label and label != key, f"{locale}: missing {key}"


def test_snapshot_carries_the_thresholds_it_was_scored_against(catalog, catalog_mapping, brand, thresholds):
    """So the rendered band is derived from the same numbers as the exposure
    levels, rather than from a default the renderer assumes."""
    responses = [Response(category_id="ai_tool_inventory", question_id="inv_01", answer="no")]
    snapshot = build_report_snapshot(
        catalog, _assessment(responses), catalog_mapping, brand, "tr", thresholds
    )
    assert snapshot.risk_thresholds == thresholds
    assert snapshot.engine_version == "2.2.0"  # see the note above


# ---------------------------------------------------------------------------
# The Acme demo fixture -- what actually ships as the public sample
# ---------------------------------------------------------------------------


def test_acme_fixture_loads_against_the_current_catalog(catalog, catalog_mapping, thresholds):
    assessment = AssessmentSnapshot.model_validate(_load("assessment.json"))
    assessment.validate_against_template(catalog)
    score = score_assessment(catalog, assessment, catalog_mapping, thresholds)
    assert 0 <= score.overall_maturity <= 100
    assert score.overall_coverage == 100.0, "every in-force control should be answered or N/A"


def test_acme_dormant_controls_are_excluded_not_failed(catalog):
    """pol_11 and trn_06 activate on 2 Dec 2026 and the audit predates that,
    so they must be dormant rather than counted as gaps. This is the behaviour
    the public sample exists to demonstrate."""
    from cynify_engine.applicability import QuestionState, classify

    assessment = AssessmentSnapshot.model_validate(_load("assessment.json"))
    states = {c.question_id: c.state for c in classify(catalog, assessment)}
    assert states["pol_11"] == QuestionState.NOT_YET_IN_FORCE
    assert states["trn_06"] == QuestionState.NOT_YET_IN_FORCE

    from cynify_engine.findings import derive_findings

    finding_ids = {f.question_id for f in derive_findings(catalog, assessment)}
    assert "pol_11" not in finding_ids
    assert "trn_06" not in finding_ids


def test_acme_horizon_matches_its_profile(catalog):
    """Acme deploys third-party AI but provides no generative systems, so its
    horizon shows the new prohibitions and the high-risk regimes but not the
    marking deadline."""
    assessment = AssessmentSnapshot.model_validate(_load("assessment.json"))
    keys = [m.key for m in relevant_horizon(catalog, assessment)]
    assert "ms_marking_grace_ends" not in keys
    assert "ms_new_prohibitions" in keys
    assert "ms_highrisk_annex_iii" in keys
