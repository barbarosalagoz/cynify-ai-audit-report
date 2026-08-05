"""Deterministic regulatory mapping resolution tests: article selection
lives entirely in pre-reviewed input data, never invented at render time."""
from __future__ import annotations

from cynify_engine.models import RegulatoryFramework
from cynify_engine.regulatory import MappingStatus, resolve_all, resolve_category_mapping


def test_resolved_reference_shown(small_template, regulatory_mapping):
    mapping = resolve_category_mapping(small_template, regulatory_mapping, "cat_a")
    assert mapping.status(RegulatoryFramework.GDPR) == MappingStatus.RESOLVED
    assert mapping.refs(RegulatoryFramework.GDPR) == ["Art. 32"]
    assert mapping.display(RegulatoryFramework.GDPR) == "Art. 32"


def test_never_reviewed_control_requires_legal_review(small_template, regulatory_mapping):
    """cat_b (control b_01/b_02) has no regulatory reference at all in
    the fixture -- must never fabricate an article number."""
    mapping = resolve_category_mapping(small_template, regulatory_mapping, "cat_b")
    assert mapping.status(RegulatoryFramework.GDPR) == MappingStatus.REQUIRES_REVIEW
    assert mapping.refs(RegulatoryFramework.GDPR) == []
    assert mapping.display(RegulatoryFramework.GDPR) == "Requires legal review"


def test_reviewed_not_applicable_vs_never_reviewed_distinction(small_template):
    """Distinguishing 'reviewed, genuinely N/A' from 'never reviewed' is
    the whole point of tracking review_status per framework separately."""
    from cynify_engine.models import ApplicabilityStatus, RegulatoryMappingSnapshot, RegulatoryReference, ReviewStatus

    mapping_snapshot = RegulatoryMappingSnapshot(
        snapshot_id="regmap_na",
        references=[
            RegulatoryReference(
                control_id="a_02", framework=RegulatoryFramework.KVKK, source_version="6698",
                article_ref="N/A", applicability_status=ApplicabilityStatus.NOT_APPLICABLE,
                review_status=ReviewStatus.COUNSEL_REVIEWED,
            ),
        ],
    )
    mapping = resolve_category_mapping(small_template, mapping_snapshot, "cat_a")
    assert mapping.status(RegulatoryFramework.KVKK) == MappingStatus.NOT_APPLICABLE
    assert mapping.display(RegulatoryFramework.KVKK) == "—"
    # A different framework on the same category, never reviewed at all:
    assert mapping.status(RegulatoryFramework.EU_AI_ACT) == MappingStatus.REQUIRES_REVIEW


def test_resolve_all_covers_every_template_category(small_template, regulatory_mapping):
    resolved = resolve_all(small_template, regulatory_mapping)
    assert set(resolved.keys()) == {"cat_a", "cat_b"}


def test_pending_review_status_never_shown(small_template):
    """A reference that exists but is only pending_review (not yet
    counsel_reviewed) must be treated exactly like 'never reviewed' --
    it cannot leak an unreviewed article number into the report."""
    from cynify_engine.models import ApplicabilityStatus, RegulatoryMappingSnapshot, RegulatoryReference, ReviewStatus

    mapping_snapshot = RegulatoryMappingSnapshot(
        snapshot_id="regmap_pending",
        references=[
            RegulatoryReference(
                control_id="a_01", framework=RegulatoryFramework.GDPR, source_version="2016/679",
                article_ref="Art. 99 (not yet reviewed)", applicability_status=ApplicabilityStatus.APPLICABLE,
                review_status=ReviewStatus.PENDING_REVIEW,
            ),
        ],
    )
    mapping = resolve_category_mapping(small_template, mapping_snapshot, "cat_a")
    assert mapping.status(RegulatoryFramework.GDPR) == MappingStatus.REQUIRES_REVIEW
    assert "Art. 99" not in mapping.display(RegulatoryFramework.GDPR)
