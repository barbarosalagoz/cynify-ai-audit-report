"""Deterministic findings + action-plan derivation tests."""
from __future__ import annotations

from cynify_engine.findings import derive_action_phase, derive_action_plan, derive_action_risk, derive_findings
from cynify_engine.models import ActionEffort, ExposureLevel
from cynify_engine.scoring import score_assessment


def test_derive_findings_only_for_no_partial_not_assessed(small_template, small_assessment):
    findings = derive_findings(small_template, small_assessment)
    bases_by_question = {f.question_id: f.basis for f in findings}

    # a_01=yes, a_03=not_applicable, a_04=text -> no finding.
    assert "a_01" not in bases_by_question
    assert "a_03" not in bases_by_question
    assert "a_04" not in bases_by_question

    # a_02=partial, b_01=no, b_02=not_assessed -> a finding each.
    assert bases_by_question["a_02"] == "partial"
    assert bases_by_question["b_01"] == "no"
    assert bases_by_question["b_02"] == "not_assessed"
    assert len(findings) == 3


def test_findings_are_reproducible(small_template, small_assessment):
    f1 = derive_findings(small_template, small_assessment)
    f2 = derive_findings(small_template, small_assessment)
    assert [f.finding_id for f in f1] == [f.finding_id for f in f2]


def test_derive_action_risk_escalates_top_third_deescalates_bottom_third():
    # baseline maturity 50 -> Medium. 9 actions: ranks 1-3 top third
    # (escalate to High), 4-6 middle (stay Medium), 7-9 bottom (deescalate
    # to Low).
    assert derive_action_risk(50.0, rank=1, total_actions=9) == ExposureLevel.HIGH
    assert derive_action_risk(50.0, rank=3, total_actions=9) == ExposureLevel.HIGH
    assert derive_action_risk(50.0, rank=5, total_actions=9) == ExposureLevel.MEDIUM
    assert derive_action_risk(50.0, rank=7, total_actions=9) == ExposureLevel.LOW
    assert derive_action_risk(50.0, rank=9, total_actions=9) == ExposureLevel.LOW


def test_derive_action_risk_cannot_escalate_past_high_or_below_low():
    assert derive_action_risk(0.0, rank=1, total_actions=3) == ExposureLevel.HIGH  # already High, stays High
    assert derive_action_risk(100.0, rank=3, total_actions=3) == ExposureLevel.LOW  # already Low, stays Low


def test_derive_action_phase_effort_nudges():
    # 10 actions: p1_cutoff=4, p2_cutoff=7. Rank 5 -> baseline phase 2.
    assert derive_action_phase(rank=5, effort=ActionEffort.M, total_actions=10) == 2
    assert derive_action_phase(rank=5, effort=ActionEffort.S, total_actions=10) == 1  # pulled earlier
    assert derive_action_phase(rank=5, effort=ActionEffort.L, total_actions=10) == 3  # pushed later


def test_derive_action_phase_clamped_to_valid_range():
    assert derive_action_phase(rank=1, effort=ActionEffort.S, total_actions=10) == 1  # can't go below 1
    assert derive_action_phase(rank=10, effort=ActionEffort.L, total_actions=10) == 3  # can't exceed 3


def test_derive_action_plan_ranked_worst_maturity_first(small_template, small_assessment):
    score = score_assessment(small_template, small_assessment)
    findings = derive_findings(small_template, small_assessment)
    actions = derive_action_plan(small_template, findings, score, small_assessment.audit_date)

    # cat_b (maturity 0.0) has strictly worse maturity than cat_a (83.3),
    # so it must rank first even though cat_a has more findings.
    assert actions[0].category_id == "cat_b"
    assert actions[0].rank == 1
    assert [a.category_id for a in actions] == sorted({f.category_id for f in findings}, key=lambda cid: (score.categories[cid].maturity, cid))


def test_derive_action_plan_owner_unassigned_and_due_date_from_phase(small_template, small_assessment):
    score = score_assessment(small_template, small_assessment)
    findings = derive_findings(small_template, small_assessment)
    actions = derive_action_plan(small_template, findings, score, small_assessment.audit_date)
    for action in actions:
        assert action.owner is None
        from datetime import timedelta

        assert action.due_date == small_assessment.audit_date + timedelta(days=30 * action.phase)


def test_derive_action_plan_reproducible(small_template, small_assessment):
    score = score_assessment(small_template, small_assessment)
    findings = derive_findings(small_template, small_assessment)
    a1 = derive_action_plan(small_template, findings, score, small_assessment.audit_date)
    a2 = derive_action_plan(small_template, findings, score, small_assessment.audit_date)
    assert [(a.action_id, a.rank, a.risk, a.phase) for a in a1] == [(a.action_id, a.rank, a.risk, a.phase) for a in a2]
