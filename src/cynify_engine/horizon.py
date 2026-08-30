"""Regulatory timeline and forward-looking horizon -- both deterministic.

Two related but distinct sections:

  * The TIMELINE is the regime's dated milestones. It is the same for every
    client and is pure reference data.
  * The HORIZON is the subset of upcoming obligations that actually bear on
    THIS client, derived from the catalog's `activates_on` dates and the
    client's own answers. A client with no generative systems does not see the
    machine-readable marking row.

Every milestone carries a `basis`, and the rule is the same one the regulatory
mapping layer applies to citations: a date is rendered plainly only when the
fact behind it is CONFIRMED in docs/regulatory/VERIFICATION_LOG.md. Anything
else renders with the REQUIRES_REVIEW treatment and a footnote naming what is
unresolved. No milestone is narrated by the model; this module hands the
renderer structured data and the locale files supply the words.

The sandbox milestone is a worked example of why this discipline matters. An
earlier build of this report shipped a row claiming the Article 57 Member State
sandbox obligation had been deferred from 2 August 2026 to 2 August 2027. It
had not: the Commission's own AI Act Service Desk text still reads "operational
by 2 August 2026", and the Digital Omnibus deferred the Annex III and Annex I
high-risk regimes, not Article 57. That row was wrong in a document handed to
prospects. It is corrected here, with its source recorded.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Optional

from .applicability import QuestionState, classify
from .models import AssessmentSnapshot, AssessmentTemplate


class MilestoneBasis(str, Enum):
    """Why a milestone's date is allowed to be stated.

    Mirrors VerificationStatus on the citation side deliberately: the same
    evidence grades, so a reader who understands one understands the other.
    """

    CONFIRMED = "confirmed"  # verified against the legal text or the issuing institution
    REQUIRES_REVIEW = "requires_review"  # reported but not verified to primary source


@dataclass(frozen=True)
class Milestone:
    """One dated regulatory milestone.

    `key` resolves to locale text; nothing here is a translatable string, so a
    milestone cannot be half-translated or invented at render time.
    """

    key: str
    on: date
    basis: MilestoneBasis
    source: str
    # Controls in the catalog that this milestone moves. Empty for milestones
    # that are context rather than something the catalog tests.
    control_ids: tuple[str, ...] = ()
    # When set, the milestone only appears in a client's horizon if at least
    # one of these controls was actually engaged with -- see relevant_horizon.
    requires_any_of: tuple[str, ...] = ()
    # Reference context for the timeline, but not part of any client's horizon
    # unless separately established. The public-authority legacy deadline is
    # the case in point: it binds systems intended for use by public
    # authorities, and the catalog has no control that establishes that, so
    # asserting it into a horizon would be a guess about the client.
    timeline_only: bool = False


VERIFICATION_LOG = "docs/regulatory/VERIFICATION_LOG.md"

# ---------------------------------------------------------------------------
# The timeline. Ordered by date; identical for every client.
# ---------------------------------------------------------------------------
TIMELINE: tuple[Milestone, ...] = (
    Milestone(
        key="ms_prohibitions_applicable",
        on=date(2025, 2, 2),
        basis=MilestoneBasis.CONFIRMED,
        source="Regulation (EU) 2024/1689, Article 113",
        control_ids=("pol_09", "pol_10"),
    ),
    Milestone(
        key="ms_literacy_applicable",
        on=date(2025, 2, 2),
        basis=MilestoneBasis.CONFIRMED,
        source="Regulation (EU) 2024/1689, Article 4",
        control_ids=("tra_01", "tra_08"),
    ),
    Milestone(
        key="ms_gpai_applicable",
        on=date(2025, 8, 2),
        basis=MilestoneBasis.CONFIRMED,
        source="Regulation (EU) 2024/1689, Articles 51-56",
    ),
    Milestone(
        key="ms_penalties_applicable",
        on=date(2025, 8, 2),
        basis=MilestoneBasis.CONFIRMED,
        source="Regulation (EU) 2024/1689, Article 99",
    ),
    # Corrected. The Omnibus did NOT defer this; see the module docstring.
    Milestone(
        key="ms_sandbox_operational",
        on=date(2026, 8, 2),
        basis=MilestoneBasis.CONFIRMED,
        source="Regulation (EU) 2024/1689, Article 57; European Commission AI Act Service Desk",
    ),
    Milestone(
        key="ms_transparency_applicable",
        on=date(2026, 8, 2),
        basis=MilestoneBasis.CONFIRMED,
        source="Regulation (EU) 2024/1689, Article 50; Commission Guidelines C(2026) 5054 final",
        control_ids=("trn_01", "trn_02", "trn_03", "trn_04", "trn_07", "trn_08", "trn_09"),
    ),
    Milestone(
        key="ms_new_prohibitions",
        on=date(2026, 12, 2),
        basis=MilestoneBasis.CONFIRMED,
        source="Regulation (EU) 2026/1744, Article 5(1)(ba), (bb)",
        control_ids=("pol_11",),
    ),
    Milestone(
        key="ms_marking_grace_ends",
        on=date(2026, 12, 2),
        basis=MilestoneBasis.CONFIRMED,
        source="Regulation (EU) 2026/1744, transitional period for Article 50(2)",
        control_ids=("trn_05", "trn_06"),
        # Only relevant to a client that provides generative systems at all.
        requires_any_of=("trn_04", "trn_05", "trn_06"),
    ),
    # Reported across independent legal commentary but not read off the final
    # applicability Article, so it is stated with the review treatment rather
    # than dropped or asserted. VERIFICATION_LOG item 1.
    Milestone(
        key="ms_interop_detection",
        on=date(2027, 2, 2),
        basis=MilestoneBasis.REQUIRES_REVIEW,
        source="Code of Practice on Transparency of AI-Generated Content (voluntary)",
        control_ids=("trn_04",),
        requires_any_of=("trn_04", "trn_05", "trn_06"),
    ),
    Milestone(
        key="ms_highrisk_annex_iii",
        on=date(2027, 12, 2),
        basis=MilestoneBasis.CONFIRMED,
        source="Regulation (EU) 2026/1744 amending Article 113",
    ),
    Milestone(
        key="ms_highrisk_annex_i",
        on=date(2028, 8, 2),
        basis=MilestoneBasis.CONFIRMED,
        source="Regulation (EU) 2026/1744 amending Article 113",
    ),
    Milestone(
        key="ms_public_authority_legacy",
        on=date(2030, 8, 2),
        basis=MilestoneBasis.CONFIRMED,
        source="Regulation (EU) 2024/1689, Article 111",
        timeline_only=True,
    ),
)


def timeline() -> list[Milestone]:
    """The full timeline in date order.

    Sorted here rather than trusting declaration order: an out-of-order entry
    is easy to add and would render a table with 2027 below 2030, which reads
    as a broken document. Declaration order is still asserted in the tests, so
    the source stays readable too.
    """
    return sorted(TIMELINE, key=lambda m: (m.on, m.key))


def upcoming(as_of: date) -> list[Milestone]:
    """Milestones still ahead on the audit date, soonest first."""
    return sorted((m for m in TIMELINE if m.on > as_of), key=lambda m: (m.on, m.key))


def _engaged_control_ids(template: AssessmentTemplate, assessment: AssessmentSnapshot) -> set[str]:
    """Controls the client actually engaged with -- answered anything other
    than not-applicable, or left unanswered while the control is in force.

    A control the client marked not_applicable is a positive statement that it
    does not apply to them, so obligations that hang off it are not their
    horizon. An unanswered one might be, so it counts: silence is a gap, not a
    disclaimer.
    """
    engaged: set[str] = set()
    for c in classify(template, assessment):
        if c.state in (QuestionState.NOT_APPLICABLE, QuestionState.NOT_YET_IN_FORCE):
            continue
        engaged.add(c.question_id)
    return engaged


def relevant_horizon(
    template: AssessmentTemplate,
    assessment: AssessmentSnapshot,
    as_of: Optional[date] = None,
) -> list[Milestone]:
    """The upcoming milestones that bear on THIS client.

    A milestone is included when it is still ahead of the audit date and either
    carries no `requires_any_of` gate, or the client engaged with at least one
    of the gating controls. That is what keeps a client with no generative
    systems from being shown the machine-readable marking deadline.
    """
    on = as_of or assessment.audit_date
    engaged = _engaged_control_ids(template, assessment)
    out: list[Milestone] = []
    for m in upcoming(on):
        if m.timeline_only:
            continue
        if m.requires_any_of and not (set(m.requires_any_of) & engaged):
            continue
        out.append(m)
    return out


def controls_for(milestone: Milestone, template: AssessmentTemplate) -> list[str]:
    """The milestone's control ids that exist in this catalog, in catalog order.

    Filtered against the template rather than trusted blindly: a milestone
    naming a control the catalog has since dropped must not print a dangling
    reference into a client report.
    """
    known = [q.question_id for c in template.categories for q in c.questions]
    return [cid for cid in known if cid in set(milestone.control_ids)]
