"""Weighted 0-100 scoring for the AI Usage Risk Audit questionnaire.

Reads the rubric in weights.json and the client's answers, and produces a
per-category score plus an overall weighted score. Any question defined in
the rubric that has no corresponding answer (or an answer of an unrecognized
type) is flagged as "not assessed" and contributes zero to its category's
score, per the compliance-conservative default of treating gaps as risk.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def load_json(path: str) -> dict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"Required file not found: {path}")
    with p.open("r", encoding="utf-8") as f:
        return json.load(f)


def _localized(value: Any, language: str) -> str:
    """weights.json / config.json store some strings as {"en": ..., "tr": ...}."""
    if isinstance(value, dict):
        return value.get(language, value.get("en", ""))
    return value


def _index_answers(answers_data: dict) -> dict[str, dict[str, dict]]:
    """category_id -> question_id -> answer record"""
    index: dict[str, dict[str, dict]] = {}
    for category in answers_data.get("categories", []):
        cat_id = category["id"]
        index[cat_id] = {a["question_id"]: a for a in category.get("answers", [])}
    return index


def score_categories(weights: dict, answers_data: dict, language: str = "en") -> dict:
    """Compute per-category and overall scores.

    Returns:
        {
          "overall_score": float,
          "overall_risk_answered": int,
          "overall_risk_total": int,
          "categories": {
             cat_id: {
                "name": str,
                "score": float,
                "category_weight": float,
                "answered": [ {question_id, question_text, answer, notes}, ... ],
                "not_assessed": [question_id, ...],
                "informational": [ {question_id, question_text, answer, notes}, ... ],
             }, ...
          }
        }
    """
    answer_values = weights.get("answer_values", {})
    not_assessed_value = weights.get("not_assessed_value", 0.0)
    answer_index = _index_answers(answers_data)

    categories_out: dict[str, dict] = {}
    weighted_category_sum = 0.0
    total_category_weight = 0.0

    for cat_id, cat_def in weights.get("categories", {}).items():
        cat_weight = float(cat_def.get("category_weight", 0))
        questions = cat_def.get("questions", {})
        cat_answers = answer_index.get(cat_id, {})

        weighted_points = 0.0
        weighted_total = 0.0
        answered_out = []
        not_assessed_out = []
        informational_out = []

        for q_id, q_weight in questions.items():
            q_weight = float(q_weight)
            record = cat_answers.get(q_id)

            if record is None:
                not_assessed_out.append(q_id)
                weighted_points += not_assessed_value * q_weight
                weighted_total += q_weight
                continue

            answer_val = record.get("answer")
            score_val = answer_values.get(answer_val, "__unknown__")

            if score_val is None:
                # Explicitly informational (e.g. free-text) — not scored,
                # but still surfaced to the model for gap analysis context.
                informational_out.append(record)
                continue

            if score_val == "__unknown__":
                print(
                    f"WARNING: question '{q_id}' has unrecognized answer "
                    f"'{answer_val}' — treating as not assessed.",
                    file=sys.stderr,
                )
                not_assessed_out.append(q_id)
                weighted_points += not_assessed_value * q_weight
                weighted_total += q_weight
                continue

            answered_out.append(record)
            weighted_points += float(score_val) * q_weight
            weighted_total += q_weight

        category_score = (weighted_points / weighted_total * 100) if weighted_total > 0 else 0.0

        categories_out[cat_id] = {
            "name": _localized(cat_def.get("name", cat_id), language),
            "score": round(category_score, 1),
            "category_weight": cat_weight,
            "answered": answered_out,
            "not_assessed": not_assessed_out,
            "informational": informational_out,
        }

        weighted_category_sum += category_score * cat_weight
        total_category_weight += cat_weight

    overall_score = (weighted_category_sum / total_category_weight) if total_category_weight > 0 else 0.0

    return {
        "overall_score": round(overall_score, 1),
        "categories": categories_out,
    }


def total_question_count(scoring_result: dict) -> int:
    """Total questions accounted for across all categories (answered +
    not-assessed + informational). Used as a fail-fast sanity check: if this
    is 0 while weights.json defines questions, the answers file's category
    or question IDs almost certainly don't match weights.json, and the
    prompt sent to Claude would be empty despite scoring running without
    error (unmatched questions silently become "not assessed" rather than
    raising).
    """
    return sum(
        len(cat["answered"]) + len(cat["not_assessed"]) + len(cat["informational"])
        for cat in scoring_result["categories"].values()
    )


def risk_level(score: float, thresholds: dict) -> str:
    high_max = thresholds.get("high_risk_max_score", 39)
    medium_max = thresholds.get("medium_risk_max_score", 69)
    if score <= high_max:
        return "High"
    if score <= medium_max:
        return "Medium"
    return "Low"


ACTION_RISK_LEVELS = ["Low", "Medium", "High"]


def derive_action_risk(category_score: float, rank: int, total_actions: int, thresholds: dict) -> str:
    """Deterministically derive an action's risk level from its category's
    score and its priority rank, instead of trusting free-form model output
    — which, left to its own judgment on a compliance audit, tends to call
    everything "High" rather than differentiate.

    The baseline is the category's own risk_level() — the same thresholds
    already used to color-code that category's score everywhere else in the
    report, so the two stay consistent. The top third of ranked actions
    (the most urgent) are escalated one level above baseline; the bottom
    third are de-escalated one level; the middle third keep the baseline.
    """
    baseline = risk_level(category_score, thresholds)
    idx = ACTION_RISK_LEVELS.index(baseline)
    third = max(1, total_actions // 3)

    if rank <= third:
        idx = min(idx + 1, len(ACTION_RISK_LEVELS) - 1)
    elif rank > total_actions - third:
        idx = max(idx - 1, 0)

    return ACTION_RISK_LEVELS[idx]


def derive_action_phase(rank: int, effort: str, total_actions: int) -> int:
    """Deterministically assigns an action to roadmap phase 1, 2, or 3
    (Days 0-30 / 31-60 / 61-90) from its rank and effort — not asked of the
    model, so the roadmap can't drift from the rest of the deterministic
    plan or bunch everything into one phase.

    Baseline comes from rank position: the first ~40% of ranked actions are
    phase 1, the next ~30% phase 2, the remainder phase 3 (for 10 actions:
    ranks 1-4 / 5-7 / 8-10). Effort then nudges the baseline: a small ("S",
    days) effort can be pulled one phase earlier since it's quick to slot
    in; a large ("L", quarter+) effort is pushed one phase later since it
    genuinely takes longer, even if the action is high-priority. "M" keeps
    the baseline.
    """
    p1_cutoff = max(1, round(total_actions * 0.4))
    p2_cutoff = max(p1_cutoff + 1, round(total_actions * 0.7))

    if rank <= p1_cutoff:
        baseline = 1
    elif rank <= p2_cutoff:
        baseline = 2
    else:
        baseline = 3

    if effort == "S":
        return max(1, baseline - 1)
    if effort == "L":
        return min(3, baseline + 1)
    return baseline
