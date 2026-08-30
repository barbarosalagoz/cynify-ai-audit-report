"""Assembles the branded PDF report with reportlab.

Preserves the visual language and page order from the CLI generator.
Adapted to read from a ReportSnapshot (deterministic template/score/
findings/actions/regulatory-mapping) plus a validated NarrativeOutput
(executive summary, category explanations, action wording only) instead
of the old free-form dicts.

Two content-provenance rules carried over from the spec, both enforced by
construction rather than convention:
  - The "Gaps identified" list under each category is built ENTIRELY from
    deterministic Finding objects (question text from the trusted
    template + a basis of no/partial/not_assessed) -- never from Claude.
  - The Regulatory Mapping table is built ENTIRELY from regulatory.py's
    resolution of the pre-reviewed RegulatoryMappingSnapshot -- Claude
    output has no article-reference field to render even if it tried.

Font strategy: embeds Inter from src/cynify_engine/fonts/, vendored with
the package. Inter covers Turkish and French
accented characters, so no separate font download is required.

Page order:
  1. Cover
  2. Report Details & Methodology
  3. Governance Score + Category Scores (+ coverage/evidence/exposure)
  4. Executive Summary
  5. Category Gap Analysis
  6. Regulatory Mapping
  7. 90-Day Roadmap
  8. Prioritized Action Plan (+ owner/due date)
  9. Glossary
  10. Next Steps / CTA
"""
from __future__ import annotations

import math
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.graphics.shapes import Circle, Drawing, Line, String, Wedge
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Flowable,
    Frame,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from . import i18n
from .findings import Finding
from .models import ExposureLevel, NarrativeOutput, RegulatoryFramework, ReportSnapshot
from .horizon import TIMELINE, MilestoneBasis, controls_for, relevant_horizon, timeline
from .regulatory import NOT_APPLICABLE_DASH, CategoryRegulatoryMapping, MappingStatus, ReferenceBasis, resolve_all
from .scoring import STRONG_BAND_MIN, maturity_band, risk_level

# Risk semantics live ONLY here -- as chip colors -- never in chart fills.
RISK_COLORS = {
    ExposureLevel.HIGH.value: "#F05D5E",
    ExposureLevel.MEDIUM.value: "#F2A33C",
    ExposureLevel.LOW.value: "#22C55E",
}
RISK_LABEL_KEYS = {
    ExposureLevel.HIGH.value: "risk_high",
    ExposureLevel.MEDIUM.value: "risk_medium",
    ExposureLevel.LOW.value: "risk_low",
}
BASIS_LABEL_KEYS = {
    "no": "basis_no",
    "partial": "basis_partial",
    "not_assessed": "basis_not_assessed",
}


def _esc(text) -> str:
    if text is None:
        return ""
    return xml_escape(str(text))


# Typography is a first-class asset of this engine. Inter ships inside the
# package (src/cynify_engine/fonts/) rather than being borrowed from another
# library's data directory, which is where the previous DejaVu Sans came from:
# `matplotlib.get_data_path()/fonts/ttf`. That made the report's typeface an
# accident of a charting dependency -- it would have changed or vanished with a
# matplotlib upgrade, and it is the single largest reason the output read as
# default-generated.
FONT_DIR = Path(__file__).resolve().parent / "fonts"
FONT_REGULAR = "Inter"
FONT_MEDIUM = "Inter-Medium"
FONT_SEMIBOLD = "Inter-SemiBold"
FONT_BOLD = "Inter-Bold"

_FONT_FILES = {
    FONT_REGULAR: "Inter-Regular.ttf",
    FONT_MEDIUM: "Inter-Medium.ttf",
    FONT_SEMIBOLD: "Inter-SemiBold.ttf",
    FONT_BOLD: "Inter-Bold.ttf",
}


def _register_fonts() -> None:
    if FONT_REGULAR in pdfmetrics.getRegisteredFontNames():
        return
    for name, filename in _FONT_FILES.items():
        path = FONT_DIR / filename
        if not path.is_file():
            raise FileNotFoundError(
                f"Vendored font missing: {path}. Inter ships with this package; "
                "these files are required for correct Turkish glyph rendering "
                "(ğ ı İ ş ç ö ü) and must not be fetched at runtime."
            )
        pdfmetrics.registerFont(TTFont(name, str(path)))
    # Bold maps to SemiBold: at 9-13pt on white, Inter Bold is heavier than the
    # brand's headings want, and SemiBold holds the navy better in print.
    pdfmetrics.registerFontFamily(FONT_REGULAR, normal=FONT_REGULAR, bold=FONT_SEMIBOLD)


def _build_styles(brand: dict) -> dict:
    primary = colors.HexColor(brand["primary_color"])
    accent = colors.HexColor(brand["accent_color"])
    muted = colors.HexColor(brand.get("muted_text", "#64748b"))
    body_text = colors.HexColor("#1e293b")

    s = {}
    s["H1"] = ParagraphStyle("H1", fontName=FONT_SEMIBOLD, fontSize=18, textColor=primary, spaceAfter=10, spaceBefore=2)
    s["H2"] = ParagraphStyle("H2", fontName=FONT_SEMIBOLD, fontSize=13, textColor=primary, spaceAfter=6, spaceBefore=14)
    s["H3"] = ParagraphStyle("H3", fontName=FONT_SEMIBOLD, fontSize=10.5, textColor=accent, spaceAfter=3, spaceBefore=8)
    s["Body"] = ParagraphStyle("Body", fontName=FONT_REGULAR, fontSize=10, textColor=body_text, leading=15, spaceAfter=6, alignment=TA_JUSTIFY)
    s["BodySmall"] = ParagraphStyle("BodySmall", fontName=FONT_REGULAR, fontSize=8.5, textColor=muted, leading=12, spaceAfter=4)
    s["Bullet"] = ParagraphStyle("Bullet", parent=s["Body"], leftIndent=12, bulletIndent=2, alignment=0, spaceAfter=3)
    s["TableHeader"] = ParagraphStyle("TableHeader", fontName=FONT_SEMIBOLD, fontSize=9, textColor=colors.white, leading=11)
    s["TableCell"] = ParagraphStyle("TableCell", fontName=FONT_REGULAR, fontSize=8.5, textColor=body_text, leading=11.5)
    s["ClosingBody"] = ParagraphStyle("ClosingBody", fontName=FONT_REGULAR, fontSize=11, textColor=colors.white, leading=16, alignment=TA_JUSTIFY)
    s["RiskLine"] = ParagraphStyle("RiskLine", fontName=FONT_SEMIBOLD, fontSize=12, textColor=primary, alignment=TA_RIGHT)
    s["DisclaimerBody"] = ParagraphStyle("DisclaimerBody", fontName=FONT_REGULAR, fontSize=9.5, textColor=body_text, leading=14, alignment=TA_JUSTIFY)
    s["GlossaryTerm"] = ParagraphStyle("GlossaryTerm", fontName=FONT_SEMIBOLD, fontSize=10.5, textColor=primary, spaceBefore=9, spaceAfter=2)
    s["MetricLabel"] = ParagraphStyle("MetricLabel", fontName=FONT_REGULAR, fontSize=9, textColor=muted)
    s["MetricValue"] = ParagraphStyle("MetricValue", fontName=FONT_SEMIBOLD, fontSize=11, textColor=primary)
    s["DetailKey"] = ParagraphStyle("DetailKey", fontName=FONT_SEMIBOLD, fontSize=8.5, textColor=muted)
    # Hanging indent: wrapped lines align to the text, not under the bullet.
    s["MiniCatName"] = ParagraphStyle("MiniCatName", fontName=FONT_MEDIUM, fontSize=9, textColor=primary, leading=11.5)
    s["MiniCatBand"] = ParagraphStyle("MiniCatBand", fontName=FONT_REGULAR, fontSize=8, textColor=muted, leading=10.5)
    s["TableBullet"] = ParagraphStyle(
        "TableBullet", fontName=FONT_REGULAR, fontSize=8.5, textColor=body_text,
        leading=12.5, leftIndent=8, bulletIndent=0, spaceAfter=3,
    )
    s["TocHeading"] = ParagraphStyle("TocHeading", fontName=FONT_SEMIBOLD, fontSize=19, textColor=primary, spaceAfter=2)
    s["TocNumber"] = ParagraphStyle("TocNumber", fontName=FONT_SEMIBOLD, fontSize=10.5, textColor=accent, leading=15)
    s["TocEntry"] = ParagraphStyle("TocEntry", fontName=FONT_MEDIUM, fontSize=11, textColor=primary, leading=15)
    s["DetailValue"] = ParagraphStyle("DetailValue", fontName=FONT_REGULAR, fontSize=8.5, textColor=body_text)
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


