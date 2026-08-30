"""Loads static PDF chrome content (English / Turkish / French) from
locales/{lang}.json, bundled inside this package.

Only covers text the code itself renders (headers, table columns, cover
page, the methodology/glossary pages). AI-authored body content (executive
summary, category explanations, action wording) is generated directly in
the target language by the Claude prompt (see narrative.py).
"""
from __future__ import annotations

import json
from pathlib import Path

SUPPORTED_LANGUAGES = ("en", "tr", "fr")
_LOCALES_DIR = Path(__file__).resolve().parent / "locales"

_cache: dict[str, dict] = {}


def _load(language: str) -> dict:
    if language not in _cache:
        path = _LOCALES_DIR / f"{language}.json"
        if not path.is_file():
            if language == "en":
                raise FileNotFoundError(f"Missing required locale file: {path}")
            return _load("en")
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


def milestone(key: str, language: str) -> str:
    """Regulatory milestone text. Authored per locale like the rest of the
    report chrome -- never generated at report time, so a milestone cannot be
    reworded by the model."""
    text = _load(language).get("milestones", {}).get(key)
    if text is not None:
        return text
    return _load("en").get("milestones", {}).get(key, key)


def format_date(value, language: str) -> str:
    """Prose dates are localised; the glossary rule is ISO 8601 inside tables.
    The timeline is a table, so it stays ISO -- unambiguous across locales and
    sortable by eye."""
    return value.isoformat()


def glossary(language: str) -> list[dict[str, str]]:
    return _load(language).get("glossary", _load("en")["glossary"])


def not_assessed_line(count: int, language: str) -> str:
    """'N question(s) could not be assessed...', correctly pluralized.

    English and French both inflect the noun for count; Turkish doesn't
    (no plural marker after a numeral), so only the count itself varies.
    """
    if language == "tr":
        return f"{count} soru değerlendirilemedi (yanıt verilmedi)"
    if language == "fr":
        if count == 1:
            return "1 question n'a pas pu être évaluée (aucune réponse fournie)"
        return f"{count} questions n'ont pas pu être évaluées (aucune réponse fournie)"
    noun = "question" if count == 1 else "questions"
    return f"{count} {noun} could not be assessed (no answer provided)"
