"""SVG share card (1200x630): the finding on the left, the graph-paper reliability diagram on
the right. Self-contained: fonts embedded as data URIs, no external images, every string from
the input escaped and fitted with an ellipsis."""

from __future__ import annotations

from html import escape

from ..models import Report
from .common import (
    FIELD,
    INK,
    INK_2,
    OCHRE,
    REPO,
    SANS,
    TOOL,
    chars_for,
    fit_headline,
    fit_size,
    font_face_css,
    pct,
    truncate,
)
from .diagram import CARD_CSS, reliability

W, H, M = 1200, 630, 64
P = 376  # plot side
MARGIN = (24, 28, 76, 84)  # sheet around the plot: top, right, bottom, left
PX = W - M - MARGIN[1] - P
PY = 88
SHEET_BOTTOM = 540  # the sheet runs off the top edge and stops above the footer
TEXT_W = PX - MARGIN[3] - 48 - M  # left column width
SHADOW = "#E2D2B2"


def _e(text: object) -> str:
    return escape(str(text), quote=True)


def label_line(report: Report) -> str:
    g = report.overall
    kind = "RICE" if report.dataset.method == "rice" else "ICE"
    name = report.settings.get("name") or ""
    base = f"{g.n} shipped {kind} forecasts"
    return f"{name}: {base}" if name else f"Calibration of {base}"


def render_svg(report: Report) -> str:
    g = report.overall
    hero = report.hero
    hero_size = fit_size(hero, TEXT_W, 160, 96, 900)
    size, lines = fit_headline(report.tail, TEXT_W, (56, 52, 48, 44, 40), 2)
    top = truncate(label_line(report), chars_for(TEXT_W, 24, 700))
    head_y = 344
    headline = "".join(
        f'<text x="{M}" y="{head_y + i * (size + 4)}" font-size="{size}" font-weight="800" '
        f'fill="{INK}" letter-spacing="-1">{_e(line)}</text>' for i, line in enumerate(lines))
    figs = [(pct(g.hit_rate), "delivered"), (pct(g.mean_confidence), "confidence"),
            (f"{g.brier:.2f}", "Brier score")]
    col = TEXT_W // 3
    fig_y = 488 if len(lines) == 2 else 440
    figures = "".join(
        f'<text x="{M + i * col}" y="{fig_y}" font-size="44" font-weight="800" fill="{INK}" '
        f'letter-spacing="-0.5">{_e(v)}</text>'
        f'<text x="{M + i * col}" y="{fig_y + 28}" font-size="20" fill="{INK_2}">'
        f'{_e(truncate(lab, chars_for(col - 24, 20)))}</text>'
        for i, (v, lab) in enumerate(figs))
    rules = "".join(
        f'<line x1="{M + i * col - 24}" y1="{fig_y - 44}" x2="{M + i * col - 24}" '
        f'y2="{fig_y + 36}" stroke="#D6C29C" stroke-width="1.5"/>' for i in (1, 2))
    sx0 = PX - MARGIN[3]
    sw = P + MARGIN[1] + MARGIN[3]
    label = f"{report.title}. {label_line(report)}."
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{_e(label)}">
<title>{_e(label)}</title>
<style>{font_face_css(mono=False)}{CARD_CSS}</style>
<rect width="{W}" height="{H}" fill="{FIELD}"/>
<g font-family='{SANS}'>
<text x="{M}" y="100" font-size="24" font-weight="700" fill="{INK}">{_e(top)}</text>
<text x="{M}" y="276" font-size="{hero_size}" font-weight="900" fill="{OCHRE}" letter-spacing="-4">{_e(hero)}</text>
{headline}
{rules}
{figures}
<text x="{M}" y="{H - M + 8}" font-size="20" fill="{INK}"><tspan font-weight="700">{TOOL}</tspan><tspan dx="16" fill="{INK_2}">Part of the PM tools family</tspan><tspan dx="16" fill="{INK_2}">{REPO}</tspan></text>
<rect x="{sx0 + 6}" y="-10" width="{sw}" height="{SHEET_BOTTOM + 16}" fill="{SHADOW}"/>
<svg x="{sx0}" y="-10" width="{sw}" height="{SHEET_BOTTOM + 10}" viewBox="{sx0} -10 {sw} {SHEET_BOTTOM + 10}" font-size="15">
<g>{reliability(report, PX, PY, P, font=15, margin=(PY + 10, MARGIN[1], SHEET_BOTTOM - PY - P, MARGIN[3]), key=True)}</g>
</svg>
</g>
</svg>
"""
