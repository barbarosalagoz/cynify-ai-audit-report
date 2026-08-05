"""Assembles the branded PDF report with reportlab.

Font strategy: embeds DejaVu Sans, which matplotlib already ships as a
dependency (mpl-data/fonts/ttf/). DejaVu Sans has full coverage of Turkish
and French accented characters (ğ ü ş ı ö ç, é è ç à ê...), so no separate
font download is required and the same font works for every report
language.

Page order:
  1. Cover
  2. About This Report & Methodology
  3. Governance Score + Category Scores
  4. Executive Summary
  5. Category Gap Analysis
  6. Regulatory Mapping
  7. 90-Day Roadmap
  8. Prioritized Action Plan
  9. Glossary
  10. Next Steps / CTA
"""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

import matplotlib
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from . import i18n
from .scoring import risk_level

# Risk semantics live ONLY here — as chip colors — never in chart fills.
RISK_COLORS = {
    "High": "#F05D5E",
    "Medium": "#F2A33C",
    "Low": "#22C55E",
}
RISK_LABEL_KEYS = {"High": "risk_high", "Medium": "risk_medium", "Low": "risk_low"}


def _esc(text) -> str:
    if text is None:
        return ""
    return xml_escape(str(text))


def _register_fonts() -> None:
    if "DejaVu" in pdfmetrics.getRegisteredFontNames():
        return
    mpl_font_dir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    regular = mpl_font_dir / "DejaVuSans.ttf"
    bold = mpl_font_dir / "DejaVuSans-Bold.ttf"
    if not regular.is_file() or not bold.is_file():
        raise FileNotFoundError(
            "Could not find the bundled DejaVu Sans font inside your matplotlib "
            f"installation (looked in {mpl_font_dir}). This font is required for "
            "correct Turkish and French character rendering. Reinstall matplotlib, "
            "or place DejaVuSans.ttf / DejaVuSans-Bold.ttf somewhere and update "
            "_register_fonts() in src/pdf_builder.py to point at them."
        )
    pdfmetrics.registerFont(TTFont("DejaVu", str(regular)))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(bold)))
    pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold")


def _build_styles(brand: dict) -> dict:
    primary = colors.HexColor(brand["primary_color"])
    accent = colors.HexColor(brand["accent_color"])
    muted = colors.HexColor(brand.get("muted_text", "#64748b"))
    body_text = colors.HexColor("#1e293b")

    s = {}
    s["H1"] = ParagraphStyle("H1", fontName="DejaVu-Bold", fontSize=18, textColor=primary, spaceAfter=10, spaceBefore=2)
    s["H2"] = ParagraphStyle("H2", fontName="DejaVu-Bold", fontSize=13, textColor=primary, spaceAfter=6, spaceBefore=14)
    s["H3"] = ParagraphStyle("H3", fontName="DejaVu-Bold", fontSize=10.5, textColor=accent, spaceAfter=3, spaceBefore=8)
    s["Body"] = ParagraphStyle("Body", fontName="DejaVu", fontSize=10, textColor=body_text, leading=15, spaceAfter=6, alignment=TA_JUSTIFY)
    s["BodySmall"] = ParagraphStyle("BodySmall", fontName="DejaVu", fontSize=8.5, textColor=muted, leading=12, spaceAfter=4)
    s["Bullet"] = ParagraphStyle("Bullet", parent=s["Body"], leftIndent=12, alignment=0, spaceAfter=3)
    s["TableHeader"] = ParagraphStyle("TableHeader", fontName="DejaVu-Bold", fontSize=9, textColor=colors.white, leading=11)
    s["TableCell"] = ParagraphStyle("TableCell", fontName="DejaVu", fontSize=8.5, textColor=body_text, leading=11.5)
    s["ClosingBody"] = ParagraphStyle("ClosingBody", fontName="DejaVu", fontSize=11, textColor=colors.white, leading=16, alignment=TA_JUSTIFY)
    s["RiskLine"] = ParagraphStyle("RiskLine", fontName="DejaVu-Bold", fontSize=12, textColor=primary, alignment=TA_RIGHT)
    s["DisclaimerBody"] = ParagraphStyle("DisclaimerBody", fontName="DejaVu", fontSize=9.5, textColor=body_text, leading=14, alignment=TA_JUSTIFY)
    s["GlossaryTerm"] = ParagraphStyle("GlossaryTerm", fontName="DejaVu-Bold", fontSize=10.5, textColor=primary, spaceBefore=9, spaceAfter=2)
    return s


