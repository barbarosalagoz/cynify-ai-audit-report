"""The one sentence that may reach a company, and the words it may never contain.

The scanner reports what it observed. It never says a company violates the law,
is non-compliant, or risks a fine: that is a legal conclusion an outside-in scan
cannot reach (products/article50-quick-check/RUNBOOK.md, "Scope honesty"), and the
fine stories circulating in 2026 are fabricated (docs/regulatory/VERIFICATION_LOG.md).
"""
from __future__ import annotations

import re

BANNED_WORDS = [
    "violate", "violates", "violated", "violation", "violations", "violating",
    "illegal", "illegally", "unlawful", "unlawfully",
    "non-compliant", "noncompliant", "non compliant", "non-compliance", "noncompliance",
    "fine", "fines", "fined", "penalty", "penalties", "breach", "breaches", "infringe", "infringes", "infringement",
]
_BANNED_RE = re.compile(r"(?<![\w-])(" + "|".join(re.escape(w) for w in BANNED_WORDS) + r")(?![\w-])", re.IGNORECASE)
MAX_QUOTE = 160


def legal_conclusion_words(text: str) -> list[str]:
    return [m.group(0) for m in _BANNED_RE.finditer(text)]


def assert_no_legal_conclusion(text: str) -> None:
    found = legal_conclusion_words(text)
    if found:
        raise ValueError(f"finding sentence contains legal-conclusion wording: {found}")


def _quote(greeting: str) -> str:
    g = " ".join(greeting.split())
    return g if len(g) <= MAX_QUOTE else g[: MAX_QUOTE - 1].rstrip() + "…"


def finding_sentence(domain: str, greeting: str) -> str:
    """One factual English sentence. If the greeting itself contains a banned word (a greeting can say
    "Hope you're doing fine!"), it is not quoted: the evidence JSON still holds it verbatim."""
    quoted = _quote(greeting).replace("'", "’")
    sentence = f"The chat assistant on {domain} greets visitors with '{quoted}' and does not say it is an AI."
    if legal_conclusion_words(sentence):
        sentence = (f"The chat assistant on {domain} does not say it is an AI in its first message "
                    f"(greeting quoted in the evidence file).")
    if legal_conclusion_words(sentence):  # the domain itself, e.g. fine.nl
        sentence = ("The chat assistant on this site does not say it is an AI in its first message "
                    "(domain and greeting in the evidence file).")
    assert_no_legal_conclusion(sentence)
    return sentence