def _upper(text: str, language: str) -> str:
    """Uppercase that respects Turkish dotted/dotless i.

    Python's str.upper() applies Latin rules: "tarihi" becomes "TARIHI", losing
    the dot that distinguishes i from ı. In Turkish the pair is a real letter
    distinction, not an accent -- "TARIHI" reads as a different word shape to a
    Turkish reader. Mapping i->İ and ı->I first gives "TARİHİ".
    """
    if language == "tr":
        text = text.replace("i", "\u0130").replace("\u0131", "I")
    return text.upper()


# Section order, as the story assembles them. Titles come from existing i18n
# keys -- the numbering and the table of contents are furniture built from what
# the report already says, so no new user-visible strings are introduced.
SECTION_KEYS = [
    "report_details_title",
    "governance_score",
    "executive_summary",
    "gap_analysis",
    "regulatory_mapping_title",
    "timeline_title",
    "horizon_title",
    "roadmap_title",
    "prioritized_actions",
    "glossary_title",
    "closing_title",
]


def _draw_brackets(canvas_obj, x, y, w, h, color, arm=3.2 * mm, lw=1.1):
    """The corner-bracket device from the brand mark.

    Used in exactly two places by decision: the score verdict and section
    numbers. It is the signature, and a signature repeated on every block stops
    being one.
    """
    canvas_obj.saveState()
    canvas_obj.setStrokeColor(color)
    canvas_obj.setLineWidth(lw)
    canvas_obj.setLineCap(0)
    for cx, cy, dx, dy in (
        (x, y + h, 1, -1), (x + w, y + h, -1, -1),
        (x, y, 1, 1), (x + w, y, -1, 1),
    ):
        canvas_obj.line(cx, cy, cx + dx * arm, cy)
        canvas_obj.line(cx, cy, cx, cy + dy * arm)
    canvas_obj.restoreState()


class SectionOpener(Flowable):
    """Numbered section opener: bracketed number, title, cyan rule.

    Also records which section owns which page, so the footer can name it.
    Recording happens in draw(), which is the only point at which the page a
    flowable landed on is actually known.
    """

    def __init__(self, number: int, title: str, width: float, primary, accent, muted, registry: dict):
        super().__init__()
        self.number, self.title, self.width_ = number, title, width
        self.primary, self.accent, self.muted, self.registry = primary, accent, muted, registry
        self.height = 26 * mm

    def wrap(self, availWidth, availHeight):
        self.width_ = availWidth
        return availWidth, self.height

    def draw(self):
        c = self.canv
        self.registry[c.getPageNumber()] = self.title

        num = f"{self.number:02d}"
        c.setFont(FONT_SEMIBOLD, 15)
        num_w = c.stringWidth(num, FONT_SEMIBOLD, 15)
        bx, by = 0, self.height - 13 * mm
        bw, bh = num_w + 7 * mm, 10 * mm

        _draw_brackets(c, bx, by, bw, bh, self.accent)
        c.setFillColor(self.primary)
        c.drawString(bx + (bw - num_w) / 2, by + 3.4 * mm, num)

        c.setFont(FONT_SEMIBOLD, 19)
        c.setFillColor(self.primary)
        c.drawString(bw + 6 * mm, by + 3.2 * mm, self.title)

        c.setStrokeColor(self.accent)
        c.setLineWidth(1.6)
        c.line(0, by - 6 * mm, 26 * mm, by - 6 * mm)


_OPENER_CTX: dict = {}


def _opener(number: int, title: str, styles: dict):
    ctx = _OPENER_CTX
    return SectionOpener(
        number, title, 0, ctx["primary"], ctx["accent"], ctx["muted"], ctx["registry"],
    )


def _toc_flowables(language: str, styles: dict, accent) -> list:
    """Static contents list -- names and numbers, no page numbers.

    Deliberately not ReportLab's two-pass TableOfContents: page numbers would
    have to survive every future pagination change to stay honest, and a reader
    navigating a 20-page PDF scrolls by section name anyway.
    """
    rows = []
    for i, key in enumerate(SECTION_KEYS, start=1):
        rows.append([
            Paragraph(f'<font color="#38A8E8">{i:02d}</font>', styles["TocNumber"]),
            Paragraph(_esc(i18n.t(key, language)), styles["TocEntry"]),
        ])
    table = Table(rows, colWidths=[14 * mm, None], hAlign="LEFT")
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.HexColor("#E2E8F0")),
    ]))
    return [Paragraph(_esc(i18n.t("report_title", language)), styles["TocHeading"]), Spacer(1, 8 * mm), table]