def _wrap_text(canvas_obj, text: str, font_name: str, font_size: float, max_width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if canvas_obj.stringWidth(candidate, font_name, font_size) <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _make_cover_page_fn(config: dict, client_name: str, audit_date: str, language: str):
    brand = config["brand"]
    primary = colors.HexColor(brand["primary_color"])
    accent = colors.HexColor(brand["accent_color"])
    text_on_dark = colors.HexColor(brand.get("text_on_dark", "#f8fafc"))
    logo_path = brand.get("logo_path")
    consultancy_name = config.get("consultancy_name", "Cynify")

    def draw(canvas_obj, doc):
        canvas_obj.saveState()
        page_w, page_h = A4
        margin = 20 * mm

        canvas_obj.setFillColor(primary)
        canvas_obj.rect(0, 0, page_w, page_h, fill=1, stroke=0)

        canvas_obj.setFillColor(accent)
        canvas_obj.rect(0, page_h - 5 * mm, page_w, 5 * mm, fill=1, stroke=0)

        if logo_path and Path(logo_path).is_file():
            try:
                reader = ImageReader(logo_path)
                iw, ih = reader.getSize()
                target_w = 55 * mm
                target_h = target_w * ih / iw
                canvas_obj.drawImage(
                    reader, margin, page_h - 30 * mm - target_h,
                    width=target_w, height=target_h,
                    mask="auto", preserveAspectRatio=True,
                )
            except Exception:
                pass  # logo missing/unreadable — cover still renders without it

        title_lines = _wrap_text(canvas_obj, i18n.t("report_title", language), "DejaVu-Bold", 27, page_w - 2 * margin)
        canvas_obj.setFont("DejaVu-Bold", 27)
        canvas_obj.setFillColor(text_on_dark)
        y = page_h / 2 + 12 * mm + (len(title_lines) - 1) * 11 * mm
        for line in title_lines:
            canvas_obj.drawString(margin, y, line)
            y -= 11 * mm

        y -= 4 * mm
        canvas_obj.setFont("DejaVu", 13)
        canvas_obj.setFillColor(accent)
        for line in _wrap_text(canvas_obj, f"{i18n.t('prepared_for', language)}: {client_name}", "DejaVu", 13, page_w - 2 * margin):
            canvas_obj.drawString(margin, y, line)
            y -= 7 * mm

        canvas_obj.setFillColor(text_on_dark)
        canvas_obj.drawString(margin, y, f"{i18n.t('report_date', language)}: {audit_date}")

        canvas_obj.setFont("DejaVu", 10)
        canvas_obj.setFillColor(colors.HexColor("#94a3b8"))
        canvas_obj.drawString(margin, 20 * mm, f"{i18n.t('prepared_by', language)}: {consultancy_name}")

        canvas_obj.restoreState()

    return draw


def _make_footer_fn(config: dict, language: str):
    brand = config["brand"]
    muted = colors.HexColor(brand.get("muted_text", "#64748b"))
    consultancy_name = config.get("consultancy_name", "Cynify")

    def draw(canvas_obj, doc):
        canvas_obj.saveState()
        page_w, _ = A4
        canvas_obj.setStrokeColor(colors.HexColor("#e2e8f0"))
        canvas_obj.setLineWidth(0.6)
        canvas_obj.line(20 * mm, 16 * mm, page_w - 20 * mm, 16 * mm)
        canvas_obj.setFont("DejaVu", 8)
        canvas_obj.setFillColor(muted)
        canvas_obj.drawString(20 * mm, 11 * mm, consultancy_name)
        canvas_obj.drawRightString(page_w - 20 * mm, 11 * mm, f"{i18n.t('page_of', language)} {doc.page - 1}")
        canvas_obj.restoreState()

    return draw


def _scaled_image(path: str, target_width: float) -> Image:
    reader = ImageReader(path)
    iw, ih = reader.getSize()
    height = target_width * ih / iw
    return Image(path, width=target_width, height=height)


def _risk_chip(risk_key: str, label_text: str, width: float, font_size: float = 9) -> Table:
    style = ParagraphStyle(
        "Chip", fontName="DejaVu-Bold", fontSize=font_size,
        textColor=colors.white, alignment=TA_CENTER, leading=font_size + 2,
    )
    chip = Table([[Paragraph(_esc(label_text), style)]], colWidths=[width])
    chip.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(RISK_COLORS.get(risk_key, "#334155"))),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    chip.hAlign = "CENTER"
    return chip


