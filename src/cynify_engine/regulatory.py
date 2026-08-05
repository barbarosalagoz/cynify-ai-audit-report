"""Regulatory mapping resolution.

Reads the pre-resolved, versioned mapping snapshot and groups references
per category, per framework. Article selection is never performed here or
by the model -- it happens upstream, in the data that populates
RegulatoryMappingSnapshot (models.RegulatoryReference), which is expected
to be produced and maintained by a reviewed compliance workflow, not
generated at report time. This module only filters and groups; it has no
authority to add, remove, or alter a reference.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .models import (
    ApplicabilityStatus,
    AssessmentTemplate,
    RegulatoryFramework,
    RegulatoryMappingSnapshot,
    RegulatoryReference,
    ReviewStatus,
)

REQUIRES_LEGAL_REVIEW = "Requires legal review"  # English default; callers rendering a
NOT_APPLICABLE_DASH = "—"  # locale-aware report should use MappingStatus + i18n instead.


class MappingStatus(str, Enum):
    """The three distinct outcomes a category/framework pairing can land in.
    Deliberately not collapsed into a plain bool: RESOLVED (one or more
    reviewed+applicable articles), NOT_APPLICABLE (reviewed, but none
    applicable to this framework), and REQUIRES_REVIEW (never reviewed for
    this framework at all -- the case where no fabricated article number is
    ever allowed to fill the gap). Locale-aware rendering (pdf_builder.py)
    maps this status to translated text; display() below is an
    English-only convenience for non-locale-aware callers."""

    RESOLVED = "resolved"
    NOT_APPLICABLE = "not_applicable"
    REQUIRES_REVIEW = "requires_review"


@dataclass(frozen=True)
class CategoryRegulatoryMapping:
    category_id: str
    kvkk_refs: list[str]
    kvkk_reviewed: bool
    ai_act_refs: list[str]
    ai_act_reviewed: bool
    gdpr_refs: list[str]
    gdpr_reviewed: bool

    def _refs_and_reviewed(self, framework: RegulatoryFramework) -> tuple[list[str], bool]:
        return {
            RegulatoryFramework.KVKK: (self.kvkk_refs, self.kvkk_reviewed),
            RegulatoryFramework.EU_AI_ACT: (self.ai_act_refs, self.ai_act_reviewed),
            RegulatoryFramework.GDPR: (self.gdpr_refs, self.gdpr_reviewed),
        }[framework]

    def refs(self, framework: RegulatoryFramework) -> list[str]:
        return self._refs_and_reviewed(framework)[0]

    def status(self, framework: RegulatoryFramework) -> MappingStatus:
        refs, reviewed = self._refs_and_reviewed(framework)
        if refs:
            return MappingStatus.RESOLVED
        if reviewed:
            return MappingStatus.NOT_APPLICABLE
        return MappingStatus.REQUIRES_REVIEW

    def display(self, framework: RegulatoryFramework) -> str:
        """English-only convenience. Locale-aware rendering should use
        status() + refs() and look up translated text via i18n instead."""
        refs, reviewed = self._refs_and_reviewed(framework)
        if refs:
            return ", ".join(refs)
        if reviewed:
            return NOT_APPLICABLE_DASH
        return REQUIRES_LEGAL_REVIEW


def _refs_for(
    references: list[RegulatoryReference], control_ids: set[str], framework: RegulatoryFramework
) -> tuple[list[str], bool]:
    reviewed_any = False
    shown: list[str] = []
    for ref in references:
        if ref.control_id not in control_ids or ref.framework != framework:
            continue
        if ref.review_status != ReviewStatus.COUNSEL_REVIEWED:
            continue
        reviewed_any = True
        if ref.applicability_status in (ApplicabilityStatus.APPLICABLE, ApplicabilityStatus.POTENTIALLY_APPLICABLE):
            if ref.article_ref not in shown:
                shown.append(ref.article_ref)
    return shown, reviewed_any


def resolve_category_mapping(
    template: AssessmentTemplate,
    mapping: RegulatoryMappingSnapshot,
    category_id: str,
) -> CategoryRegulatoryMapping:
    category = next((c for c in template.categories if c.category_id == category_id), None)
    if category is None:
        raise ValueError(f"unknown category_id '{category_id}'")
    control_ids = {q.question_id for q in category.questions}

    kvkk_refs, kvkk_reviewed = _refs_for(mapping.references, control_ids, RegulatoryFramework.KVKK)
    ai_act_refs, ai_act_reviewed = _refs_for(mapping.references, control_ids, RegulatoryFramework.EU_AI_ACT)
    gdpr_refs, gdpr_reviewed = _refs_for(mapping.references, control_ids, RegulatoryFramework.GDPR)

    return CategoryRegulatoryMapping(
        category_id=category_id,
        kvkk_refs=kvkk_refs,
        kvkk_reviewed=kvkk_reviewed,
        ai_act_refs=ai_act_refs,
        ai_act_reviewed=ai_act_reviewed,
        gdpr_refs=gdpr_refs,
        gdpr_reviewed=gdpr_reviewed,
    )


def resolve_all(
    template: AssessmentTemplate, mapping: RegulatoryMappingSnapshot
) -> dict[str, CategoryRegulatoryMapping]:
    return {c.category_id: resolve_category_mapping(template, mapping, c.category_id) for c in template.categories}
