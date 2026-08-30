"""Strict Pydantic domain models for the Cynify report engine.

Every object that crosses a trust boundary (client-submitted responses,
Claude's narrative output, job/queue records) is a model defined here and
validated on construction. Nothing downstream re-validates ad hoc -- if it
parsed, it's trustworthy for the fields this module guarantees.

Two categories of "missing data" are handled differently on purpose:
  - A response that is genuinely absent for a question the template defines
    is NOT a validation error -- it's the ordinary "not assessed" case,
    handled by scoring.py/applicability.py as a scored-conservatively gap,
    never as a verified failure (see scoring.py's module docstring).
  - A response, category, or template record that is malformed (missing
    required fields, referencing an ID that doesn't exist in the trusted
    template, duplicated IDs, control characters, oversized text) IS a
    validation error and is rejected outright by the models in this file.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Configured limits -- single source of truth for "reject anything larger
# than configured limits". Import these rather than repeating magic numbers.
# ---------------------------------------------------------------------------
MAX_NOTE_LENGTH = 2000
MAX_QUESTION_TEXT_LENGTH = 500
MAX_CLIENT_NAME_LENGTH = 200
MAX_CATEGORIES = 20
MAX_QUESTIONS_PER_CATEGORY = 100
MAX_ACTIONS = 25
MAX_GAP_BULLETS = 5
MAX_ARTICLE_REFS = 10
MAX_EXPLANATION_LENGTH = 1500
MAX_ACTION_TITLE_LENGTH = 120
MAX_ACTION_DESCRIPTION_LENGTH = 500
MAX_EXECUTIVE_SUMMARY_LENGTH = 2000

SUPPORTED_LOCALES: tuple[str, ...] = ("en", "tr", "fr")

# Control characters, excluding the ordinary whitespace we want to allow
# (tab \x09, newline \x0a, carriage return \x0d).
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def reject_control_characters(value: str, field_name: str) -> str:
    if _CONTROL_CHAR_RE.search(value):
        raise ValueError(f"{field_name} contains control characters")
    return value


class StrictModel(BaseModel):
    """Base class: forbids unknown fields everywhere by default, so a typo'd
    or injected extra key fails validation instead of being silently
    dropped or silently accepted."""

    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class AnswerValue(str, Enum):
    YES = "yes"
    NO = "no"
    PARTIAL = "partial"
    NOT_APPLICABLE = "not_applicable"
    TEXT = "text"


class ApplicabilityStatus(str, Enum):
    APPLICABLE = "applicable"
    POTENTIALLY_APPLICABLE = "potentially_applicable"
    NOT_APPLICABLE = "not_applicable"


class ReviewStatus(str, Enum):
    COUNSEL_REVIEWED = "counsel_reviewed"
    PENDING_REVIEW = "pending_review"


class VerificationStatus(str, Enum):
    """How the FACT behind a citation was established -- a separate axis from
    ReviewStatus, which records legal sign-off.

    The two are deliberately not merged. An engineer checking an article
    number against the consolidated text on EUR-Lex has established that the
    provision says what we claim it says; that is not the same act as counsel
    accepting that it applies to this client. Collapsing them would let
    source-checking masquerade as legal review -- the precise failure this
    engine exists to prevent, applied to ourselves.

    A reference is displayable on either basis, and the report renders which
    one actually applies.
    """

    PRIMARY_SOURCE_VERIFIED = "primary_source_verified"  # legal text or issuing institution
    SECONDARY_SOURCE_VERIFIED = "secondary_source_verified"  # practitioner commentary agreeing across firms
    UNVERIFIED = "unverified"


class RegulatoryFramework(str, Enum):
    KVKK = "KVKK"
    EU_AI_ACT = "EU_AI_ACT"
    GDPR = "GDPR"


class PenaltyTier(str, Enum):
    """The Art. 99 penalty band a regulatory reference sits in.

    Carried as report CONTEXT only. It is deliberately NOT an input to
    severity: findings.py derives severity from the client's answer alone
    (no/partial/not_assessed), and must keep doing so. A large penalty
    ceiling is a fact about the article, not evidence about this client's
    control -- letting it raise severity would manufacture urgency the
    assessment data does not support. test_regulatory.py asserts that no
    scoring or findings code path reads this field.
    """

    ART_5_PROHIBITED = "art_5_prohibited"  # EUR 35M / 7%
    GENERAL = "general"  # EUR 15M / 3% -- most breaches, incl. Art. 50 and GPAI
    MISLEADING_INFO = "misleading_info"  # EUR 7.5M / 1%


class AccessMode(str, Enum):
    """Whether a control can be assessed without client system access.

    OUTSIDE_IN controls are testable from public surfaces alone and are what
    the Article 50 Quick Check sells: no access, no NDA, no evidence request.
    EVIDENCE controls need something the client hands over. The split is a
    property of the control itself, not of any one citation, which is why it
    lives on QuestionTemplate rather than on RegulatoryReference.
    """

    OUTSIDE_IN = "outside_in"
    EVIDENCE = "evidence"


class ReportType(str, Enum):
    AI_USAGE_RISK_AUDIT = "ai_usage_risk_audit"


class ExposureLevel(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class ActionEffort(str, Enum):
    S = "S"
    M = "M"
    L = "L"


class ReportJobStatus(str, Enum):
    QUEUED = "queued"
    CLAIMED = "claimed"
    GENERATING = "generating"
    VALIDATING = "validating"
    UPLOADING = "uploading"
    READY = "ready"
    FAILED = "failed"


TERMINAL_JOB_STATUSES = frozenset({ReportJobStatus.READY, ReportJobStatus.FAILED})

# Four independent version axes, deliberately not collapsed into one number.
# They move on different clocks and a client is entitled to see which:
#   ENGINE_VERSION  -- this codebase's release. Git tags track this.
#   catalog version -- assessment_template.json's template_version: the
#                      question set and weights. A change here makes reports
#                      non-comparable across versions.
#   SCORE_VERSION   -- the scoring model. Unchanged since 1.0.0; a bump here
#                      re-bands previously issued reports.
#   snapshot_id     -- regulatory_mapping.json's citation snapshot.
# See CHANGELOG.md "Version axes".
SCORE_VERSION = "1.0.0"
ENGINE_VERSION = "2.2.0"


# ---------------------------------------------------------------------------
# Template (trusted) -- the canonical rubric. Loaded once from a trusted
# snapshot file/table, never from client input.
# ---------------------------------------------------------------------------


class QuestionTemplate(StrictModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    question_id: str = Field(min_length=1, max_length=64)
    # Localized like CategoryTemplate.name, and for the same reason: the report
    # prints this text verbatim to the client. While it was a bare `str` the
    # Turkish report rendered every control question in English under Turkish
    # headings and Turkish verdicts -- grammatical nonsense that no test could
    # see, because a string is a string.
    question_text: dict[str, str]
    weight: float = Field(gt=0, le=10)

    # Defaults keep every pre-existing template entry valid under
    # extra="forbid": a question that says nothing about access is an
    # evidence-based control, and one that says nothing about activation is
    # in force already.
    access: AccessMode = AccessMode.EVIDENCE
    activates_on: Optional[date] = None

    @field_validator("question_text")
    @classmethod
    def _clean_text(cls, v: dict[str, str]) -> dict[str, str]:
        missing = [loc for loc in SUPPORTED_LOCALES if loc not in v]
        if missing:
            raise ValueError(f"question_text missing locale(s): {missing}")
        cleaned: dict[str, str] = {}
        for locale, text in v.items():
            text = reject_control_characters(text, f"question_text[{locale}]")
            if not text.strip():
                raise ValueError(f"question_text[{locale}] must not be empty")
            if len(text) > MAX_QUESTION_TEXT_LENGTH:
                raise ValueError(
                    f"question_text[{locale}] is {len(text)} chars, exceeds {MAX_QUESTION_TEXT_LENGTH}"
                )
            cleaned[locale] = text
        return cleaned

    def text(self, locale: str) -> str:
        """The question as shown to the client, falling back to English.

        Falling back rather than raising is deliberate: a locale gap should
        degrade one line of a report, not fail the job. The validator above
        makes the gap impossible for a shipped catalog anyway."""
        return self.question_text.get(locale) or self.question_text.get("en", self.question_id)

    def is_active(self, as_of: date) -> bool:
        """A control with a future activation date is dormant: it is not yet
        law, so it must not be scored, must not raise a finding, and must not
        appear in the report as a gap. `as_of` is always passed explicitly --
        never read from the clock here -- so that a report re-run for a past
        audit date reproduces exactly, and so tests can simulate either side
        of an activation date without mocking time."""
        return self.activates_on is None or as_of >= self.activates_on


class CategoryTemplate(StrictModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    category_id: str = Field(min_length=1, max_length=64)
    name: dict[str, str]
    category_weight: float = Field(gt=0, le=100)
    questions: list[QuestionTemplate] = Field(min_length=1, max_length=MAX_QUESTIONS_PER_CATEGORY)

    @field_validator("questions")
    @classmethod
    def _unique_question_ids(cls, v: list[QuestionTemplate]) -> list[QuestionTemplate]:
        ids = [q.question_id for q in v]
        if len(ids) != len(set(ids)):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            raise ValueError(f"duplicate question_id(s) within category: {dupes}")
        return v

    @field_validator("name")
    @classmethod
    def _locale_coverage(cls, v: dict[str, str]) -> dict[str, str]:
        missing = [loc for loc in SUPPORTED_LOCALES if loc not in v]
        if missing:
            raise ValueError(f"category name missing locale(s): {missing}")
        return v


class AssessmentTemplate(StrictModel):
    """The trusted rubric snapshot (successor to weights.json)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    template_id: str = Field(min_length=1, max_length=64)
    template_version: str = Field(min_length=1, max_length=32)
    categories: list[CategoryTemplate] = Field(min_length=1, max_length=MAX_CATEGORIES)

    @field_validator("categories")
    @classmethod
    def _unique_category_ids(cls, v: list[CategoryTemplate]) -> list[CategoryTemplate]:
        ids = [c.category_id for c in v]
        if len(ids) != len(set(ids)):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            raise ValueError(f"duplicate category_id(s): {dupes}")
        return v

    def question_index(self) -> dict[str, dict[str, QuestionTemplate]]:
        return {c.category_id: {q.question_id: q for q in c.questions} for c in self.categories}

    def questions_by_access(
        self, access: AccessMode, as_of: Optional[date] = None
    ) -> list[tuple[str, QuestionTemplate]]:
        """(category_id, question) pairs for one access mode, in template
        order. The OUTSIDE_IN subset is the Article 50 Quick Check's scope --
        the controls assessable from public surfaces with no client system
        access -- so it has to be derivable from the catalog itself rather
        than duplicated in a product-side list that would drift from it.

        Passing `as_of` filters out controls not yet in force on that date,
        so a Quick Check run before 2 Dec 2026 does not scope in prohibitions
        that do not yet apply.
        """
        return [
            (c.category_id, q)
            for c in self.categories
            for q in c.questions
            if q.access is access and (as_of is None or q.is_active(as_of))
        ]

    def category_ids(self) -> set[str]:
        return {c.category_id for c in self.categories}


