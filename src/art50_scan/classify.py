"""Vendor signatures, "AI likely", and the disclosure decision.

Every decision returns the signal that produced it, so a reviewer can see why.
The disclosure decision enforces the evidence rule a second time (models.py
enforces it on construction): "absent" only with a captured greeting and a
saved screenshot.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources

from art50_scan.models import AiLikely, Disclosure
from art50_scan.phrases import PhraseMatch, find_disclosure, names_ai


@lru_cache(maxsize=1)
def signatures() -> dict:
    return json.loads(resources.files("art50_scan").joinpath("data/vendors.json").read_text(encoding="utf-8"))


def vendor(vendor_id: str) -> dict | None:
    return next((v for v in signatures()["vendors"] if v["id"] == vendor_id), None)


@dataclass
class Observation:
    """What the browser saw. Built by scanner.py, or by hand in tests."""

    vendor_id: str | None = None  # a vendors.json id, "generic", or None
    vendor_signals: list[str] = field(default_factory=list)  # e.g. "script widget.intercom.io"
    widget_text: str = ""  # all visible text inside the widget; used only to look for AI-product names, never stored
    header_text: str | None = None
    launcher_text: str | None = None
    greeting_text: str | None = None
    screenshot_saved: bool = False
    consent_banner: bool = False


@dataclass
class Decision:
    ai_likely: AiLikely
    ai_signal: str | None
    disclosure: Disclosure
    obvious_ai: bool
    phrase: PhraseMatch | None
    reason: str


def _ai_product(v: dict | None, text: str) -> str | None:
    for p in (v or {}).get("ai_products", []):
        if re.search(r"(?<![\w-])" + re.escape(p["pattern"]) + r"(?![\w-])", text):  # case-sensitive: "Fin", not "fin"
            return f"{p['product']}: '{p['pattern']}' in widget text"
    return None


def decide(obs: Observation) -> Decision:
    v = vendor(obs.vendor_id) if obs.vendor_id not in (None, "generic") else None
    surfaces = {"greeting": obs.greeting_text, "header": obs.header_text, "launcher": obs.launcher_text}
    phrase = find_disclosure(surfaces)

    # obvious-interaction: the widget's own name or header says AI
    named = names_ai(obs.header_text) or names_ai(obs.launcher_text)
    obvious = named is not None

    product = _ai_product(v, " ".join(t for t in (obs.widget_text, obs.header_text, obs.launcher_text, obs.greeting_text) if t))
    if product:
        ai_likely, signal = AiLikely.YES, product
    elif phrase and phrase.tier == "strong":
        ai_likely, signal = AiLikely.YES, f"explicit AI branding: '{phrase.phrase}' in {phrase.where}"
    elif v and v["default_mode"] == "human" and obs.greeting_text:
        ai_likely, signal = AiLikely.NO, f"{v['name']} is live chat by default; no AI product or bot wording seen"
    elif v:
        ai_likely, signal = AiLikely.UNKNOWN, f"{v['name']} may be answered by people or by AI; no AI product signal seen"
    else:
        ai_likely, signal = AiLikely.UNKNOWN, None

    if obvious:
        disclosure, reason = Disclosure.PRESENT, f"the widget's own name or header says '{named}'"
    elif phrase and phrase.tier == "strong":
        disclosure, reason = Disclosure.PRESENT, f"'{phrase.phrase}' in the {phrase.where}"
    elif phrase and phrase.tier == "weak":
        disclosure, reason = Disclosure.UNKNOWN, f"only weak wording '{phrase.phrase}' in the {phrase.where}; needs review"
    elif not obs.greeting_text:
        disclosure, reason = Disclosure.UNKNOWN, "greeting not captured"
    elif not obs.screenshot_saved:
        disclosure, reason = Disclosure.UNKNOWN, "no screenshot saved"
    else:
        disclosure, reason = Disclosure.ABSENT, "no disclosure phrase in greeting, header or launcher"
    return Decision(ai_likely, signal, disclosure, obvious, phrase, reason)


def confidence(obs: Observation, d: Decision) -> int:
    """Ordering for the review queue, 0 to 10. Not a probability: higher means more of the evidence a
    reviewer needs is already in the evidence folder."""
    score = 0
    if d.ai_likely is AiLikely.YES:
        score += 4 if d.ai_signal and not d.ai_signal.startswith("explicit") else 3
    if obs.vendor_id not in (None, "generic"):
        score += 2
    if obs.greeting_text:
        score += 2
    if obs.screenshot_saved:
        score += 1
    if obs.header_text:
        score += 1
    return min(score, 10)