def _callout_box(text: str, styles: dict, width: float, accent_hex: str) -> Table:
    box = Table([[Paragraph(_esc(text), styles["DisclaimerBody"])]], colWidths=[width])
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f1f5f9")),
                ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(accent_hex)),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    return box


def _table_style(primary_hex: str) -> TableStyle:
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(primary_hex)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#e2e8f0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
    )


# ---------------------------------------------------------------------------
# Section builders — each returns a list of flowables for one page/section.
# ---------------------------------------------------------------------------


def _section_methodology(scoring_result: dict, styles: dict, language: str, brand: dict, doc_width: float) -> list:
    meta = i18n.methodology(language)
    elements = [Paragraph(i18n.t("methodology_title", language), styles["H1"])]

    elements.append(Paragraph(i18n.t("methodology_intro_heading", language), styles["H2"]))
    elements.append(Paragraph(_esc(meta["intro"]), styles["Body"]))

    elements.append(Paragraph(i18n.t("methodology_categories_heading", language), styles["H2"]))
    for cat_id, cat in scoring_result["categories"].items():
        desc = i18n.category_description(cat_id, language)
        elements.append(Paragraph(f'<b>{_esc(cat["name"])}</b> — {_esc(desc)}', styles["Bullet"]))

    elements.append(Paragraph(i18n.t("methodology_scoring_heading", language), styles["H2"]))
    elements.append(Paragraph(_esc(meta["scoring_explanation"]), styles["Body"]))

    elements.append(Paragraph(i18n.t("methodology_disclaimer_heading", language), styles["H2"]))
    elements.append(_callout_box(meta["disclaimer"], styles, doc_width, brand["accent_color"]))

    return elements


def _section_governance_score(
    scoring_result: dict, chart_paths: dict, styles: dict, language: str, thresholds: dict, doc_width: float
) -> list:
    overall_score = scoring_result["overall_score"]
    risk_key = risk_level(overall_score, thresholds)
    risk_label_text = i18n.t(RISK_LABEL_KEYS[risk_key], language)

    elements = [
        Paragraph(i18n.t("governance_score", language), styles["H1"]),
        _scaled_image(chart_paths["gauge"], target_width=95 * mm),
    ]

    risk_row = Table(
        [[Paragraph(f'{i18n.t("risk_level", language)}:', styles["RiskLine"]), _risk_chip(risk_key, risk_label_text, width=28 * mm, font_size=10)]],
        colWidths=[38 * mm, 30 * mm],
    )
    risk_row.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (1, 0), (1, 0), 0),
            ]
        )
    )
    risk_row.hAlign = "CENTER"
    elements.append(risk_row)
    elements.append(Spacer(1, 4 * mm))
    elements.append(Paragraph(i18n.t("category_scores", language), styles["H2"]))
    elements.append(_scaled_image(chart_paths["bar"], target_width=doc_width))
    return elements


def _section_executive_summary(ai_result: dict, styles: dict, language: str) -> list:
    return [
        Paragraph(i18n.t("executive_summary", language), styles["H1"]),
        Paragraph(_esc(ai_result["executive_summary"]).replace("\n", "<br/>"), styles["Body"]),
    ]


def _section_gap_analysis(scoring_result: dict, ai_result: dict, styles: dict, language: str, thresholds: dict) -> list:
    elements = [Paragraph(i18n.t("gap_analysis", language), styles["H1"])]
    gaps_by_category = {g["category_id"]: g for g in ai_result["category_gaps"]}

    for cat_id, cat in scoring_result["categories"].items():
        gap_entry = gaps_by_category.get(cat_id, {})
        score = cat["score"]
        cat_risk = risk_level(score, thresholds)
        header = f'{_esc(cat["name"])} <font color="{RISK_COLORS[cat_risk]}">({score:.0f}/100)</font>'
        elements.append(Paragraph(header, styles["H2"]))

        gaps = gap_entry.get("gaps", [])
        if gaps:
            elements.append(Paragraph(i18n.t("gaps_identified", language), styles["H3"]))
            for gap in gaps:
                elements.append(Paragraph(f"• {_esc(gap)}", styles["Bullet"]))

        why = gap_entry.get("why_it_matters", "")
        if why:
            elements.append(Paragraph(i18n.t("why_it_matters", language), styles["H3"]))
            elements.append(Paragraph(_esc(why), styles["Body"]))

        reg_notes = gap_entry.get("regulatory_notes", "")
        if reg_notes:
            elements.append(Paragraph(i18n.t("regulatory_notes", language), styles["H3"]))
            elements.append(Paragraph(_esc(reg_notes), styles["Body"]))

        not_assessed_count = len(cat.get("not_assessed", []))
        if not_assessed_count:
            elements.append(Paragraph(_esc(i18n.not_assessed_line(not_assessed_count, language)), styles["BodySmall"]))

        elements.append(Spacer(1, 3 * mm))

    return elements