class _Gauge(Flowable):
    """Semicircular score gauge, drawn as vector.

    Replaces a 220 dpi matplotlib PNG. Being native vector means it is sharp at
    any zoom and in print, and -- the reason that matters more -- it is set in
    the report's own font and palette rather than matplotlib's, so the chart
    stops looking like a picture pasted into the document.

    Band boundaries are drawn as notches through the arc, so the verdict band
    is legible from the shape alone and not only from the label beneath.
    """

    def __init__(self, score: float, boundaries: tuple[float, ...], primary, accent,
                 width: float, height: float, show_value: bool = True, label: str = ""):
        super().__init__()
        self.score, self.boundaries = score, boundaries
        self.primary, self.accent = primary, accent
        self.width, self.height = width, height
        self.show_value, self.label = show_value, label

    def wrap(self, *_):
        return self.width, self.height

    def draw(self):
        c = self.canv
        track = colors.HexColor("#E2E8F0")
        cx = self.width / 2
        pad = 2 * mm
        # Reserve room BELOW the arc centre for the value and "/100", which sit
        # under it. Deriving the radius from the full height alone pushed that
        # text past the bottom of the flowable and into whatever followed.
        text_space = 13 * mm if self.show_value else 1.5 * mm
        cy = pad + text_space
        r_out = min(self.width / 2 - pad, self.height - cy - pad)
        r_in = r_out * 0.70

        pct = max(0.0, min(100.0, float(self.score))) / 100.0

        # Track, then value, then a white core: two full wedges overlaid and
        # cored out in one pass gives a clean annulus without needing an
        # annular-wedge primitive.
        c.setFillColor(track)
        c.wedge(cx - r_out, cy - r_out, cx + r_out, cy + r_out, 0, 180, fill=1, stroke=0)
        if pct > 0.004:
            c.setFillColor(self.accent)
            c.wedge(cx - r_out, cy - r_out, cx + r_out, cy + r_out, 180 - 180 * pct, 180 * pct, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.circle(cx, cy, r_in, fill=1, stroke=0)

        # Band notches, drawn on top of the annulus.
        c.setStrokeColor(colors.white)
        c.setLineWidth(1.4 if r_out > 20 * mm else 0.9)
        for b in self.boundaries:
            ang = math.radians(180 - 180 * (b / 100.0))
            c.line(cx + r_in * math.cos(ang), cy + r_in * math.sin(ang),
                   cx + r_out * math.cos(ang), cy + r_out * math.sin(ang))

        if self.show_value:
            size = r_out * 0.62
            c.setFont(FONT_SEMIBOLD, size)
            c.setFillColor(self.primary)
            txt = f"{self.score:.0f}"
            c.drawCentredString(cx, cy + 1 * mm, txt)
            c.setFont(FONT_REGULAR, size * 0.30)
            c.setFillColor(colors.HexColor("#64748B"))
            c.drawCentredString(cx, cy - size * 0.42, "/100")
        elif self.label:
            c.setFont(FONT_SEMIBOLD, 9)
            c.setFillColor(self.primary)
            c.drawCentredString(cx, cy + 0.5 * mm, self.label)


class _VerdictBlock(Flowable):
    """The band verdict, framed in the corner-bracket device.

    One of exactly two places the motif appears. This is the sentence a reader
    takes away from the report -- "Kritik - 25/100" -- and it was previously
    set in 11pt bold body text, indistinguishable from a caption.
    """

    def __init__(self, text: str, primary, accent, width: float):
        super().__init__()
        self.text, self.primary, self.accent = text, primary, accent
        self.width, self.height = width, 18 * mm

    def wrap(self, availWidth, availHeight):
        self.width = availWidth
        return self.width, self.height

    def draw(self):
        c = self.canv
        size = 16
        c.setFont(FONT_SEMIBOLD, size)
        tw = c.stringWidth(self.text, FONT_SEMIBOLD, size)
        bw = tw + 16 * mm
        bx = (self.width - bw) / 2
        _draw_brackets(c, bx, 2 * mm, bw, 13 * mm, self.accent, arm=4 * mm, lw=1.3)
        c.setFillColor(self.primary)
        c.drawCentredString(self.width / 2, 6.4 * mm, self.text)


def _make_cover_page_fn(
    brand: dict, consultancy_name: str, client_name: str, audit_date: str,
    language: str, report_id: str = "",
):
    """Full-bleed navy cover.

    The previous version floated the title near the vertical centre with large
    empty bands above and below, which read as an unset page rather than a
    designed one. This anchors everything to a single left margin and a
    three-zone vertical rhythm: identity at the top, title and metadata on the
    upper-middle baseline, attribution and the AI notice at the foot.

    No bracket corners here by decision: the motif is reserved for the score
    verdict and section numbers, and the logo already carries the device.
    """
    primary = colors.HexColor(brand["primary_color"])
    accent = colors.HexColor(brand["accent_color"])
    text_on_dark = colors.HexColor(brand.get("text_on_dark", "#f8fafc"))
    logo_path = brand.get("logo_path")
    label_slate = colors.HexColor("#8195B0")

    def draw(canvas_obj, doc):
        canvas_obj.saveState()
        page_w, page_h = A4
        margin = 18 * mm

        canvas_obj.setFillColor(primary)
        canvas_obj.rect(0, 0, page_w, page_h, fill=1, stroke=0)
        # A hairline, not a band: 5mm of cyan read as a banner and competed
        # with the logo for the top of the page.
        canvas_obj.setFillColor(accent)
        canvas_obj.rect(0, page_h - 1.6 * mm, page_w, 1.6 * mm, fill=1, stroke=0)

        if logo_path and Path(logo_path).is_file():
            try:
                reader = ImageReader(logo_path)
                iw, ih = reader.getSize()
                target_w = 46 * mm
                target_h = target_w * ih / iw
                canvas_obj.drawImage(
                    reader, margin, page_h - 26 * mm - target_h,
                    width=target_w, height=target_h, mask="auto", preserveAspectRatio=True,
                )
            except Exception:
                pass

        # --- Title, sitting on a fixed baseline rather than floating ---
        title_size = 26
        title_leading = 32
        title_lines = _wrap_text(
            canvas_obj, i18n.t("report_title", language), FONT_SEMIBOLD, title_size,
            page_w - 2 * margin - 20 * mm,
        )
        y = page_h * 0.66 + (len(title_lines) - 1) * title_leading
        canvas_obj.setFont(FONT_SEMIBOLD, title_size)
        canvas_obj.setFillColor(text_on_dark)
        for line in title_lines:
            canvas_obj.drawString(margin, y, line)
            y -= title_leading

        # Short cyan rule under the title: the one accent mark on the page.
        y -= 4 * mm
        canvas_obj.setStrokeColor(accent)
        canvas_obj.setLineWidth(2)
        canvas_obj.line(margin, y, margin + 28 * mm, y)

        # --- Metadata block: aligned label/value rows, not a prose stack ---
        y -= 12 * mm
        rows = [
            (i18n.t("prepared_for", language), client_name),
            (i18n.t("report_date", language), audit_date),
        ]
        if report_id:
            rows.append((i18n.t("label_report_id", language), report_id))

        for label, value in rows:
            canvas_obj.setFont(FONT_REGULAR, 8.5)
            canvas_obj.setFillColor(label_slate)
            canvas_obj.drawString(margin, y, _upper(label, language))
            canvas_obj.setFont(FONT_MEDIUM, 12)
            canvas_obj.setFillColor(text_on_dark)
            canvas_obj.drawString(margin, y - 6.2 * mm, str(value))
            y -= 15 * mm

        # --- Foot: attribution, then the AI notice as a formal ruled note ---
        canvas_obj.setFont(FONT_REGULAR, 9)
        canvas_obj.setFillColor(label_slate)
        canvas_obj.drawString(margin, 26 * mm, f"{i18n.t('prepared_by', language)}: {consultancy_name}")

        # The same Art. 50(5) timing we hold clients to, applied to our own
        # report: the AI marker is on the cover, the first thing a reader meets.
        # Every wrapped line is drawn -- the previous version broke after the
        # first, so a longer Turkish notice lost its tail silently.
        notice_lines = _wrap_text(
            canvas_obj, i18n.t("cover_ai_marker", language), FONT_REGULAR, 8,
            page_w - 2 * margin - 6 * mm,
        )
        block_h = len(notice_lines) * 4.2 * mm
        canvas_obj.setStrokeColor(accent)
        canvas_obj.setLineWidth(1.4)
        canvas_obj.line(margin, 13 * mm, margin, 13 * mm + block_h)

        canvas_obj.setFont(FONT_REGULAR, 8)
        canvas_obj.setFillColor(label_slate)
        ty = 13 * mm + block_h - 3.1 * mm
        for line in notice_lines:
            canvas_obj.drawString(margin + 3.5 * mm, ty, line)
            ty -= 4.2 * mm

        canvas_obj.restoreState()

    return draw


def _make_footer_fn(brand: dict, consultancy_name: str, language: str, registry: dict, report_id: str = ""):
    muted = colors.HexColor(brand.get("muted_text", "#64748b"))
    accent = colors.HexColor(brand["accent_color"])

    def draw(canvas_obj, doc):
        canvas_obj.saveState()
        page_w, _ = A4
        margin = 18 * mm
        page = canvas_obj.getPageNumber()

        # The section that opened on this page, or the most recent one before
        # it -- so continuation pages stay labelled rather than going blank.
        current = ""
        for p in sorted(registry):
            if p <= page:
                current = registry[p]

        canvas_obj.setStrokeColor(colors.HexColor("#E2E8F0"))
        canvas_obj.setLineWidth(0.6)
        canvas_obj.line(margin, 15 * mm, page_w - margin, 15 * mm)
        # A short cyan tick at the left of the rule: the accent appears once
        # per page, and always in the same place.
        canvas_obj.setStrokeColor(accent)
        canvas_obj.setLineWidth(1.6)
        canvas_obj.line(margin, 15 * mm, margin + 10 * mm, 15 * mm)

        canvas_obj.setFont(FONT_REGULAR, 7.8)
        canvas_obj.setFillColor(muted)
        canvas_obj.drawString(margin, 10.5 * mm, current)
        tail = f"{consultancy_name} · {report_id}" if report_id else consultancy_name
        canvas_obj.drawString(margin, 6.8 * mm, tail)
        canvas_obj.drawRightString(page_w - margin, 10.5 * mm, f"{i18n.t('page_of', language)} {doc.page - 1}")
        canvas_obj.restoreState()

    return draw


def _scaled_image(path: str, target_width: float) -> Image:
    reader = ImageReader(path)
    iw, ih = reader.getSize()
    height = target_width * ih / iw
    return Image(path, width=target_width, height=height)


def _risk_chip(risk_value: str, label_text: str, width: float, font_size: float = 9) -> Table:
    style = ParagraphStyle(
        "Chip", fontName=FONT_SEMIBOLD, fontSize=font_size,
        textColor=colors.white, alignment=TA_CENTER, leading=font_size + 2,
    )
    chip = Table([[Paragraph(_esc(label_text), style)]], colWidths=[width])
    chip.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(RISK_COLORS.get(risk_value, "#334155"))),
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