# ---------------------------------------------------------------------------
# Client-submitted input
# ---------------------------------------------------------------------------


class Response(StrictModel):
    """A single client-submitted answer.

    Deliberately has no `question_text` field: canonical question text is
    never accepted from client input, only looked up from the trusted
    AssessmentTemplate by (category_id, question_id). This is what makes
    "modified question text from client input" structurally impossible
    rather than merely discouraged.
    """

    category_id: str = Field(min_length=1, max_length=64)
    question_id: str = Field(min_length=1, max_length=64)
    answer: AnswerValue
    notes: str = Field(default="", max_length=MAX_NOTE_LENGTH)

    @field_validator("notes")
    @classmethod
    def _clean_notes(cls, v: str) -> str:
        return reject_control_characters(v, "notes")


class AssessmentSnapshot(StrictModel):
    """Immutable input snapshot: client identity + responses, meaningful
    only in combination with a specific AssessmentTemplate version. A
    ReportJob references one of these by ID -- never a live, mutable
    response table queried mid-generation (see jobs.py)."""

    assessment_id: str = Field(min_length=1, max_length=64)
    org_id: str = Field(min_length=1, max_length=64)
    client_name: str = Field(min_length=1, max_length=MAX_CLIENT_NAME_LENGTH)
    audit_date: date
    template_id: str = Field(min_length=1, max_length=64)
    template_version: str = Field(min_length=1, max_length=32)
    responses: list[Response] = Field(min_length=1)

    @field_validator("client_name")
    @classmethod
    def _clean_client_name(cls, v: str) -> str:
        return reject_control_characters(v, "client_name")

    @field_validator("responses")
    @classmethod
    def _unique_responses(cls, v: list[Response]) -> list[Response]:
        keys = [(r.category_id, r.question_id) for r in v]
        if len(keys) != len(set(keys)):
            dupes = sorted({k for k in keys if keys.count(k) > 1})
            raise ValueError(f"duplicate (category_id, question_id) response(s): {dupes}")
        return v

    def validate_against_template(self, template: AssessmentTemplate) -> None:
        """Cross-checks every response against the trusted template.
        Responses naming a category_id or question_id the template doesn't
        define are rejected outright -- this is the "unknown control ID"
        rejection the spec requires, distinct from an ordinary unanswered
        question (which simply has no Response object at all)."""
        if template.template_id != self.template_id or template.template_version != self.template_version:
            raise ValueError(
                "assessment snapshot references template "
                f"{self.template_id}@{self.template_version}, but was validated against "
                f"{template.template_id}@{template.template_version}"
            )
        index = template.question_index()
        for r in self.responses:
            if r.category_id not in index:
                raise ValueError(f"response references unknown category_id '{r.category_id}'")
            if r.question_id not in index[r.category_id]:
                raise ValueError(
                    f"response references unknown question_id '{r.question_id}' "
                    f"in category '{r.category_id}'"
                )


