"""Chart generation.

Charts are now drawn as **native vector** inside `pdf_builder`, using
ReportLab's graphics primitives, rather than rasterised by matplotlib and
placed as images. The old approach produced PNGs at 220 dpi: acceptable on
screen, soft in print, and structurally unable to share the document's font or
palette tokens -- the chart labels were set in matplotlib's font while the body
was set in the report's.

This function is kept so callers (`jobs.py`, the rendering tests) need no
change. It returns an empty mapping: there are no chart files any more, and
`build_pdf` ignores the argument. It will be removed once no caller passes it.
"""
from __future__ import annotations

from .models import AssessmentTemplate, DeterministicScore


def generate_charts(
    template: AssessmentTemplate,
    score: DeterministicScore,
    locale: str,
    brand: dict,
    out_dir: str,
    thresholds: dict | None = None,
) -> dict[str, str]:
    """No-op retained for call-site compatibility. See module docstring."""
    return {}