def _table_style(primary_hex: str, *, zebra: bool = True) -> TableStyle:
    """Horizontal rules only, and room to breathe.

    The previous style drew a full grid at 0.4pt with 5pt side padding, which
    is what produced the wall-of-text density: every cell was boxed, and text
    sat almost against its border. Vertical rules carry no information when the
    columns are already aligned -- the row rules and the zebra do that work.
    """
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(primary_hex)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        # Row separators only. No vertical rules, no outer box.
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.HexColor("#E2E8F0")),
        ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.HexColor("#CBD5E1")),
    ]
    if zebra:
        cmds.append(("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]))
    return TableStyle(cmds)


def _localized_mapping_cell(mapping: CategoryRegulatoryMapping, framework: RegulatoryFramework, language: str) -> str:
    """Returns cell TEXT. See _mapping_cell_markup for the rendered form --
    an unresolved cell must not look like a citation."""
    status = mapping.status(framework)
    if status == MappingStatus.RESOLVED:
        return ", ".join(mapping.refs(framework))
    if status == MappingStatus.NOT_APPLICABLE:
        return NOT_APPLICABLE_DASH
    return i18n.t("requires_legal_review", language)


def _mapping_cell_markup(mapping: CategoryRegulatoryMapping, framework: RegulatoryFramework, language: str) -> str:
    """Renders an unresolved cell muted and bracketed, matching the treatment
    on the public /evidence page. A reader must be able to tell at a glance
    that nothing was established here -- rendering it in the same weight as a
    real article reference would let an absence read as a citation."""
    text = _esc(_localized_mapping_cell(mapping, framework, language))
    if mapping.status(framework) == MappingStatus.REQUIRES_REVIEW:
        return f'<i><font color="#64748b">— {text} —</font></i>'
    return text


def _basis_lines(resolved: dict[str, CategoryRegulatoryMapping], language: str) -> list[str]:
    """One line per distinct basis actually used in this report.

    A report that prints an article number owes the reader the basis on
    which it appears: counsel sign-off and a source check are different
    claims, and rendering them identically would let the weaker one borrow
    the authority of the stronger. Grouped by basis rather than repeated per
    row, so the table stays readable.
    """
    counsel: list[str] = []
    verified: dict[tuple[str, str], list[str]] = {}

    for mapping in resolved.values():
        for framework in (RegulatoryFramework.KVKK, RegulatoryFramework.EU_AI_ACT, RegulatoryFramework.GDPR):
            for basis in mapping.reference_bases(framework):
                if basis.counsel_reviewed:
                    if basis.article_ref not in counsel:
                        counsel.append(basis.article_ref)
                else:
                    key = (basis.verification_source or "", basis.verified_on.isoformat() if basis.verified_on else "")
                    bucket = verified.setdefault(key, [])
                    if basis.article_ref not in bucket:
                        bucket.append(basis.article_ref)

    lines: list[str] = []
    if counsel:
        lines.append(i18n.t("basis_counsel_reviewed", language).format(articles="; ".join(counsel)))
    for (source, verified_on), articles in verified.items():
        lines.append(
            i18n.t("basis_primary_source_verified", language).format(
                articles="; ".join(articles), source=source, date=verified_on
            )
        )
    return lines


def _findings_by_category(findings: list[Finding]) -> dict[str, list[Finding]]:
    grouped: dict[str, list[Finding]] = {}
    for f in findings:
        grouped.setdefault(f.category_id, []).append(f)
    return grouped


# ---------------------------------------------------------------------------
# Section builders
# ---------------------------------------------------------------------------


def _section_report_details_and_methodology(snapshot: ReportSnapshot, styles: dict, report_sha256: str | None) -> list:
    language = snapshot.locale
    brand = snapshot.branding
    meta = i18n.methodology(language)
    elements = [_opener(1, i18n.t("report_details_title", language), styles)]

    scope = f"{snapshot.assessment.client_name} — {snapshot.assessment.audit_date.isoformat()}"
    rows = [
        (i18n.t("label_scope", language), scope),
        # Four version axes, grouped and labelled for what they actually are.
        # "Template" was the old label and told a client nothing; the number it
        # carries is the control catalog. The phantom "glossary v..." and
        # "EU AI Act timeline v..." axes an earlier build emitted are gone --
        # neither has a source in this codebase.
        (i18n.t("label_engine_release", language), snapshot.engine_version),
        (i18n.t("label_control_catalog", language), snapshot.template.template_version),
        (i18n.t("label_scoring_model", language), snapshot.score.score_version),
        (i18n.t("label_regulatory_snapshot", language), snapshot.regulatory_mapping.snapshot_id),
        (i18n.t("label_generated", language), snapshot.generated_at.date().isoformat()),
        (i18n.t("label_reviewed", language), i18n.t("pending_review", language)),
        (i18n.t("label_report_id", language), snapshot.snapshot_hash[:16]),
    ]
    if report_sha256:
        rows.append((i18n.t("label_report_sha256", language), report_sha256))
    rows.append(("", i18n.t("label_version_note", language)))

    detail_table = Table(
        [[Paragraph(_esc(k), styles["DetailKey"]), Paragraph(_esc(v), styles["DetailValue"])] for k, v in rows],
        colWidths=[45 * mm, 125 * mm],
    )
    detail_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    elements.append(detail_table)
    elements.append(Spacer(1, 4 * mm))

    elements.append(Paragraph(i18n.t("methodology_intro_heading", language), styles["H2"]))
    elements.append(Paragraph(_esc(meta["intro"]), styles["Body"]))

    elements.append(Paragraph(i18n.t("methodology_categories_heading", language), styles["H2"]))
    for cat in snapshot.template.categories:
        name = cat.name.get(language, cat.name.get("en", cat.category_id))
        desc = i18n.category_description(cat.category_id, language)
        elements.append(Paragraph(f'<b>{_esc(name)}</b> — {_esc(desc)}', styles["Bullet"]))

    elements.append(Paragraph(i18n.t("methodology_scoring_heading", language), styles["H2"]))
    elements.append(Paragraph(_esc(meta["scoring_explanation"]), styles["Body"]))

    elements.append(Paragraph(i18n.t("methodology_ai_notice_heading", language), styles["H2"]))
    elements.append(_callout_box(meta["ai_generation_notice"], styles, 170 * mm, brand["accent_color"]))

    elements.append(Paragraph(i18n.t("methodology_disclaimer_heading", language), styles["H2"]))
    elements.append(_callout_box(meta["disclaimer"], styles, 170 * mm, brand["accent_color"]))

    return elements


def _section_governance_score(snapshot: ReportSnapshot, chart_paths: dict, styles: dict, doc_width: float) -> list:
    language = snapshot.locale
    score = snapshot.score
    inherent_key = score.inherent_exposure.value
    regulatory_key = score.regulatory_exposure.value

    # Deterministic maturity band, derived from the same configured thresholds
    # that produce the exposure levels below, so the two can never disagree.
    thresholds = snapshot.risk_thresholds
    band_key = maturity_band(score.overall_maturity, thresholds)
    high_max = (thresholds or {}).get("high_risk_max_score", 39)
    medium_max = (thresholds or {}).get("medium_risk_max_score", 69)

    elements = [
        _opener(2, i18n.t("governance_score", language), styles),
        _Gauge(
            score.overall_maturity,
            (high_max + 1, medium_max + 1, float(STRONG_BAND_MIN)),
            _OPENER_CTX["primary"], _OPENER_CTX["accent"],
            width=doc_width, height=58 * mm,
        ),
        Spacer(1, 2 * mm),
        _VerdictBlock(
            f'{i18n.t("band_" + band_key, language)} — {score.overall_maturity:.0f}/100',
            _OPENER_CTX["primary"], _OPENER_CTX["accent"], doc_width,
        ),
        Paragraph(
            _esc(
                i18n.t("band_legend", language).format(
                    high=high_max,
                    weak_from=high_max + 1,
                    medium=medium_max,
                    dev_from=medium_max + 1,
                    strong_to=STRONG_BAND_MIN - 1,
                    strong_from=STRONG_BAND_MIN,
                )
            ),
            styles["BodySmall"],
        ),
        Spacer(1, 3 * mm),
    ]

    metrics_table = Table(
        [
            [
                Paragraph(i18n.t("coverage_label", language), styles["MetricLabel"]),
                Paragraph(i18n.t("evidence_confidence_label", language), styles["MetricLabel"]),
                Paragraph(i18n.t("inherent_exposure_label", language), styles["MetricLabel"]),
                Paragraph(i18n.t("regulatory_exposure_label", language), styles["MetricLabel"]),
            ],
            [
                Paragraph(f"{score.overall_coverage:.0f}%", styles["MetricValue"]),
                Paragraph(f"{score.overall_evidence_confidence:.0f}%", styles["MetricValue"]),
                _risk_chip(inherent_key, i18n.t(RISK_LABEL_KEYS[inherent_key], language), width=26 * mm, font_size=9),
                _risk_chip(regulatory_key, i18n.t(RISK_LABEL_KEYS[regulatory_key], language), width=26 * mm, font_size=9),
            ],
        ],
        colWidths=[doc_width / 4] * 4,
    )
    metrics_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    elements.append(metrics_table)
    elements.append(Spacer(1, 4 * mm))
    # Category scores as small versions of the score gauge rather than a bar
    # chart: one visual language for "a score out of 100" everywhere in the
    # report, and the category page rhymes with the flagship score above. The
    # big gauge stays the hero -- these are a third its size and carry no
    # centred value, only the number and band beside them.
    cells = []
    for cat in snapshot.template.categories:
        cs = score.categories.get(cat.category_id)
        cat_score = cs.maturity if cs else 0.0
        cat_band = maturity_band(cat_score, thresholds)
        name = cat.name.get(language, cat.name.get("en", cat.category_id))
        cells.append([
            _Gauge(
                cat_score, (high_max + 1, medium_max + 1, float(STRONG_BAND_MIN)),
                _OPENER_CTX["primary"], _OPENER_CTX["accent"],
                width=26 * mm, height=15 * mm, show_value=False,
                label=f"{cat_score:.0f}",
            ),
            [
                Paragraph(_esc(name), styles["MiniCatName"]),
                Paragraph(
                    f'{_esc(i18n.t("band_" + cat_band, language))} · {cat_score:.0f}/100',
                    styles["MiniCatBand"],
                ),
            ],
        ])

    rows, pair = [], []
    for cell in cells:
        pair.extend(cell)
        if len(pair) == 4:
            rows.append(pair)
            pair = []
    if pair:
        pair.extend([""] * (4 - len(pair)))
        rows.append(pair)

    col = doc_width / 2
    grid = Table(rows, colWidths=[27 * mm, col - 27 * mm, 27 * mm, col - 27 * mm])
    grid.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    # The heading must never separate from the grid it labels.
    elements.append(KeepTogether([
        Paragraph(i18n.t("category_scores", language), styles["H2"]),
        Spacer(1, 2 * mm),
        grid,
    ]))
    return elements


def _section_executive_summary(narrative: NarrativeOutput, styles: dict, language: str) -> list:
    """The executive summary is model-drafted, so it is marked here as well as
    in the methodology notice. A disclosure the reader only meets if they
    happen to read a later page is the failure this engine tests clients for;
    marking the section itself is the same control applied to us."""
    return [
        _opener(3, i18n.t("executive_summary", language), styles),
        Paragraph(_esc(i18n.t("ai_drafted_marker", language)), styles["BodySmall"]),
        Paragraph(_esc(narrative.executive_summary).replace("\n", "<br/>"), styles["Body"]),
    ]


def _section_gap_analysis(snapshot: ReportSnapshot, narrative: NarrativeOutput, styles: dict) -> list:
    """'Gaps identified' is built entirely from deterministic Finding
    objects (trusted template question text + basis) -- never from the
    model. The single explanation paragraph per category is the only part
    Claude contributes here."""
    language = snapshot.locale
    elements = [_opener(4, i18n.t("gap_analysis", language), styles)]
    explanations = {e.category_id: e.explanation for e in narrative.category_explanations}
    findings_by_cat = _findings_by_category(snapshot.findings)
    question_index = snapshot.template.question_index()

    for cat in snapshot.template.categories:
        cs = snapshot.score.categories[cat.category_id]
        name = cat.name.get(language, cat.name.get("en", cat.category_id))
        cat_risk = risk_level(cs.maturity, None).value
        header = f'{_esc(name)} <font color="{RISK_COLORS[cat_risk]}">({cs.maturity:.0f}/100)</font>'

        # Page-break hygiene: a category header must never be the last thing on
        # a page with its content overleaf. The header is bound to whatever
        # follows it first, so ReportLab moves both together rather than
        # orphaning the heading.
        block: list = [Paragraph(header, styles["H2"])]

        cat_findings = findings_by_cat.get(cat.category_id, [])
        if cat_findings:
            block.append(Paragraph(i18n.t("gaps_identified", language), styles["H3"]))
            for finding in cat_findings:
                question_text = question_index[cat.category_id][finding.question_id].text(language)
                basis_label = i18n.t(BASIS_LABEL_KEYS.get(finding.basis, finding.basis), language)
                block.append(
                    Paragraph(
                        f"{_esc(question_text)} — {_esc(basis_label)}",
                        styles["Bullet"], bulletText="\u2022",
                    )
                )

        # Only the header plus the first two lines are held together. Binding
        # the whole category would push long ones onto a fresh page and leave
        # half-empty pages behind.
        # A category heading landing in the last centimetres of a page leaves
        # the reader with a title and nothing under it. Require room for the
        # heading plus real content, or start the category on the next page.
        elements.append(CondPageBreak(34 * mm))
        elements.append(KeepTogether(block[:4]))
        elements.extend(block[3:])

        explanation = explanations.get(cat.category_id, "")
        if explanation:
            elements.append(
                KeepTogether([
                    Paragraph(i18n.t("why_it_matters", language), styles["H3"]),
                    Paragraph(_esc(explanation), styles["Body"]),
                ])
            )

        if cs.not_assessed_count:
            elements.append(Paragraph(_esc(i18n.not_assessed_line(cs.not_assessed_count, language)), styles["BodySmall"]))

        elements.append(Spacer(1, 3 * mm))

    return elements


def _section_regulatory_mapping(snapshot: ReportSnapshot, styles: dict) -> list:
    """Entirely deterministic: findings.py supplies the gap summaries,
    regulatory.py resolves the pre-reviewed mapping. No narrative input."""
    language = snapshot.locale
    brand = snapshot.branding
    elements = [
        _opener(5, i18n.t("regulatory_mapping_title", language), styles),
        Paragraph(_esc(i18n.t("regulatory_notes", language)), styles["BodySmall"]),
        Spacer(1, 2 * mm),
    ]

    resolved = resolve_all(snapshot.template, snapshot.regulatory_mapping)
    findings_by_cat = _findings_by_category(snapshot.findings)
    question_index = snapshot.template.question_index()

    header = [
        Paragraph(i18n.t("reg_col_category", language), styles["TableHeader"]),
        Paragraph(i18n.t("reg_col_gaps", language), styles["TableHeader"]),
        Paragraph(i18n.t("reg_col_kvkk", language), styles["TableHeader"]),
        Paragraph(i18n.t("reg_col_ai_act", language), styles["TableHeader"]),
        Paragraph(i18n.t("reg_col_gdpr", language), styles["TableHeader"]),
    ]
    table_data = [header]

    for cat in snapshot.template.categories:
        name = cat.name.get(language, cat.name.get("en", cat.category_id))
        cat_findings = findings_by_cat.get(cat.category_id, [])[:3]
        if cat_findings:
            gaps_cell = [
                Paragraph(
                    _esc(question_index[cat.category_id][f.question_id].text(language)),
                    styles["TableBullet"], bulletText="\u2022",
                )
                for f in cat_findings
            ]
        else:
            gaps_cell = [Paragraph("\u2014", styles["TableCell"])]
        mapping = resolved[cat.category_id]
        table_data.append(
            [
                Paragraph(_esc(name), styles["TableCell"]),
                gaps_cell,
                Paragraph(_mapping_cell_markup(mapping, RegulatoryFramework.KVKK, language), styles["TableCell"]),
                Paragraph(_mapping_cell_markup(mapping, RegulatoryFramework.EU_AI_ACT, language), styles["TableCell"]),
                Paragraph(_mapping_cell_markup(mapping, RegulatoryFramework.GDPR, language), styles["TableCell"]),
            ]
        )

    # Width follows information density: the gaps column carries multi-line
    # question text, the three framework columns usually carry one short
    # phrase. The old split gave the framework columns half the table.
    col_widths = [28 * mm, 74 * mm, 24 * mm, 24 * mm, 24 * mm]
    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(_table_style(brand["primary_color"]))
    elements.append(table)

    basis_lines = _basis_lines(resolved, language)
    if basis_lines:
        elements.append(Spacer(1, 3 * mm))
        elements.append(Paragraph(_esc(i18n.t("basis_note_title", language)), styles["H3"]))
        for line in basis_lines:
            elements.append(Paragraph(_esc(line), styles["BodySmall"]))
    return elements


def _milestone_rows(milestones, snapshot: ReportSnapshot, styles: dict, show_controls: bool) -> list:
    """Shared row builder for the timeline and the horizon.

    Unverified dates get the same muted, bracketed treatment the regulatory
    mapping gives an unestablished citation, so a reader who has learned to
    read one reads the other without being taught twice."""
    language = snapshot.locale
    rows = [[
        Paragraph(i18n.t("timeline_col_date", language), styles["TableHeader"]),
        Paragraph(i18n.t("timeline_col_change", language), styles["TableHeader"]),
        Paragraph(i18n.t("timeline_col_basis", language), styles["TableHeader"]),
    ]]
    for m in milestones:
        text = _esc(i18n.milestone(m.key, language))
        if show_controls:
            covered = controls_for(m, snapshot.template)
            if covered:
                text += (
                    f'<br/><font size="7.5" color="#64748b">'
                    f'{_esc(i18n.t("horizon_covered_by", language))}: {_esc(", ".join(covered))}</font>'
                )
        confirmed = m.basis is MilestoneBasis.CONFIRMED
        basis = i18n.t("basis_confirmed" if confirmed else "basis_requires_review", language)
        rows.append([
            Paragraph(_esc(i18n.format_date(m.on, language)), styles["TableCell"]),
            Paragraph(text, styles["TableCell"]),
            Paragraph(
                _esc(basis) if confirmed else f'<i>— {_esc(basis)} —</i>',
                styles["TableCell"],
            ),
        ])
    return rows


def _section_regulatory_timeline(snapshot: ReportSnapshot, styles: dict, doc_width: float) -> list:
    """The regime's dated milestones. Identical for every client; pure
    reference data, none of it narrated by the model."""
    language = snapshot.locale
    brand = snapshot.branding
    rows = _milestone_rows(timeline(), snapshot, styles, show_controls=False)

    date_w, basis_w = 24 * mm, 34 * mm
    table = Table(rows, colWidths=[date_w, doc_width - date_w - basis_w, basis_w], repeatRows=1)
    table.setStyle(_table_style(brand["primary_color"]))

    elements = [_opener(6, i18n.t("timeline_title", language), styles), table]
    if any(m.basis is not MilestoneBasis.CONFIRMED for m in TIMELINE):
        elements += [Spacer(1, 2.5 * mm),
                     Paragraph(_esc(i18n.t("timeline_footnote", language)), styles["BodySmall"])]
    return elements


def _section_regulatory_horizon(snapshot: ReportSnapshot, styles: dict, doc_width: float) -> list:
    """Upcoming obligations filtered to THIS client's profile.

    Derived from the catalog's activates_on dates and the client's own answers,
    so a client with no generative systems is not shown the machine-readable
    marking deadline. Nothing here is speculation: every row is a milestone
    that already exists in the timeline, narrowed by relevance."""
    language = snapshot.locale
    brand = snapshot.branding
    milestones = relevant_horizon(snapshot.template, snapshot.assessment)

    elements = [
        _opener(7, i18n.t("horizon_title", language), styles),
        Paragraph(_esc(i18n.t("horizon_intro", language)), styles["BodySmall"]),
        Spacer(1, 2.5 * mm),
    ]
    if not milestones:
        elements.append(Paragraph(_esc(i18n.t("horizon_none", language)), styles["Body"]))
        return elements

    rows = _milestone_rows(milestones, snapshot, styles, show_controls=True)
    date_w, basis_w = 24 * mm, 34 * mm
    table = Table(rows, colWidths=[date_w, doc_width - date_w - basis_w, basis_w], repeatRows=1)
    table.setStyle(_table_style(brand["primary_color"]))
    elements.append(table)
    if any(m.basis is not MilestoneBasis.CONFIRMED for m in milestones):
        elements += [Spacer(1, 2.5 * mm),
                     Paragraph(_esc(i18n.t("timeline_footnote", language)), styles["BodySmall"])]
    return elements


def _section_roadmap(snapshot: ReportSnapshot, narrative: NarrativeOutput, styles: dict, doc_width: float) -> list:
    language = snapshot.locale
    brand = snapshot.branding
    titles = {w.action_id: w.title for w in narrative.action_wording}
    elements = [_opener(8, i18n.t("roadmap_title", language), styles)]

    actions_by_phase: dict[int, list] = {1: [], 2: [], 3: []}
    for action in snapshot.actions:
        actions_by_phase.setdefault(action.phase, []).append(action)
    for phase_actions in actions_by_phase.values():
        phase_actions.sort(key=lambda a: a.rank)

    header = [
        Paragraph(i18n.t("roadmap_col_phase", language), styles["TableHeader"]),
        Paragraph(i18n.t("roadmap_col_actions", language), styles["TableHeader"]),
    ]
    table_data = [header]
    for phase in (1, 2, 3):
        phase_label = i18n.roadmap_phase_label(phase, language)
        items = actions_by_phase.get(phase, [])
        if items:
            actions_html = "<br/>".join(
                f"{a.rank}. {_esc(titles.get(a.action_id, a.action_id))}" for a in items
            )
        else:
            actions_html = "—"
        table_data.append(
            [Paragraph(f"<b>{_esc(phase_label)}</b>", styles["TableCell"]), Paragraph(actions_html, styles["TableCell"])]
        )

    phase_col_width = 42 * mm
    col_widths = [phase_col_width, doc_width - phase_col_width]
    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(_table_style(brand["primary_color"]))
    elements.append(table)
    return elements


def _section_action_plan(snapshot: ReportSnapshot, narrative: NarrativeOutput, styles: dict) -> list:
    language = snapshot.locale
    brand = snapshot.branding
    wording = {w.action_id: w for w in narrative.action_wording}
    category_names = {c.category_id: c.name.get(language, c.name.get("en", c.category_id)) for c in snapshot.template.categories}
    elements = [_opener(9, i18n.t("prioritized_actions", language), styles)]

    header = [
        Paragraph(i18n.t("col_rank", language), styles["TableHeader"]),
        Paragraph(i18n.t("col_action", language), styles["TableHeader"]),
        Paragraph(i18n.t("col_category", language), styles["TableHeader"]),
        Paragraph(i18n.t("col_effort", language), styles["TableHeader"]),
        Paragraph(i18n.t("col_owner", language), styles["TableHeader"]),
        Paragraph(i18n.t("col_due_date", language), styles["TableHeader"]),
        Paragraph(i18n.t("col_risk", language), styles["TableHeader"]),
    ]
    table_data = [header]

    for action in sorted(snapshot.actions, key=lambda a: a.rank):
        w = wording.get(action.action_id)
        title = w.title if w else action.action_id
        description = w.description if w else ""
        risk_value = action.risk.value
        risk_label_text = i18n.t(RISK_LABEL_KEYS.get(risk_value, ""), language)
        cat_name = category_names.get(action.category_id, action.category_id)
        owner = action.owner or i18n.t("unassigned", language)
        due = action.due_date.isoformat() if action.due_date else "—"
        action_html = f"<b>{_esc(title)}</b><br/>{_esc(description)}"
        table_data.append(
            [
                Paragraph(_esc(action.rank), styles["TableCell"]),
                Paragraph(action_html, styles["TableCell"]),
                Paragraph(_esc(cat_name), styles["TableCell"]),
                Paragraph(_esc(action.effort.value), styles["TableCell"]),
                Paragraph(_esc(owner), styles["TableCell"]),
                Paragraph(_esc(due), styles["TableCell"]),
                _risk_chip(risk_value, risk_label_text, width=15 * mm, font_size=7.5),
            ]
        )

    col_widths = [8 * mm, 52 * mm, 24 * mm, 12 * mm, 20 * mm, 20 * mm, 17 * mm]
    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(_table_style(brand["primary_color"]))
    elements.append(table)
    return elements


def _section_glossary(language: str, styles: dict) -> list:
    elements = [_opener(10, i18n.t("glossary_title", language), styles)]
    for entry in i18n.glossary(language):
        elements.append(Paragraph(f'<b>{_esc(entry["term"])}</b>', styles["GlossaryTerm"]))
        elements.append(Paragraph(_esc(entry["definition"]), styles["Body"]))
    return elements


def _section_closing(snapshot: ReportSnapshot, config: dict, styles: dict, doc_width: float) -> list:
    language = snapshot.locale
    brand = snapshot.branding
    contact_email = config.get("contact_email", "")
    next_steps_template = config.get("next_steps", {}).get(language, config.get("next_steps", {}).get("en", ""))
    next_steps_text = next_steps_template.replace("{contact_email}", contact_email)

    elements = [_opener(11, i18n.t("closing_title", language), styles)]
    closing_box = Table([[Paragraph(_esc(next_steps_text), styles["ClosingBody"])]], colWidths=[doc_width])
    closing_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(brand["primary_color"])),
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
        textColor=colors.HexColor(brand["accent_color"]), fontName=FONT_SEMIBOLD, fontSize=12,
    )
    elements.append(Paragraph(f"{i18n.t('closing_contact', language)}: {_esc(contact_email)}", contact_style))
    return elements