# ---------------------------------------------------------------------------
# Deterministic scoring output (code-computed, never model-generated)
# ---------------------------------------------------------------------------


class ComponentScore(StrictModel):
    label: str
    value: float
    weight: float
    contribution: float
    explanation: str


class CategoryScore(StrictModel):
    category_id: str
    maturity: float = Field(ge=0, le=100)
    coverage: float = Field(ge=0, le=100)
    evidence_confidence: float = Field(ge=0, le=100)
    answered_count: int = Field(ge=0)
    not_assessed_count: int = Field(ge=0)
    not_applicable_count: int = Field(ge=0)
    informational_count: int = Field(ge=0)
    components: list[ComponentScore]


class DeterministicScore(StrictModel):
    """The full, code-computed scoring result for one assessment snapshot.
    Every number here is reproducible from (snapshot, template, config) --
    nothing here is model-generated, and `score_version` is recorded so a
    later change to the scoring formula never silently reinterprets an old
    report's numbers."""

    score_version: str = SCORE_VERSION
    overall_maturity: float = Field(ge=0, le=100)
    overall_coverage: float = Field(ge=0, le=100)
    overall_evidence_confidence: float = Field(ge=0, le=100)
    inherent_exposure: ExposureLevel
    regulatory_exposure: ExposureLevel
    categories: dict[str, CategoryScore]


