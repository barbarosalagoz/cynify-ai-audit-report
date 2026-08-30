"""Matplotlib chart generation for the PDF report.

Preserves the visual language from the CLI generator unchanged: brand
palette only, no risk-based (red/amber/green) chart coloring. Risk
semantics are conveyed elsewhere in the report as small colored chips
(see pdf_builder.py), never in the charts:
  - a semicircular gauge: a single cyan arc, proportional to the score, on
    a light gray track
  - a horizontal bar chart of per-category maturity, bars uniformly cyan

Adapted from the original dict-based `scoring_result` shape to the
Pydantic AssessmentTemplate / DeterministicScore models.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless -- no display backend needed
import matplotlib.pyplot as plt
import math

from matplotlib.patches import Wedge

from .models import AssessmentTemplate, DeterministicScore
from .scoring import STRONG_BAND_MIN

TRACK_COLOR = "#e2e8f0"


def generate_risk_gauge(
    score: float, out_path: str, brand: dict, band_boundaries: tuple[float, ...] | None = None
) -> str:
    primary = brand.get("primary_color", "#0B1B33")
    accent = brand.get("accent_color", "#38A8E8")

    def angle_for(s: float) -> float:
        return 180.0 * (1 - s / 100.0)

    fig, ax = plt.subplots(figsize=(6, 3.6))
    center = (0, 0)
    radius = 1.0
    band_width = 0.28

    ax.add_patch(
        Wedge(center, radius, 0.0, 180.0, width=band_width, facecolor=TRACK_COLOR, edgecolor="white", linewidth=1.5)
    )
    if score > 0.5:
        ax.add_patch(
            Wedge(center, radius, angle_for(score), 180.0, width=band_width, facecolor=accent, edgecolor="white", linewidth=1.5)
        )

    # Band boundary ticks. The arc geometry was already correct -- it fills
    # from the left in proportion to the score -- but a lone short arc gives no
    # sense of WHERE the score sits. These ticks put the band boundaries from
    # the report's legend onto the gauge itself, so the band label underneath
    # is visibly derived rather than asserted.
    for boundary in band_boundaries or ():
        theta = math.radians(angle_for(boundary))
        for r0, r1 in ((radius - band_width, radius),):
            ax.plot(
                [math.cos(theta) * r0, math.cos(theta) * r1],
                [math.sin(theta) * r0, math.sin(theta) * r1],
                color="white", linewidth=1.6, solid_capstyle="butt", zorder=5,
            )

    ax.text(0, -0.32, f"{score:.0f}", ha="center", va="center", fontsize=34, fontweight="bold", color=primary)
    ax.text(0, -0.58, "/ 100", ha="center", va="center", fontsize=12, color="#64748b")

    ax.set_xlim(-1.15, 1.15)
    ax.set_ylim(-0.75, 1.15)
    ax.set_aspect("equal")
    ax.axis("off")

    fig.savefig(out_path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def generate_category_bar_chart(
    template: AssessmentTemplate, score: DeterministicScore, locale: str, out_path: str, brand: dict
) -> str:
    primary = brand.get("primary_color", "#0B1B33")
    accent = brand.get("accent_color", "#38A8E8")

    names = [c.name.get(locale, c.name.get("en", c.category_id)) for c in template.categories]
    values = [score.categories[c.category_id].maturity for c in template.categories]

    fig, ax = plt.subplots(figsize=(7.2, 0.6 * len(names) + 1.0))
    y_pos = list(range(len(names)))
    ax.barh(y_pos, values, color=accent, height=0.58, edgecolor="white", linewidth=0.8, zorder=3)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(names, fontsize=10.5, color=primary)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.tick_params(axis="x", labelsize=9, colors=primary)
    ax.set_xlabel("")

    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color("#cbd5e1")
    ax.grid(axis="x", color=TRACK_COLOR, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)

    for y, v in zip(y_pos, values):
        ax.text(v + 1.5, y, f"{v:.0f}", va="center", fontsize=9.5, color=primary, fontweight="bold")

    fig.tight_layout()
    fig.savefig(out_path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def generate_charts(
    template: AssessmentTemplate,
    score: DeterministicScore,
    locale: str,
    brand: dict,
    out_dir: str,
    thresholds: dict | None = None,
) -> dict[str, str]:
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    gauge_path = str(Path(out_dir) / "governance_gauge.png")
    bar_path = str(Path(out_dir) / "category_scores.png")

    # Boundaries come from the same configured thresholds the band label uses,
    # so the ticks and the label can never disagree.
    t = thresholds or {}
    generate_risk_gauge(
        score.overall_maturity,
        gauge_path,
        brand,
        band_boundaries=(
            t.get("high_risk_max_score", 39),
            t.get("medium_risk_max_score", 69),
            STRONG_BAND_MIN,
        ),
    )
    generate_category_bar_chart(template, score, locale, bar_path, brand)

    return {"gauge": gauge_path, "bar": bar_path}