def build_pdf(
    output_path: str,
    snapshot: ReportSnapshot,
    narrative: NarrativeOutput,
    chart_paths: dict,
    config: dict,
    report_sha256: str | None = None,
) -> None:
    _register_fonts()
    language = snapshot.locale
    brand = snapshot.branding
    styles = _build_styles(brand)
    consultancy_name = config.get("consultancy_name", "Cynify")

    registry: dict[int, str] = {}
    _OPENER_CTX.clear()
    _OPENER_CTX.update(
        primary=colors.HexColor(brand["primary_color"]),
        accent=colors.HexColor(brand["accent_color"]),
        muted=colors.HexColor(brand.get("muted_text", "#64748b")),
        registry=registry,
    )
    report_id = snapshot.snapshot_hash[:16]

    doc = BaseDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=22 * mm,
        title=f"{i18n.t('report_title', language)} — {snapshot.assessment.client_name}",
        author=consultancy_name,
    )
    content_frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="content")
    cover_frame = Frame(0, 0, A4[0], A4[1], id="cover", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

    doc.addPageTemplates(
        [
            PageTemplate(
                id="Cover", frames=[cover_frame],
                onPage=_make_cover_page_fn(
                    brand, consultancy_name, snapshot.assessment.client_name,
                    snapshot.assessment.audit_date.isoformat(), language,
                    report_id,
                ),
            ),
            PageTemplate(id="Content", frames=[content_frame], onPageEnd=_make_footer_fn(brand, consultancy_name, language, registry, report_id)),
        ]
    )

    story: list = [NextPageTemplate("Content"), PageBreak()]
    story += _toc_flowables(language, styles, colors.HexColor(brand["accent_color"]))
    story.append(PageBreak())

    story += _section_report_details_and_methodology(snapshot, styles, report_sha256)
    story.append(PageBreak())

    story += _section_governance_score(snapshot, chart_paths, styles, doc.width)
    story.append(PageBreak())

    story += _section_executive_summary(narrative, styles, language)
    story.append(PageBreak())

    story += _section_gap_analysis(snapshot, narrative, styles)
    story.append(PageBreak())

    story += _section_regulatory_mapping(snapshot, styles)
    story.append(PageBreak())

    story += _section_regulatory_timeline(snapshot, styles, doc.width)
    story.append(PageBreak())

    story += _section_regulatory_horizon(snapshot, styles, doc.width)
    story.append(PageBreak())

    story += _section_roadmap(snapshot, narrative, styles, doc.width)
    story.append(PageBreak())

    story += _section_action_plan(snapshot, narrative, styles)
    story.append(PageBreak())

    story += _section_glossary(language, styles)
    story.append(PageBreak())

    story += _section_closing(snapshot, config, styles, doc.width)

    doc.build(story)
