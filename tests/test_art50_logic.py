"""art50-scan decision logic, without a browser.

The invariants that protect outreach are tested at the model boundary (a row that
breaks them cannot be constructed) and at the decision layer (the decision never
asks for one). Negative cases sit next to each positive one.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from art50_scan import classify
from art50_scan.classify import Observation, confidence, decide
from art50_scan.finding import BANNED_WORDS, finding_sentence, legal_conclusion_words
from art50_scan.models import AiLikely, Disclosure, DomainInput, ScanRecord, Status, normalize_domain
from art50_scan.phrases import find_disclosure

NOW = datetime(2026, 9, 24, 12, 0, tzinfo=timezone.utc)


def record(**kw) -> ScanRecord:
    base = dict(domain="example.com", scan_time_utc=NOW, status=Status.OK)
    base.update(kw)
    return ScanRecord(**base)


# ---- "absent" needs greeting AND screenshot ---------------------------------------


def test_absent_with_greeting_and_screenshot_is_accepted():
    r = record(disclosure=Disclosure.ABSENT, greeting_text="Hi! How can I help?", evidence_screenshot="evidence/example.com/widget.png")
    assert r.disclosure is Disclosure.ABSENT


@pytest.mark.parametrize("greeting, shot", [(None, "x.png"), ("", "x.png"), ("   ", "x.png"), ("Hi!", None), (None, None)])
def test_absent_without_greeting_or_screenshot_cannot_be_constructed(greeting, shot):
    with pytest.raises(ValidationError, match="requires"):
        record(disclosure=Disclosure.ABSENT, greeting_text=greeting, evidence_screenshot=shot)


@pytest.mark.parametrize("greeting, shot", [(None, True), ("Hi! How can I help?", False)])
def test_decision_never_says_absent_without_both(greeting, shot):
    d = decide(Observation(vendor_id="intercom", widget_text="Fin", greeting_text=greeting, screenshot_saved=shot))
    assert d.disclosure is Disclosure.UNKNOWN


def test_decision_says_absent_only_with_both():
    d = decide(Observation(vendor_id="intercom", widget_text="Fin", greeting_text="Hi! How can I help?", screenshot_saved=True))
    assert d.disclosure is Disclosure.ABSENT and d.ai_likely is AiLikely.YES


# ---- the finding sentence -------------------------------------------------------------


def test_finding_sentence_matches_the_spec_shape():
    s = finding_sentence("example.com", "Hi! How can I help?")
    assert s == "The chat assistant on example.com greets visitors with 'Hi! How can I help?' and does not say it is an AI."


@pytest.mark.parametrize("greeting", ["Hope you're doing fine!", "No penalty for asking.", "This is illegal fun", "Fines on sale"])
def test_finding_sentence_never_carries_a_banned_word_even_from_the_greeting(greeting):
    s = finding_sentence("example.com", greeting)
    assert legal_conclusion_words(s) == []
    assert "evidence file" in s


def test_finding_sentence_survives_a_banned_word_in_the_domain():
    s = finding_sentence("fine.nl", "Hi!")
    assert legal_conclusion_words(s) == []


@pytest.mark.parametrize("word", ["violate", "illegal", "non-compliant", "fine"])
def test_record_rejects_a_sentence_with_legal_conclusion(word):
    with pytest.raises(ValidationError, match="legal-conclusion"):
        record(disclosure=Disclosure.ABSENT, ai_likely=AiLikely.YES, greeting_text="Hi", evidence_screenshot="x.png",
               finding_sentence=f"The chat assistant on example.com appears to {word} the rule.")


def test_banned_list_covers_the_spec_words():
    for w in ("violate", "illegal", "non-compliant", "fine"):
        assert w in BANNED_WORDS


def test_finding_sentence_only_for_absent_and_ai_likely_yes():
    ok = dict(greeting_text="Hi", evidence_screenshot="x.png", finding_sentence=finding_sentence("example.com", "Hi"))
    record(disclosure=Disclosure.ABSENT, ai_likely=AiLikely.YES, **ok)
    for ai in (AiLikely.NO, AiLikely.UNKNOWN):
        with pytest.raises(ValidationError, match="only when"):
            record(disclosure=Disclosure.ABSENT, ai_likely=ai, **ok)
    with pytest.raises(ValidationError, match="only when"):
        record(disclosure=Disclosure.UNKNOWN, ai_likely=AiLikely.YES, **ok)


# ---- phrases ---------------------------------------------------------------------------


@pytest.mark.parametrize("text, phrase", [
    ("Hi, I'm an AI assistant", "AI"),
    ("Ich bin ein KI-Assistent", "KI"),
    ("Je suis un assistant IA", "IA"),
    ("Hallo! Ik ben de chatbot van deze winkel", "chatbot"),
    ("Hej! Jag är en chattbot", "chattbot"),
    ("Bonjour, je suis un robot conversationnel", "robot conversationnel"),
    ("Powered by artificial intelligence", "artificial intelligence"),
    ("AI-powered help", "AI"),
    ("KI-gestützte Beratung", "KI"),
])
def test_strong_phrases(text, phrase):
    m = find_disclosure({"greeting": text})
    assert m and m.tier == "strong" and m.phrase.lower() == phrase.lower()


@pytest.mark.parametrize("text", [
    "Send us a mail", "Kai from support here", "Ai, sorry!", "Available via chat", "Contact MAIL team",
    "Het Angebot", "Robotics store", "Hi! How can I help?", "Wij helpen je graag", "Botanical gardens",
])
def test_no_false_disclosure(text):
    assert find_disclosure({"greeting": text}) is None


@pytest.mark.parametrize("text", ["I'm your virtual assistant", "Je suis votre assistant virtuel", "Ik ben je virtuele assistent"])
def test_weak_phrases_are_weak(text):
    m = find_disclosure({"greeting": text})
    assert m and m.tier == "weak"


def test_weak_phrase_never_yields_present_or_absent():
    d = decide(Observation(vendor_id="tidio", widget_text="", greeting_text="I'm your virtual assistant", screenshot_saved=True))
    assert d.disclosure is Disclosure.UNKNOWN and "weak" in d.reason


def test_strong_beats_weak_across_surfaces():
    m = find_disclosure({"greeting": "I'm your virtual assistant", "header": "AI Assistant"})
    assert m.tier == "strong"


# ---- classification ------------------------------------------------------------------


def test_ai_product_is_case_sensitive():
    assert decide(Observation(vendor_id="intercom", widget_text="la fin du mois", greeting_text="Salut", screenshot_saved=True)).ai_likely is AiLikely.UNKNOWN
    assert decide(Observation(vendor_id="intercom", widget_text="Fin", greeting_text="Salut", screenshot_saved=True)).ai_likely is AiLikely.YES


def test_obvious_ai_header_records_present():
    d = decide(Observation(vendor_id="generic", header_text="AI Assistant", greeting_text="Hi!", screenshot_saved=True))
    assert d.obvious_ai and d.disclosure is Disclosure.PRESENT and d.ai_likely is AiLikely.YES


def test_human_live_chat_is_no_only_with_a_greeting():
    assert decide(Observation(vendor_id="livechat", greeting_text="Hi, how can we help?", screenshot_saved=True)).ai_likely is AiLikely.NO
    assert decide(Observation(vendor_id="livechat")).ai_likely is AiLikely.UNKNOWN


def test_mixed_vendor_without_signal_is_unknown():
    d = decide(Observation(vendor_id="zendesk", greeting_text="Hello!", screenshot_saved=True))
    assert d.ai_likely is AiLikely.UNKNOWN and "Zendesk" in d.ai_signal


def test_confidence_orders_evidence():
    strong = Observation(vendor_id="intercom", widget_text="Fin", greeting_text="Hi", header_text="Support", screenshot_saved=True)
    weak = Observation(vendor_id="generic", greeting_text="Hi", screenshot_saved=True)
    assert confidence(strong, decide(strong)) > confidence(weak, decide(weak))


# ---- vendor data file -------------------------------------------------------------------


REQUIRED_VENDORS = {"tidio", "intercom", "zendesk", "crisp", "tawk", "drift", "livechat", "hubspot", "gorgias", "freshchat", "userlike", "trengo"}


def test_vendor_file_has_every_required_vendor_and_shape():
    data = classify.signatures()
    ids = [v["id"] for v in data["vendors"]]
    assert set(ids) == REQUIRED_VENDORS and len(ids) == len(set(ids))
    for v in data["vendors"]:
        assert v["default_mode"] in ("human", "mixed")
        assert v["script_hosts"] or v["globals"] or v["containers"], v["id"]
        for key in ("launcher", "greeting", "header", "containers"):
            assert isinstance(v[key], list)
    assert data["generic"]["selectors"] and data["consent_banners"]["selectors"]


# ---- inputs, status invariants ---------------------------------------------------------


@pytest.mark.parametrize("raw, norm", [("Example.COM", "example.com"), ("https://www.shop.nl/", "www.shop.nl"), ("shop.se.", "shop.se")])
def test_domain_normalisation(raw, norm):
    assert normalize_domain(raw) == norm


@pytest.mark.parametrize("raw", ["", "localhost", "exa mple.com", "-bad.com", "http://"])
def test_bad_domains_rejected(raw):
    with pytest.raises(ValueError):
        normalize_domain(raw)


def test_country_code():
    assert DomainInput(domain="a.nl", country="nl").country == "NL"
    with pytest.raises(ValidationError):
        DomainInput(domain="a.nl", country="Netherlands")


@pytest.mark.parametrize("status", [Status.FAILED, Status.BLOCKED_BY_ROBOTS])
def test_failed_rows_carry_no_observations(status):
    record(status=status, error="timeout")
    with pytest.raises(ValidationError, match="no observations"):
        record(status=status, widget_vendor="intercom")


def test_scan_time_must_be_utc():
    with pytest.raises(ValidationError, match="UTC"):
        record(scan_time_utc=datetime(2026, 9, 24, 12, 0))
