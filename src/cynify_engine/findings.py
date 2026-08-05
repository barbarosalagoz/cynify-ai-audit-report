"""Deterministic findings and action-plan derivation.

Findings, their severity, and every scheduling decision in the action plan
(risk, roadmap phase, due date) come entirely from
(template, assessment, score) -- never from the model. Claude is only ever
asked to *narrate* an already-computed action_id (see narrative.py); it
cannot invent, reorder, resize, or reprioritize the plan.
"""
from __future__ import annotations

from datetime import date, timedelta

from .applicability import QuestionState, classify
from .models import (
    Action,
    ActionEffort,
    AssessmentSnapshot,
    AssessmentTemplate,
    DeterministicScore,
    ExposureLevel,
    Finding,
    MAX_ACTIONS,
)
from .scoring import risk_level

ACTION_RISK_LEVELS = [ExposureLevel.LOW, ExposureLevel.MEDIUM, ExposureLevel.HIGH]

_FINDING_SEVERITY_FROM_BASIS = {
    "no": ExposureLevel.HIGH,
    "partial": ExposureLevel.MEDIUM,
    "not_assessed": ExposureLevel.MEDIUM,
}


def derive_findings(template: AssessmentTemplate, assessment: AssessmentSnapshot) -> list[Finding]:
    """A finding exists for every response of 'no' or 'partial', and for
    every question left not-assessed. 'yes', 'not_applicable', and 'text'
    responses never produce a finding."""
    findings: list[Finding] = []
    for c in classify(template, assessment):
        if c.state == QuestionState.ANSWERED and c.response.answer.value in ("no", "partial"):
            basis = c.response.answer.value
        elif c.state == QuestionState.NOT_ASSESSED:
            basis = "not_assessed"
        else:
            continue
        findings.append(
            Finding(
                finding_id=f"finding_{c.category_id}_{c.question_id}",
                category_id=c.category_id,
                question_id=c.question_id,
                severity=_FINDING_SEVERITY_FROM_BASIS[basis],
                basis=basis,
            )
        )
    return findings


def derive_action_risk(category_maturity: float, rank: int, total_actions: int, thresholds: dict | None = None) -> ExposureLevel:
    """The top third of ranked actions (most urgent) escalate one level
    above their category's baseline risk; the bottom third de-escalate one
    level; the middle third keep the baseline. Prevents every action from
    defaulting to the same severity."""
    baseline = risk_level(category_maturity, thresholds)
    idx = ACTION_RISK_LEVELS.index(baseline)
    third = max(1, total_actions // 3)
    if rank <= third:
        idx = min(idx + 1, len(ACTION_RISK_LEVELS) - 1)
    elif rank > total_actions - third:
        idx = max(idx - 1, 0)
    return ACTION_RISK_LEVELS[idx]


def derive_action_phase(rank: int, effort: ActionEffort, total_actions: int) -> int:
    """Baseline phase from rank position (first ~40% of ranked actions ->
    phase 1, next ~30% -> phase 2, remainder -> phase 3), then nudged by
    effort: S pulls one phase earlier, L pushes one phase later, M keeps
    the baseline."""
    p1_cutoff = max(1, round(total_actions * 0.4))
    p2_cutoff = max(p1_cutoff + 1, round(total_actions * 0.7))
    if rank <= p1_cutoff:
        baseline = 1
    elif rank <= p2_cutoff:
        baseline = 2
    else:
        baseline = 3
    if effort == ActionEffort.S:
        return max(1, baseline - 1)
    if effort == ActionEffort.L:
        return min(3, baseline + 1)
    return baseline


def _estimate_effort(finding_count: int) -> ActionEffort:
    if finding_count <= 1:
        return ActionEffort.S
    if finding_count <= 3:
        return ActionEffort.M
    return ActionEffort.L


def derive_action_plan(
    template: AssessmentTemplate,
    findings: list[Finding],
    score: DeterministicScore,
    audit_date: date,
    thresholds: dict | None = None,
    max_actions: int = MAX_ACTIONS,
) -> list[Action]:
    """One action per category that has at least one finding, ranked
    worst-maturity-first (ties broken by finding count, then category_id
    for full reproducibility -- never insertion order alone).

    `owner` is left unassigned (None): the engine has no organizational
    identity data to assign a human owner from. `due_date` is deterministic:
    audit_date + 30 days per roadmap phase.
    """
    findings_by_category: dict[str, list[Finding]] = {}
    for f in findings:
        findings_by_category.setdefault(f.category_id, []).append(f)

    ranked_categories = sorted(
        findings_by_category.keys(),
        key=lambda cid: (score.categories[cid].maturity, -len(findings_by_category[cid]), cid),
    )[:max_actions]

    total = len(ranked_categories)
    actions: list[Action] = []
    for i, cid in enumerate(ranked_categories, start=1):
        cat_findings = findings_by_category[cid]
        effort = _estimate_effort(len(cat_findings))
        risk = derive_action_risk(score.categories[cid].maturity, i, total, thresholds)
        phase = derive_action_phase(i, effort, total)
        actions.append(
            Action(
                action_id=f"action_{cid}",
                rank=i,
                category_id=cid,
                finding_ids=[f.finding_id for f in cat_findings],
                effort=effort,
                risk=risk,
                phase=phase,
                owner=None,
                due_date=audit_date + timedelta(days=30 * phase),
            )
        )
    return actions
