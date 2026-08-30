# Report visual redesign — design spec

Rendering only. The deterministic content layer, grounding, scoring, findings
and regulatory mapping are untouched; all 257 tests must pass unchanged, which
is what proves it.

Status: **awaiting approval**. Engine v2.1.0 → proposed v2.2.0.

---

## 1. What exists today (Step 0 findings)

| | Current |
|---|---|
| Library | ReportLab 5.0.0, `BaseDocTemplate` + `platypus` flowables |
| Charts | **matplotlib 3.11.1**, rasterised to PNG at `dpi=220`, placed via `Image` |
| Body font | **DejaVu Sans**, loaded from *inside the matplotlib install* (`matplotlib.get_data_path()/fonts/ttf`) |
| Page | A4, margins 20mm / 20mm / 20mm / 22mm bottom |
| Palette | primary `#0b1437`, accent `#38bdf8`, muted `#64748b`, body `#1e293b` |
| Type scale | H1 18, H2 13, H3 10.5, Body 10/15, small 8.5/12, table cell 8.5/11.5 |
| Structure | Cover page template + Content template; 11 sections, `PageBreak()` between each |
| Tables | One shared `_table_style()`: navy header, zebra `#f8fafc`, 0.4pt full grid, 5pt side padding |

Three things stand out as root causes of the "default-generated" feel:

1. **The font is borrowed from matplotlib.** DejaVu Sans is a system-ish
   fallback face, not a brand choice, and it is the single largest contributor
   to the generic look. It also means the report's typography silently depends
   on a charting library's data directory.
2. **Charts are raster.** At 220 dpi they are acceptable on screen and soft in
   print, and they cannot share the document's font or palette tokens.
3. **One style fits every table.** Mapping, timeline, Horizon and action-plan
   tables have very different column shapes and all get 5pt padding and a full
   grid, which is what produces the wall-of-text density.

## 2. Decisions taken (Founder, approved)

1. **Inter**, embedded from real TTF sources — not fontsource woff2
   conversions, which produced broken glyphs once before. Turkish glyphs
   (`ğ ı İ ş ç ö ü`, both cases) verified by rasterising actual output.
2. **Static TOC**, section names + numbers, no page numbers. After the cover.
3. **Charts rebuilt as vector** in the brand system. Budgeted as the largest
   single item.
4. **Full-bleed navy cover.**
5. **Bracket motif in exactly two places**: the score verdict block, and major
   section-number openers.

## 3. Type scale

Inter, embedded subset covering Latin + Latin Extended-A (Turkish lives in
Latin-1 Supplement and Latin Extended-A; `ı` U+0131 and `İ` U+0130 are the two
to check first).

| Role | Size / leading | Weight | Colour |
|---|---|---|---|
| Cover title | 30 / 36 | SemiBold | `#F8FAFC` |
| Section number | 40 / 40 | Bold | navy 15% tint |
| H1 section | 19 / 25 | SemiBold | navy |
| H2 subsection | 13 / 18 | SemiBold | navy |
| H3 | 10.5 / 15 | Medium | cyan |
| Body | 10 / 14.5 | Regular | `#1E293B` |
| Table header | 8.5 / 11.5 | SemiBold | white on navy |
| Table cell | 8.5 / 12.5 | Regular | `#1E293B` |
| Caption / footer | 8 / 11 | Regular | slate `#64748B` |

Body leading moves 15 → 14.5 at the same 10pt size: 1.45, still above the 1.4
floor, and the tighter figure reads better in Inter than in DejaVu because
Inter's x-height is larger.

## 4. Palette

```
navy      #0B1B33   headings, table headers, cover field, structure
navy-700  #16294A   section rules, secondary structure
cyan      #38A8E8   accents only: rules, markers, brackets, links
ink       #1E293B   body text
slate     #64748B   captions, footers, muted cells
line      #E2E8F0   hairlines, table grid
tint      #F8FAFC   zebra rows, callout fills
```

Verdict colours keep their current values, which are already colourblind-safe
in pairing because every one is **always accompanied by its text label** — the
chip renders label + colour, never colour alone:

```
pass / low        #22C55E
needs-evidence    #F2A33C
fail / high       #F05D5E
```

**Open question for you.** `config.json` currently ships `primary_color
#0b1437` and `accent_color #38bdf8`, which differ from the brand values in your
brief (`#0B1B33`, `#38A8E8`). The brand values are very slightly deeper and
less saturated. I propose updating `config.json` to the brief's values so the
report matches the site — but branding flows through `ReportSnapshot`, so this
is a data change, not just a style one. Say if you would rather leave the
config alone and treat the current hexes as canonical.

## 5. Geometry and rhythm

- Margins **18mm** left/right, 18mm top, 20mm bottom — slightly wider text
  column than today's 20mm, buying back the line length Inter's larger
  x-height costs.
- Baseline unit **4pt**. Every vertical gap is a multiple: 4 / 8 / 12 / 16 / 24.
- Section opener: number + rule + title + optional one-line description, then
  24pt before body.
- Tables: 7pt side padding (from 5), 8pt top/bottom. Horizontal rules only —
  the full grid goes. Header row navy, zebra at `#F8FAFC`.
- "Hukuki inceleme gerektirir" cells render in slate italic on the tint, so
  they read as absence-of-claim rather than as content, matching `/evidence`.

## 6. Component work, in build order

1. **Cover** — full-bleed navy, logo, title hierarchy, metadata block
   (client / date / report ID), AI notice as a formal ruled note, bracket corners.
2. **Furniture** — footer rule, section name left, page number right, "Cynify ·
   Gizli" and report ID; static TOC page after the cover.
3. **Tables** — per-table column widths, TR-first (Turkish strings run longer
   than English and are where wrapping breaks).
4. **Components** — score block (gauge + band + legend + bracketed verdict),
   category bars, verdict chips, callout boxes.
5. **Pagination** — `KeepTogether` on headings + first 3 lines, no lone header
   rows, `CondPageBreak` before major sections. Verified in both locales.

## 7. Verification

- `pdftoppm` / `pdftocairo` are available, so every step is rasterised and
  inspected rather than assumed — including the Turkish glyph check on real
  output before any further work proceeds.
- `tests/test_pdf_rendering.py` builds a PDF from fixtures with a stubbed
  narrative, so iteration needs no Anthropic API key.
- Full suite after every step. 257 passing, unchanged.