def _section_regulatory_mapping(scoring_result: dict, ai_result: dict, styles: dict, language: str, brand: dict) -> list:
    elements = [Paragraph(i18n.t("regulatory_mapping_title", language), styles["H1"])]
    reg_by_category = {r["category_id"]: r for r in ai_result.get("regulatory_map", [])}

    header = [
        Paragraph(i18n.t("reg_col_category", language), styles["TableHeader"]),
        Paragraph(i18n.t("reg_col_gaps", language), styles["TableHeader"]),
        Paragraph(i18n.t("reg_col_kvkk", language), styles["TableHeader"]),
        Paragraph(i18n.t("reg_col_ai_act", language), styles["TableHeader"]),
        Paragraph(i18n.t("reg_col_gdpr", language), styles["TableHeader"]),
    ]
    table_data = [header]

    for cat_id, cat in scoring_result["categories"].items():
        entry = reg_by_category.get(cat_id, {})
        gap_summary = entry.get("gap_summary", [])[:3]
        gaps_html = "<br/>".join(f"• {_esc(g)}" for g in gap_summary) if gap_summary else "—"
        kvkk = ", ".join(entry.get("kvkk_refs", [])) or "—"
        ai_act = ", ".join(entry.get("ai_act_refs", [])) or "—"
        gdpr = ", ".join(entry.get("gdpr_refs", [])) or "—"
        table_data.append(
            [
                Paragraph(_esc(cat["name"]), styles["TableCell"]),
                Paragraph(gaps_html, styles["TableCell"]),
                Paragraph(_esc(kvkk), styles["TableCell"]),
                Paragraph(_esc(ai_act), styles["TableCell"]),
                Paragraph(_esc(gdpr), styles["TableCell"]),
            ]
        )

    col_widths = [30 * mm, 52 * mm, 24 * mm, 32 * mm, 24 * mm]
    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(_table_style(brand["primary_color"]))
    elements.append(table)
    return elements


def _section_roadmap(scoring_result: dict, ai_result: dict, styles: dict, language: str, brand: dict, doc_width: float) -> list:
    elements = [Paragraph(i18n.t("roadmap_title", language), styles["H1"])]

    actions_by_phase: dict[int, list] = {1: [], 2: [], 3: []}
    for action in ai_result["actions"]:
        phase = action.get("phase", 2)
        actions_by_phase.setdefault(phase, []).append(action)
    for phase_actions in actions_by_phase.values():
        phase_actions.sort(key=lambda a: a.get("rank", 999))

    header = [
        Paragraph(i18n.t("roadmap_col_phase", language), styles["TableHeader"]),
        Paragraph(i18n.t("roadmap_col_actions", language), styles["TableHeader"]),
    ]
    table_data = [header]
    for phase in (1, 2, 3):
        phase_label = i18n.roadmap_phase_label(phase, language)
        items = actions_by_phase.get(phase, [])
        if items:
            actions_html = "<br/>".join(f'{_esc(a.get("rank", ""))}. {_esc(a.get("title", ""))}' for a in items)
        else:
            actions_html = "—"
        table_data.append(
            [
                Paragraph(f"<b>{_esc(phase_label)}</b>", styles["TableCell"]),
                Paragraph(actions_html, styles["TableCell"]),
            ]
        )

    phase_col_width = 42 * mm
    col_widths = [phase_col_width, doc_width - phase_col_width]
    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(_table_style(brand["primary_color"]))
    elements.append(table)
    return elements


