"""Matplotlib chart generation for the PDF report.

Produces two PNGs, both in the Cynify brand palette only — no risk-based
(red/amber/green) coloring. Risk semantics are conveyed elsewhere in the
report as small colored chips (see pdf_builder.py), never in the charts:
  - a semicircular gauge: a single cyan arc, proportional to the score, on
    a light gray track
  - a horizontal bar chart of per-category scores, bars uniformly cyan
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless — no display backend needed
import matplotlib.pyplot as plt
from matplotlib.patches import Wedge

TRACK_COLOR = "#e2e8f0"


def generate_risk_gauge(score: float, out_path: str, brand: dict) -> str:
    primary = brand.get("primary_color", "#0b1437")
    accent = brand.get("accent_color", "#38bdf8")

    def angle_for(s: float) -> float:
        return 180.0 * (1 - s / 100.0)

    fig, ax = plt.subplots(figsize=(6, 3.6))
    center = (0, 0)
    radius = 1.0
    band_width = 0.28

    # Full track, light gray, the entire semicircle.
    ax.add_patch(
        Wedge(center, radius, 0.0, 180.0, width=band_width, facecolor=TRACK_COLOR, edgecolor="white", linewidth=1.5)
    )
    # Progress arc, cyan, proportional to score. Wedge sweeps counterclockwise
    # from theta1 to theta2; angle_for() decreases as score increases, so
    # [angle_for(score), 180] is always the correct "filled from zero" span.
    if score > 0.5:
        ax.add_patch(
            Wedge(center, radius, angle_for(score), 180.0, width=band_width, facecolor=accent, edgecolor="white", linewidth=1.5)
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


def generate_category_bar_chart(categories: dict, out_path: str, brand: dict) -> str:
    primary = brand.get("primary_color", "#0b1437")
    accent = brand.get("accent_color", "#38bdf8")

    items = list(categories.items())  # preserves weights.json order
    names = [c["name"] for _, c in items]
    scores = [c["score"] for _, c in items]

    fig, ax = plt.subplots(figsize=(7.2, 0.6 * len(items) + 1.0))
    y_pos = list(range(len(items)))
    ax.barh(y_pos, scores, color=accent, height=0.58, edgecolor="white", linewidth=0.8, zorder=3)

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

    for y, s in zip(y_pos, scores):
        ax.text(s + 1.5, y, f"{s:.0f}", va="center", fontsize=9.5, color=primary, fontweight="bold")

    fig.tight_layout()
    fig.savefig(out_path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def generate_charts(scoring_result: dict, brand: dict, out_dir: str) -> dict:
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    gauge_path = str(Path(out_dir) / "risk_gauge.png")
    bar_path = str(Path(out_dir) / "category_scores.png")

    generate_risk_gauge(scoring_result["overall_score"], gauge_path, brand)
    generate_category_bar_chart(scoring_result["categories"], bar_path, brand)

    return {"gauge": gauge_path, "bar": bar_path}