# ---------------------------------------------------------------------------
# Findings & actions (deterministic; Claude only supplies wording later)
# ---------------------------------------------------------------------------


class Finding(StrictModel):
    """A deterministic, code-derived gap tied to one response. The model
    never invents findings -- it only narrates ones that already exist."""

    finding_id: str = Field(min_length=1, max_length=64)
    category_id: str
    question_id: str
    severity: ExposureLevel
    basis: str  # e.g. "no" / "partial" / "not_assessed"


class Action(StrictModel):
    action_id: str = Field(min_length=1, max_length=64)
    rank: int = Field(ge=1)
    category_id: str
    finding_ids: list[str] = Field(default_factory=list)
    effort: ActionEffort
    risk: ExposureLevel
    phase: int = Field(ge=1, le=3)
    owner: Optional[str] = Field(default=None, max_length=200)
    due_date: Optional[date] = None

    @field_validator("owner")
    @classmethod
    def _clean_owner(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return reject_control_characters(v, "owner")


# ---------------------------------------------------------------------------
# Regulatory mapping -- pre-resolved and versioned. Article selection lives
# here, in data, never inside the Claude prompt (see regulatory.py).
# ---------------------------------------------------------------------------


class RegulatoryReference(StrictModel):
    control_id: str = Field(min_length=1, max_length=64)  # a question_id
    framework: RegulatoryFramework
    source_version: str = Field(min_length=1, max_length=32)
    article_ref: str = Field(min_length=1, max_length=64)
    applicability_status: ApplicabilityStatus
    review_status: ReviewStatus

    # How the underlying fact was established, and against what. Defaults to
    # UNVERIFIED so a reference that says nothing about its basis is never
    # treated as evidenced.
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    verified_on: Optional[date] = None
    verification_source: Optional[str] = Field(default=None, max_length=120)

    # Report context only -- see PenaltyTier's docstring for why this must
    # never reach severity derivation.
    penalty_tier: Optional[PenaltyTier] = None

    # Phase D (Turkiye dual annotation) schema support. Deliberately empty
    # for now: the Turkish operational sources could not be verified, and an
    # unverified annotation is exactly what this engine refuses to emit. The
    # field exists so Phase D can be filled in without a migration.
    tr_annotation: Optional[str] = None

    @field_validator("article_ref")
    @classmethod
    def _clean_article_ref(cls, v: str) -> str:
        return reject_control_characters(v, "article_ref")

    @field_validator("tr_annotation")
    @classmethod
    def _clean_tr_annotation(cls, v: Optional[str]) -> Optional[str]:
        return v if v is None else reject_control_characters(v, "tr_annotation")

    @field_validator("verification_source")
    @classmethod
    def _clean_verification_source(cls, v: Optional[str]) -> Optional[str]:
        return v if v is None else reject_control_characters(v, "verification_source")

    @model_validator(mode="after")
    def _verification_claim_must_carry_its_evidence(self) -> "RegulatoryReference":
        """A verification claim without a date and a named source is exactly
        the unevidenced assertion this engine refuses elsewhere. Enforced at
        the model so it cannot be skipped by any code path."""
        if self.verification_status is not VerificationStatus.UNVERIFIED:
            missing = [
                name
                for name, value in (("verified_on", self.verified_on), ("verification_source", self.verification_source))
                if value is None
            ]
            if missing:
                raise ValueError(
                    f"verification_status '{self.verification_status.value}' requires {', '.join(missing)}"
                )
        return self

    @property
    def is_displayable(self) -> bool:
        """Either basis lets a reference be shown: counsel sign-off, or the
        fact verified against a primary source. Anything else renders as
        'Requires legal review' rather than as an article number."""
        return (
            self.review_status is ReviewStatus.COUNSEL_REVIEWED
            or self.verification_status is VerificationStatus.PRIMARY_SOURCE_VERIFIED
        )


class RegulatoryMappingSnapshot(StrictModel):
    """The versioned, pre-resolved regulatory mapping input."""

    snapshot_id: str = Field(min_length=1, max_length=64)
    references: list[RegulatoryReference] = Field(default_factory=list)

    @field_validator("references")
    @classmethod
    def _unique_refs(cls, v: list[RegulatoryReference]) -> list[RegulatoryReference]:
        keys = [(r.control_id, r.framework, r.article_ref) for r in v]
        if len(keys) != len(set(keys)):
            dupes = sorted({k for k in keys if keys.count(k) > 1})
            raise ValueError(f"duplicate regulatory reference(s): {dupes}")
        return v


# ---------------------------------------------------------------------------
# Narrative contract -- everything (and ONLY what) Claude may return.
# ---------------------------------------------------------------------------

# Phrases that assert a legal conclusion the model is not authorized to make
# unless a specific, reviewed finding explicitly permits it (checked in
# narrative.py, which has access to that review context; this module just
# defines the phrase list both narrative.py and its tests import).
PROHIBITED_UNAUTHORIZED_PHRASES: tuple[str, ...] = (
    "direct violation",
    "clearly illegal",
    "guaranteed to result in a fine",
)

# Locale-specific quality patterns. Unlike the list above, which blocks
# unauthorised LEGAL conclusions in any language, these catch constructions
# that are grammatical but say the wrong thing in a specific language.
#
# The Turkish entries exist because a shipped report contained
# "yapay zeka arac kullanimi ... kontrollerin ve politikalarin cok otesine
# gecmis". "X, Y'nin otesine gecmis" reads as X having advanced BEYOND Y in a
# positive sense -- close to praise -- when the intended meaning was that
# adoption has outrun governance, which is a finding against the client. The
# idiomatic forms are "onune gecmis" (got ahead of) or "gerisinde kalmis"
# (lagged behind).
#
# Regexes are matched case-insensitively against every narrative field. A hit
# raises NarrativeValidationError, which the generate() retry loop treats as a
# retryable failure -- so the model gets another attempt rather than the report
# shipping with the wrong sense.
LOCALE_QUALITY_PATTERNS: dict[str, tuple[tuple[str, str], ...]] = {
    "tr": (
        (
            r"(kontrol|politika)\w*\s+(\S+\s+){0,3}ötesine\s+geç",
            "'kontrollerin/politikaların ötesine geçmiş' inverts the sense; use "
            "'önüne geçmiş' or 'kontroller ... gerisinde kalmış'",
        ),
        (
            r"ötesine\s+geç\w*\s+(\S+\s+){0,3}(kontrol|politika)",
            "same inverted construction with the clauses reversed",
        ),
    ),
}


class NarrativeCategoryExplanation(StrictModel):
    category_id: str
    explanation: str = Field(min_length=1, max_length=MAX_EXPLANATION_LENGTH)

    @field_validator("explanation")
    @classmethod
    def _clean(cls, v: str) -> str:
        return reject_control_characters(v, "explanation")


class NarrativeActionWording(StrictModel):
    action_id: str
    title: str = Field(min_length=1, max_length=MAX_ACTION_TITLE_LENGTH)
    description: str = Field(min_length=1, max_length=MAX_ACTION_DESCRIPTION_LENGTH)

    @field_validator("title", "description")
    @classmethod
    def _clean(cls, v: str) -> str:
        return reject_control_characters(v, "action wording")


class NarrativeOutput(StrictModel):
    """Everything Claude is allowed to return. Deliberately excludes score,
    risk severity, roadmap phase, legal articles, permissions, and report
    status -- those are all deterministic and code-owned (see jobs.py,
    findings.py, regulatory.py). Any of those keys appearing in a raw model
    response is a schema violation at parse time, not just an ignored
    field, because StrictModel forbids unknown/extra keys."""

    executive_summary: str = Field(min_length=1, max_length=MAX_EXECUTIVE_SUMMARY_LENGTH)
    category_explanations: list[NarrativeCategoryExplanation] = Field(min_length=1)
    action_wording: list[NarrativeActionWording] = Field(min_length=1)
    translated_locale: Optional[str] = None

    @field_validator("executive_summary")
    @classmethod
    def _clean_summary(cls, v: str) -> str:
        return reject_control_characters(v, "executive_summary")

    @field_validator("category_explanations")
    @classmethod
    def _unique_categories(cls, v: list[NarrativeCategoryExplanation]) -> list[NarrativeCategoryExplanation]:
        ids = [e.category_id for e in v]
        if len(ids) != len(set(ids)):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            raise ValueError(f"duplicate category_id(s) in category_explanations: {dupes}")
        return v

    @field_validator("action_wording")
    @classmethod
    def _unique_actions(cls, v: list[NarrativeActionWording]) -> list[NarrativeActionWording]:
        ids = [e.action_id for e in v]
        if len(ids) != len(set(ids)):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            raise ValueError(f"duplicate action_id(s) in action_wording: {dupes}")
        return v

    @field_validator("translated_locale")
    @classmethod
    def _known_locale(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in SUPPORTED_LOCALES:
            raise ValueError(f"unsupported translated_locale '{v}'")
        return v


# ---------------------------------------------------------------------------
# Report snapshot -- the single immutable bundle a worker renders from.
# ---------------------------------------------------------------------------


class ReportSnapshot(StrictModel):
    snapshot_hash: str
    engine_version: str = ENGINE_VERSION
    template: AssessmentTemplate
    assessment: AssessmentSnapshot
    score: DeterministicScore
    findings: list[Finding]
    actions: list[Action] = Field(max_length=MAX_ACTIONS)
    regulatory_mapping: RegulatoryMappingSnapshot
    branding: dict
    locale: str
    generated_at: datetime

    # The thresholds this report was scored against, carried explicitly so the
    # rendered maturity band is derived from the same numbers as the exposure
    # levels rather than from a default the renderer assumes.
    risk_thresholds: Optional[dict] = None

    @field_validator("locale")
    @classmethod
    def _known_locale(cls, v: str) -> str:
        if v not in SUPPORTED_LOCALES:
            raise ValueError(f"unsupported locale '{v}'")
        return v


# ---------------------------------------------------------------------------
# Job & artifact records
# ---------------------------------------------------------------------------


class ReportJob(StrictModel):
    job_id: str = Field(min_length=1, max_length=64)
    org_id: str = Field(min_length=1, max_length=64)
    assessment_id: str = Field(min_length=1, max_length=64)
    report_id: str = Field(min_length=1, max_length=64)
    report_type: ReportType
    locale: str
    idempotency_key: str = Field(min_length=1, max_length=200)
    status: ReportJobStatus = ReportJobStatus.QUEUED
    correlation_id: str = Field(min_length=1, max_length=64)
    created_at: datetime
    updated_at: datetime
    error_code: Optional[str] = Field(default=None, max_length=64)

    @field_validator("locale")
    @classmethod
    def _known_locale(cls, v: str) -> str:
        if v not in SUPPORTED_LOCALES:
            raise ValueError(f"unsupported locale '{v}'")
        return v


class ReportArtifact(StrictModel):
    report_id: str
    job_id: str
    org_id: str
    assessment_id: str
    storage_path: str
    sha256: str = Field(min_length=64, max_length=64)
    page_count: int = Field(gt=0)
    byte_size: int = Field(gt=0)
    locale: str
    engine_version: str
    generated_at: datetime

    @field_validator("sha256")
    @classmethod
    def _hex(cls, v: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{64}", v):
            raise ValueError("sha256 must be 64 lowercase hex characters")
        return v
