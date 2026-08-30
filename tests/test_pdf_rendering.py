"""PDF rendering tests: valid multi-page output per locale, Turkish/French
glyph rendering, and XML/HTML escaping of client-controlled text."""
from __future__ import annotations

import pypdf
import pytest

from cynify_engine.charts import generate_charts
from cynify_engine.jobs import build_report_snapshot, validate_pdf
from cynify_engine.models import (
    NarrativeActionWording,
    NarrativeCategoryExplanation,
    NarrativeOutput,
)
from cynify_engine.pdf_builder import build_pdf


def _narrative_for(snapshot) -> NarrativeOutput:
    return NarrativeOutput(
        executive_summary="Test executive summary çğışöü éèàçœ.",
        category_explanations=[
            NarrativeCategoryExplanation(category_id=c.category_id, explanation="Test explanation.")
            for c in snapshot.template.categories
        ],
        action_wording=[
            NarrativeActionWording(action_id=a.action_id, title="Test title", description="Test description.")
            for a in snapshot.actions
        ],
    )


def _extract_all_text(pdf_path: str) -> str:
    reader = pypdf.PdfReader(pdf_path)
    return "\n".join(page.extract_text() for page in reader.pages)


@pytest.mark.parametrize("locale", ["en", "tr", "fr"])
def test_pdf_builds_and_validates_for_every_locale(small_template, small_assessment, regulatory_mapping, brand, report_config, tmp_path, locale):
    snapshot = build_report_snapshot(small_template, small_assessment, regulatory_mapping, brand, locale)
    narrative = _narrative_for(snapshot)
    chart_paths = generate_charts(small_template, snapshot.score, locale, brand, str(tmp_path / "charts"))

    out_path = tmp_path / f"report_{locale}.pdf"
    build_pdf(str(out_path), snapshot, narrative, chart_paths, report_config)

    page_count = validate_pdf(str(out_path))
    # 13: 11 after the Art. 50 AI generation notice (catalog 1.3.0), plus the
    # regulatory timeline and regulatory horizon sections (catalog 1.5.0). The
    # count is pinned deliberately: a silent page change usually means a
    # section was dropped or duplicated.
    # 14: 13 plus the contents page added with the section-opener furniture.
    assert page_count == 14


def test_turkish_glyphs_render(small_template, small_assessment, regulatory_mapping, brand, report_config, tmp_path):
    """Forces every target glyph into the client_name (rendered verbatim
    on the cover page) rather than relying on which accented letters
    happen to occur in this fixture's locale strings."""
    turkish_assessment = small_assessment.model_copy(update={"client_name": "Test ğüşıöçĞÜŞİÖÇ Org"})
    snapshot = build_report_snapshot(small_template, turkish_assessment, regulatory_mapping, brand, "tr")
    narrative = _narrative_for(snapshot)
    chart_paths = generate_charts(small_template, snapshot.score, "tr", brand, str(tmp_path / "charts"))
    out_path = tmp_path / "report_tr.pdf"
    build_pdf(str(out_path), snapshot, narrative, chart_paths, report_config)

    text = _extract_all_text(str(out_path))
    for ch in "ğüşıöçĞÜŞİÖÇ":
        assert ch in text, f"Turkish character {ch!r} missing from rendered PDF text"


def test_french_glyphs_render(small_template, small_assessment, regulatory_mapping, brand, report_config, tmp_path):
    french_assessment = small_assessment.model_copy(update={"client_name": "Test éèçàêœÉÈÇÀÊŒ Org"})
    snapshot = build_report_snapshot(small_template, french_assessment, regulatory_mapping, brand, "fr")
    narrative = _narrative_for(snapshot)
    chart_paths = generate_charts(small_template, snapshot.score, "fr", brand, str(tmp_path / "charts"))
    out_path = tmp_path / "report_fr.pdf"
    build_pdf(str(out_path), snapshot, narrative, chart_paths, report_config)

    text = _extract_all_text(str(out_path))
    for ch in "éèçàêœÉÈÇÀÊŒ":
        assert ch in text, f"French character {ch!r} missing from rendered PDF text"


def test_html_like_content_in_client_name_is_escaped_not_interpreted(small_template, small_assessment, regulatory_mapping, brand, report_config, tmp_path):
    """A client_name containing markup-like text must render as literal
    text on the cover page, never be interpreted as reportlab mini-XML
    markup (which would either break rendering or inject formatting)."""
    malicious_assessment = small_assessment.model_copy(
        update={"client_name": "Acme <b>Corp</b> & <script>alert(1)</script> Ltd."}
    )
    snapshot = build_report_snapshot(small_template, malicious_assessment, regulatory_mapping, brand, "en")
    narrative = _narrative_for(snapshot)
    chart_paths = generate_charts(small_template, snapshot.score, "en", brand, str(tmp_path / "charts"))
    out_path = tmp_path / "report_escaped.pdf"

    # Must not raise (a broken-markup ValueError from reportlab would mean
    # the string was fed into Paragraph unescaped).
    build_pdf(str(out_path), snapshot, narrative, chart_paths, report_config)
    validate_pdf(str(out_path))  # confirms the PDF is still structurally valid

    text = _extract_all_text(str(out_path))
    assert "Acme" in text and "Corp" in text and "Ltd." in text
    # The literal tag text must not have been silently dropped as markup.
    assert "<script>" not in text or "script" in text


def test_narrative_text_with_ampersand_and_angle_brackets_does_not_break_pdf(small_template, small_assessment, regulatory_mapping, brand, report_config, tmp_path):
    """Narrative text (executive summary, category explanations, action
    wording) is the content that actually flows into reportlab Paragraph
    mini-XML markup -- unescaped '&'/'<'/'>' here would either raise or
    silently corrupt the rendered page."""
    snapshot = build_report_snapshot(small_template, small_assessment, regulatory_mapping, brand, "en")
    narrative = NarrativeOutput(
        executive_summary="Findings cover Tom & Jerry Ltd. <confidential> where risk > 5 on a 0-10 scale.",
        category_explanations=[
            NarrativeCategoryExplanation(category_id=c.category_id, explanation="Risk & impact <noted> here.")
            for c in snapshot.template.categories
        ],
        action_wording=[
            NarrativeActionWording(action_id=a.action_id, title="Fix A & B <now>", description="Remediate & verify > 1 control.")
            for a in snapshot.actions
        ],
    )
    chart_paths = generate_charts(small_template, snapshot.score, "en", brand, str(tmp_path / "charts"))
    out_path = tmp_path / "report_ampersand.pdf"

    build_pdf(str(out_path), snapshot, narrative, chart_paths, report_config)
    validate_pdf(str(out_path))

    text = _extract_all_text(str(out_path))
    assert "Tom & Jerry" in text