def _section_action_plan(scoring_result: dict, ai_result: dict, styles: dict, language: str, brand: dict) -> list:
    elements = [Paragraph(i18n.t("prioritized_actions", language), styles["H1"])]
    category_name_lookup = {cid: c["name"] for cid, c in scoring_result["categories"].items()}

    header = [
        Paragraph(i18n.t("col_rank", language), styles["TableHeader"]),
        Paragraph(i18n.t("col_action", language), styles["TableHeader"]),
        Paragraph(i18n.t("col_category", language), styles["TableHeader"]),
        Paragraph(i18n.t("col_effort", language), styles["TableHeader"]),
        Paragraph(i18n.t("col_risk", language), styles["TableHeader"]),
    ]
    table_data = [header]

    for action in sorted(ai_result["actions"], key=lambda a: a.get("rank", 999))[:10]:
        risk = action.get("risk", "")
        risk_label_text = i18n.t(RISK_LABEL_KEYS.get(risk, ""), language)
        cat_name = category_name_lookup.get(action.get("category_id"), action.get("category_id", ""))
        action_html = f'<b>{_esc(action.get("title", ""))}</b><br/>{_esc(action.get("description", ""))}'
        table_data.append(
            [
                Paragraph(_esc(action.get("rank", "")), styles["TableCell"]),
                Paragraph(action_html, styles["TableCell"]),
                Paragraph(_esc(cat_name), styles["TableCell"]),
                Paragraph(_esc(action.get("effort", "")), styles["TableCell"]),
                _risk_chip(risk, risk_label_text, width=16 * mm, font_size=8),
            ]
        )

    col_widths = [9 * mm, 78 * mm, 30 * mm, 15 * mm, 19 * mm]
    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(_table_style(brand["primary_color"]))
    elements.append(table)
    return elements


def _section_glossary(styles: dict, language: str) -> list:
    elements = [Paragraph(i18n.t("glossary_title", language), styles["H1"])]
    for entry in i18n.glossary(language):
        elements.append(Paragraph(f'<b>{_esc(entry["term"])}</b>', styles["GlossaryTerm"]))
        elements.append(Paragraph(_esc(entry["definition"]), styles["Body"]))
    return elements


def _section_closing(config: dict, styles: dict, language: str, doc_width: float) -> list:
    contact_email = config.get("contact_email", "")
    next_steps_template = config.get("next_steps", {}).get(language, config.get("next_steps", {}).get("en", ""))
    next_steps_text = next_steps_template.replace("{contact_email}", contact_email)

    elements = [Paragraph(i18n.t("closing_title", language), styles["H1"])]
    closing_box = Table([[Paragraph(_esc(next_steps_text), styles["ClosingBody"])]], colWidths=[doc_width])
    closing_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(config["brand"]["primary_color"])),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, -1), 14),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
            ]
        )
    )
    elements.append(closing_box)
    elements.append(Spacer(1, 8 * mm))
    contact_style = ParagraphStyle(
        "Contact", parent=styles["Body"], alignment=TA_CENTER,
        textColor=colors.HexColor(config["brand"]["accent_color"]), fontName="DejaVu-Bold", fontSize=12,
    )
    elements.append(Paragraph(f"{i18n.t('closing_contact', language)}: {_esc(contact_email)}", contact_style))
    return elements


def build_pdf(
    output_path: str,
    config: dict,
    client_name: str,
    audit_date: str,
    scoring_result: dict,
    ai_result: dict,
    chart_paths: dict,
) -> None:
    _register_fonts()
    language = config.get("language", "en")
    brand = config["brand"]
    thresholds = config["risk_thresholds"]
    styles = _build_styles(brand)

    doc = BaseDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=22 * mm,
        title=f"{i18n.t('report_title', language)} — {client_name}",
        author=config.get("consultancy_name", "Cynify"),
    )
    content_frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="content")
    cover_frame = Frame(0, 0, A4[0], A4[1], id="cover", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

    doc.addPageTemplates(
        [
            PageTemplate(id="Cover", frames=[cover_frame], onPage=_make_cover_page_fn(config, client_name, audit_date, language)),
            PageTemplate(id="Content", frames=[content_frame], onPage=_make_footer_fn(config, language)),
        ]
    )

    story: list = [NextPageTemplate("Content"), PageBreak()]

    story += _section_methodology(scoring_result, styles, language, brand, doc.width)
    story.append(PageBreak())

    story += _section_governance_score(scoring_result, chart_paths, styles, language, thresholds, doc.width)
    story.append(PageBreak())

    story += _section_executive_summary(ai_result, styles, language)
    story.append(PageBreak())

    story += _section_gap_analysis(scoring_result, ai_result, styles, language, thresholds)
    story.append(PageBreak())

    story += _section_regulatory_mapping(scoring_result, ai_result, styles, language, brand)
    story.append(PageBreak())

    story += _section_roadmap(scoring_result, ai_result, styles, language, brand, doc.width)
    story.append(PageBreak())

    story += _section_action_plan(scoring_result, ai_result, styles, language, brand)
    story.append(PageBreak())

    story += _section_glossary(styles, language)
    story.append(PageBreak())

    story += _section_closing(config, styles, language, doc.width)

    doc.build(story)
