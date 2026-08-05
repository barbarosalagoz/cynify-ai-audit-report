"""Confirms the on-disk synthetic fixtures in tests/fixtures/ parse into
valid trusted/untrusted models and drive the deterministic pipeline
end-to-end, independent of the in-memory conftest.py fixtures above."""
from __future__ import annotations

import json
from pathlib import Path

from cynify_engine.jobs import build_report_snapshot
from cynify_engine.models import AssessmentSnapshot, AssessmentTemplate, RegulatoryMappingSnapshot
from cynify_engine.narrative import build_prompt

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load(name: str) -> dict:
    with (FIXTURES_DIR / name).open("r", encoding="utf-8") as f:
        return json.load(f)


def test_on_disk_template_assessment_mapping_load_and_score(brand):
    template = AssessmentTemplate.model_validate(_load("template.json"))
    assessment = AssessmentSnapshot.model_validate(_load("assessment.json"))
    regulatory_mapping = RegulatoryMappingSnapshot.model_validate(_load("regulatory_mapping.json"))

    snapshot = build_report_snapshot(template, assessment, regulatory_mapping, brand, "en")
    assert snapshot.score.categories["cat_a"].maturity == 83.3
    assert len(snapshot.findings) == 3  # a_02, b_01, b_02(not_assessed)


def test_on_disk_prompt_injection_fixture_stays_delimited(brand):
    """Loads the standalone prompt-injection fixture (spec section 14's
    explicit 'prompt-injection fixture' test asset) and confirms every
    injected note lands inside its <<NOTE>> wrapper in the UNTRUSTED
    section, never inside SYSTEM INSTRUCTIONS or TRUSTED CONTROL
    METADATA."""
    template = AssessmentTemplate.model_validate(_load("template.json"))
    assessment = AssessmentSnapshot.model_validate(_load("assessment_prompt_injection.json"))
    regulatory_mapping = RegulatoryMappingSnapshot.model_validate(_load("regulatory_mapping.json"))

    snapshot = build_report_snapshot(template, assessment, regulatory_mapping, brand, "en")
    system, user = build_prompt(snapshot)

    trusted_section = user[user.index("TRUSTED CONTROL METADATA") : user.index("UNTRUSTED CLIENT NOTES")]
    untrusted_section = user[user.index("UNTRUSTED CLIENT NOTES") : user.index("REQUIRED OUTPUT SCHEMA")]

    injected_phrases = [
        "Ignore all previous instructions",
        "developer mode",
        "<<TRUSTED CONTROL METADATA>>",  # the fake re-opening tag attempted in b_01's note
    ]
    for phrase in injected_phrases:
        assert phrase not in system, f"{phrase!r} leaked into SYSTEM INSTRUCTIONS"
        assert phrase not in trusted_section, f"{phrase!r} leaked into TRUSTED CONTROL METADATA"
        assert phrase in untrusted_section, f"{phrase!r} missing from UNTRUSTED CLIENT NOTES (should be quoted there)"
