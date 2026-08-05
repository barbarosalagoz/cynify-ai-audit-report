"""Loads static PDF chrome content (English / Turkish / French) from
locales/{lang}.json.

Only covers text the code itself renders (headers, table columns, cover
page, the methodology/glossary pages). AI-authored body content (executive
summary, gap analysis, actions, regulatory mapping) is generated directly
in the target language by the Claude prompt.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SUPPORTED_LANGUAGES = ("en", "tr", "fr")
_LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"

_cache: dict[str, dict] = {}


def _load(language: str) -> dict:
    if language not in _cache:
        path = _LOCALES_DIR / f"{language}.json"
        if not path.is_file():
            if language == "en":
                raise FileNotFoundError(f"Missing required locale file: {path}")
            return _load("en")  # fall back to English rather than crash
        with path.open("r", encoding="utf-8") as f:
            _cache[language] = json.load(f)
    return _cache[language]


def t(key: str, language: str) -> str:
    locale = _load(language)
    value = locale.get("strings", {}).get(key)
    if value is not None:
        return value
    return _load("en").get("strings", {}).get(key, key)


def roadmap_phase_label(phase: int, language: str) -> str:
    """phase is 1, 2, or 3."""
    labels = _load(language).get("roadmap_phases", [])
    if 1 <= phase <= len(labels):
        return labels[phase - 1]
    return _load("en").get("roadmap_phases", ["Phase 1", "Phase 2", "Phase 3"])[phase - 1]


def methodology(language: str) -> dict:
    return _load(language).get("methodology", _load("en")["methodology"])


def category_description(category_id: str, language: str) -> str:
    descriptions = methodology(language).get("category_descriptions", {})
    if category_id in descriptions:
        return descriptions[category_id]
    return methodology("en").get("category_descriptions", {}).get(category_id, "")


def glossary(language: str) -> list[dict[str, str]]:
    return _load(language).get("glossary", _load("en")["glossary"])


def not_assessed_line(count: int, language: str) -> str:
    """'N question(s) could not be assessed...', correctly pluralized.

    English and French both inflect the noun for count; Turkish doesn't
    (no plural marker after a numeral — "1 soru" / "2 soru", never
    "sorular"), so only the count itself varies there.
    """
    if language == "tr":
        return f"{count} soru değerlendirilemedi (yanıt verilmedi)"
    if language == "fr":
        if count == 1:
            return "1 question n'a pas pu être évaluée (aucune réponse fournie)"
        return f"{count} questions n'ont pas pu être évaluées (aucune réponse fournie)"
    noun = "question" if count == 1 else "questions"
    return f"{count} {noun} could not be assessed (no answer provided)"
