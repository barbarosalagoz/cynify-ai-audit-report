"""The Article 50 Quick Check's scope must stay derived from the catalog.

The product's credibility rests on it testing exactly what the engine's
OUTSIDE_IN group defines. If someone adds an outside-in control to the catalog
and not to the runbook, the scan silently under-delivers; if someone removes
one, the runbook sends an operator looking for something we no longer assess.
Either way the drift is invisible until a client notices, so it is asserted
here instead.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest

from cynify_engine.models import AccessMode, AssessmentTemplate

REPO_ROOT = Path(__file__).resolve().parent.parent
PRODUCT_DIR = REPO_ROOT / "products" / "article50-quick-check"
RUNBOOK = PRODUCT_DIR / "RUNBOOK.md"
NOTE_EN = PRODUCT_DIR / "findings-note-template.en.md"
NOTE_TR = PRODUCT_DIR / "findings-note-template.tr.md"
OUTREACH = PRODUCT_DIR / "outreach.md"


@pytest.fixture
def catalog() -> AssessmentTemplate:
    with (REPO_ROOT / "assessment_template.json").open("r", encoding="utf-8") as f:
        return AssessmentTemplate.model_validate(json.load(f))


@pytest.fixture
def outside_in_ids(catalog) -> list[str]:
    return [q.question_id for _, q in catalog.questions_by_access(AccessMode.OUTSIDE_IN)]


def test_product_artefacts_exist():
    for path in (RUNBOOK, NOTE_EN, NOTE_TR, OUTREACH):
        assert path.is_file(), f"missing {path.name}"


def test_runbook_scope_table_matches_the_catalog(outside_in_ids):
    """The runbook's control table is the scope an operator works to. It must
    name exactly the catalog's OUTSIDE_IN group -- no more, no fewer."""
    text = RUNBOOK.read_text(encoding="utf-8")
    named = set(re.findall(r"`(pol_\d+|trn_\d+|inv_\d+|data_\d+|acc_\d+|ven_\d+|tra_\d+)`", text))
    assert named == set(outside_in_ids), (
        f"runbook names {sorted(named)}; catalog OUTSIDE_IN is {sorted(outside_in_ids)}"
    )


@pytest.mark.parametrize("note", [NOTE_EN, NOTE_TR], ids=["en", "tr"])
def test_findings_note_covers_every_outside_in_control(note, outside_in_ids):
    text = note.read_text(encoding="utf-8")
    for control_id in outside_in_ids:
        assert control_id in text, f"{note.name} has no section for {control_id}"


def test_runbook_derives_scope_rather_than_hardcoding_it():
    """The runbook must tell the operator where the scope comes from, so the
    next person updates the catalog rather than the prose."""
    text = RUNBOOK.read_text(encoding="utf-8")
    assert "questions_by_access" in text
    assert "AccessMode.OUTSIDE_IN" in text
    assert "test_quick_check_scope.py" in text, "the runbook should name its own guard"


def test_scope_excludes_controls_not_yet_in_force(catalog):
    """A scan run before 2 Dec 2026 must not scope in obligations that do not
    yet apply -- the runbook tells operators to pass as_of for this reason."""
    before = {q.question_id for _, q in catalog.questions_by_access(AccessMode.OUTSIDE_IN, as_of=date(2026, 8, 30))}
    dormant = {
        q.question_id
        for c in catalog.categories
        for q in c.questions
        if q.activates_on and not q.is_active(date(2026, 8, 30))
    }
    assert not (before & dormant)


@pytest.mark.parametrize("note", [NOTE_EN, NOTE_TR], ids=["en", "tr"])
def test_findings_note_states_it_is_not_an_audit(note):
    """The single most important framing on the deliverable."""
    text = note.read_text(encoding="utf-8").lower()
    assert ("external scan" in text) or ("dış tarama" in text)
    assert ("not an audit" in text) or ("denetim değildir" in text)


@pytest.mark.parametrize("note", [NOTE_EN, NOTE_TR], ids=["en", "tr"])
def test_findings_note_carries_the_no_legal_advice_position(note):
    text = note.read_text(encoding="utf-8").lower()
    assert ("legal advice" in text) or ("hukuki danışmanlık" in text)
    assert ("legal counsel" in text) or ("hukuk müşavir" in text)


@pytest.mark.parametrize("note", [NOTE_EN, NOTE_TR], ids=["en", "tr"])
def test_findings_note_states_what_the_scan_cannot_see(note):
    """Scope honesty is part of the argument, not fine print. A findings note
    that lists only what was found implies the finding set is complete."""
    text = note.read_text(encoding="utf-8").lower()
    assert ("cannot" in text) or ("edemez" in text) or ("ulaşamad" in text)
    assert ("decision file" in text) or ("karar dosyas" in text)


@pytest.mark.parametrize("note", [NOTE_EN, NOTE_TR], ids=["en", "tr"])
def test_findings_note_offers_the_upsell_path(note):
    text = note.read_text(encoding="utf-8")
    assert ("Expert AI Governance Report" in text) or ("Uzman Yapay Zekâ Yönetişimi Raporu" in text)


FABRICATED = ["47M", "47 million", "€47", "14 credit-scoring", "14 credit scoring"]


def test_no_product_artefact_cites_fabricated_enforcement():
    """The stories are fabricated and actively circulating. In a cold-outreach
    context they would be both false and the fastest way to lose the
    credibility this product is sold on."""
    for path in (RUNBOOK, NOTE_EN, NOTE_TR, OUTREACH):
        text = path.read_text(encoding="utf-8")
        lowered = text.lower()
        for claim in FABRICATED:
            if claim.lower() in lowered:
                # Permitted only where the artefact is warning against it.
                idx = lowered.index(claim.lower())
                window = lowered[max(0, idx - 260) : idx + 260]
                assert "fabricat" in window, f"{path.name} cites {claim!r} without marking it fabricated"


def test_outreach_makes_no_verdict_before_the_scan():
    """A cold mail must not tell a prospect they are non-compliant. We have not
    looked yet."""
    text = OUTREACH.read_text(encoding="utf-8").lower()
    for phrase in ("you are not compliant", "you are non-compliant", "uyumlu değilsiniz", "ihlal ediyorsunuz"):
        assert phrase not in text


def test_outreach_has_both_languages_and_they_differ():
    text = OUTREACH.read_text(encoding="utf-8")
    assert "## English" in text and "## Türkçe" in text
    en = text.split("## English")[1].split("## Türkçe")[0]
    tr = text.split("## Türkçe")[1]
    assert "2 August 2026" in en
    assert "2 Ağustos 2026" in tr
    # House glossary: Turkish never suffixes the bare "AI" abbreviation.
    assert "yapay zekâ" in tr.lower()
    assert not re.search(r"\bAI['’]", tr)


def test_runbook_requires_the_short_viewport_check():
    """The failure mode a desktop-only check passes. It is the specific defect
    that existed on cynify.io, so the runbook must not leave it optional."""
    text = RUNBOOK.read_text(encoding="utf-8").lower()
    assert "landscape" in text
    assert "844" in text
    assert "not optional" in text or "is not optional" in text


def test_runbook_forbids_asserting_ai_origin_of_content():
    """An outside-in scan observes the absence of a label. It cannot establish
    that content was AI-generated, and saying so would be the overclaim this
    product is positioned against."""
    text = RUNBOOK.read_text(encoding="utf-8").lower()
    assert "do not assert that content is ai-generated" in text
