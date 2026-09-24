"""Strict records for art50-scan, in the engine's style (cynify_engine.models.StrictModel).

The invariants that matter for outreach are enforced here, on construction, so no
code path can write a row that breaks them:

  - disclosure == "absent" requires a captured greeting AND a saved screenshot.
    Anything less is "unknown". (A finding may reach a real company; "absent" is
    the only value that can become one.)
  - finding_sentence exists only when disclosure == "absent" and ai_likely == "yes",
    and never contains a legal conclusion (see finding.BANNED_WORDS).
  - status == "failed" or "blocked_by_robots" carries no observations.
"""
from __future__ import annotations

import re
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import Field, field_validator, model_validator

from cynify_engine.models import StrictModel, reject_control_characters

MAX_GREETING_LENGTH = 2000
MAX_ERROR_LENGTH = 300
_DOMAIN_RE = re.compile(r"^(?=.{1,253}$)(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))+$")


def normalize_domain(value: str) -> str:
    """A bare hostname: lowercase, no scheme, no path, no port. Raises on anything else."""
    d = value.strip().lower()
    d = re.sub(r"^https?://", "", d).split("/")[0].rstrip(".")
    if not _DOMAIN_RE.match(d):
        raise ValueError(f"not a domain name: {value!r}")
    return d


class Status(str, Enum):
    OK = "ok"
    FAILED = "failed"
    BLOCKED_BY_ROBOTS = "blocked_by_robots"


class AiLikely(str, Enum):
    YES = "yes"
    NO = "no"
    UNKNOWN = "unknown"


class Disclosure(str, Enum):
    PRESENT = "present"
    ABSENT = "absent"
    UNKNOWN = "unknown"


class DomainInput(StrictModel):
    domain: str
    country: Optional[str] = Field(default=None, max_length=2)

    @field_validator("domain")
    @classmethod
    def _domain(cls, v: str) -> str:
        return normalize_domain(v)

    @field_validator("country")
    @classmethod
    def _country(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        v = v.strip().upper()
        if not re.fullmatch(r"[A-Z]{2}", v):
            raise ValueError(f"country must be a two-letter code: {v!r}")
        return v


class ScanRecord(StrictModel):
    """One row of results.csv."""

    domain: str
    country: Optional[str] = None
    scan_time_utc: datetime
    widget_vendor: Optional[str] = None  # vendor id, "generic", "unknown", or None when no widget
    ai_likely: AiLikely = AiLikely.UNKNOWN
    ai_signal: Optional[str] = Field(default=None, max_length=300)
    greeting_text: Optional[str] = Field(default=None, max_length=MAX_GREETING_LENGTH)
    disclosure: Disclosure = Disclosure.UNKNOWN
    obvious_ai: bool = False
    evidence_screenshot: Optional[str] = None
    evidence_url: Optional[str] = None
    status: Status
    error: Optional[str] = Field(default=None, max_length=MAX_ERROR_LENGTH)
    finding_sentence: Optional[str] = None
    disclosure_phrase: Optional[str] = None  # the phrase that decided "present", or the weak phrase that forced "unknown"
    confidence: int = Field(default=0, ge=0, le=10)

    @field_validator("domain")
    @classmethod
    def _domain(cls, v: str) -> str:
        return normalize_domain(v)

    @field_validator("scan_time_utc")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        if v.tzinfo is None or v.utcoffset().total_seconds() != 0:
            raise ValueError("scan_time_utc must be timezone-aware UTC")
        return v

    @field_validator("greeting_text", "ai_signal", "error", "finding_sentence")
    @classmethod
    def _no_control(cls, v: Optional[str], info) -> Optional[str]:
        return None if v is None else reject_control_characters(v, info.field_name)

    @model_validator(mode="after")
    def _invariants(self) -> "ScanRecord":
        if self.disclosure is Disclosure.ABSENT:
            if not self.greeting_text or not self.greeting_text.strip():
                raise ValueError("disclosure 'absent' requires a captured greeting; record 'unknown' instead")
            if not self.evidence_screenshot:
                raise ValueError("disclosure 'absent' requires a saved screenshot; record 'unknown' instead")
        if self.finding_sentence is not None:
            if self.disclosure is not Disclosure.ABSENT or self.ai_likely is not AiLikely.YES:
                raise ValueError("a finding sentence exists only when disclosure is 'absent' and ai_likely is 'yes'")
            from art50_scan.finding import assert_no_legal_conclusion

            assert_no_legal_conclusion(self.finding_sentence)
        if self.obvious_ai and self.disclosure is not Disclosure.PRESENT:
            raise ValueError("an obviously-AI widget records disclosure 'present'")
        if self.status is not Status.OK:
            observed = (self.widget_vendor, self.greeting_text, self.evidence_screenshot, self.finding_sentence)
            if any(v is not None for v in observed) or self.disclosure is not Disclosure.UNKNOWN:
                raise ValueError(f"status {self.status.value!r} carries no observations")
        return self


CSV_COLUMNS = [
    "domain", "country", "scan_time_utc", "widget_vendor", "ai_likely", "ai_signal", "greeting_text",
    "disclosure", "obvious_ai", "evidence_screenshot", "evidence_url", "status", "error", "finding_sentence",
]
REVIEW_COLUMNS = CSV_COLUMNS + ["disclosure_phrase", "confidence"]
