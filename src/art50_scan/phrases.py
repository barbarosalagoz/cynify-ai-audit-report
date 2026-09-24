"""AI-disclosure phrases, in two tiers.

STRONG phrases say plainly that the visitor is talking to an AI or a bot: finding
one records disclosure "present". WEAK phrases ("virtual assistant", "smart
assistant") are the ones products/article50-quick-check/RUNBOOK.md says do NOT
say it; finding one records disclosure "unknown" with the phrase, so the row goes
to manual review instead of being called either present or absent.

Short acronyms (AI, KI, IA) match only as whole words in capitals, so "Mail",
"Kai", "via" and the Dutch interjection "ai" do not count. Longer phrases match
case-insensitively as whole words.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Whole-word acronyms, case-sensitive. "A.I." is accepted too.
_ACRONYMS = [r"AI", r"A\.I\.", r"KI", r"K\.I\.", r"IA", r"I\.A\."]

STRONG: dict[str, list[str]] = {
    "en": ["artificial intelligence", "AI assistant", "AI agent", "AI chatbot", "chatbot", "chat bot", "bot",
           "virtual agent powered by AI", "automated assistant", "not a human", "not a real person"],
    "nl": ["kunstmatige intelligentie", "AI-assistent", "chatbot", "bot", "geen mens", "geautomatiseerde assistent"],
    "fr": ["intelligence artificielle", "assistant IA", "agent IA", "chatbot", "robot conversationnel", "bot",
           "pas un humain", "assistant automatisé"],
    "sv": ["artificiell intelligens", "AI-assistent", "chattbot", "chatbot", "bot", "inte en människa"],
    "de": ["künstliche Intelligenz", "KI-Assistent", "KI-Agent", "Chatbot", "Bot", "kein Mensch",
           "automatisierter Assistent"],
}

WEAK: dict[str, list[str]] = {
    "en": ["virtual assistant", "digital assistant", "smart assistant", "virtual helper", "virtual agent"],
    "nl": ["virtuele assistent", "digitale assistent", "slimme assistent"],
    "fr": ["assistant virtuel", "assistante virtuelle", "assistant numérique", "assistant intelligent"],
    "sv": ["virtuell assistent", "digital assistent", "smart assistent"],
    "de": ["virtueller Assistent", "digitaler Assistent", "smarter Assistent"],
}


@dataclass(frozen=True)
class PhraseMatch:
    tier: str  # "strong" or "weak"
    phrase: str
    where: str  # "greeting", "header" or "launcher"


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _phrase_re(phrase: str) -> re.Pattern[str]:
    # Whole words; a hyphen or letter next to the phrase means it is part of a longer word.
    return re.compile(r"(?<![\w-])" + re.escape(_norm(phrase)) + r"(?![\w-])", re.IGNORECASE)


# An acronym may be followed by a hyphen ("AI-powered", "KI-gestützt") but not by a letter or digit.
_ACRONYM_RES = [re.compile(r"(?<![\w.-])" + a + r"(?!\w)") for a in _ACRONYMS]
_STRONG_RES = [(p, _phrase_re(p)) for lang in STRONG.values() for p in lang]
_WEAK_RES = [(p, _phrase_re(p)) for lang in WEAK.values() for p in lang]


def find_disclosure(texts: dict[str, str | None]) -> PhraseMatch | None:
    """The strongest disclosure phrase in the given surfaces, or None.

    `texts` maps a surface name ("greeting", "header", "launcher") to its visible text.
    A strong match anywhere wins over a weak one anywhere.
    """
    weak: PhraseMatch | None = None
    for where, raw in texts.items():
        if not raw:
            continue
        text = _norm(raw)
        for rx in _ACRONYM_RES:
            m = rx.search(text)
            if m:
                return PhraseMatch("strong", m.group(0), where)
        for phrase, rx in _STRONG_RES:
            if rx.search(text):
                return PhraseMatch("strong", phrase, where)
        if weak is None:
            for phrase, rx in _WEAK_RES:
                if rx.search(text):
                    weak = PhraseMatch("weak", phrase, where)
                    break
    return weak


def names_ai(text: str | None) -> str | None:
    """A strong phrase in a widget's own name or header, e.g. "AI Assistant": the obvious-interaction case."""
    m = find_disclosure({"header": text})
    return m.phrase if m and m.tier == "strong" else None
