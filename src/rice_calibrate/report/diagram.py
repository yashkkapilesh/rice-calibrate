"""The signature object: a forecaster's reliability diagram on a sheet of graph paper.

Stated confidence on x, the share of forecasts that delivered on y. The diagonal is perfect
calibration; the triangle under it (said more than happened) is shaded as overconfidence.
Each 10-point confidence bin is an ochre dot sized by its count, with a Wilson 95% interval;
each PM with enough forecasts is a small ink diamond.

The output uses CSS classes, not colours, so the HTML report can theme it for light and dark
and the SVG card can give it fixed colours (see :data:`CARD_CSS`).
"""

from __future__ import annotations

import math
from html import escape

from ..models import Report
from .common import (
    FIELD_INK_2,
    GRID_MAJOR,
    GRID_MINOR,
    INK,
    INK_2,
    OCHRE,
    OCHRE_TEXT,
    SHEET,
    UNDER,
    text_width,
    truncate,
)

# Fixed colours for standalone SVG (the share card).
CARD_CSS = f"""
.sheet{{fill:{SHEET};stroke:{GRID_MAJOR};stroke-width:1}}
.gmin{{stroke:{GRID_MINOR};stroke-width:1}}
.gmaj{{stroke:{GRID_MAJOR};stroke-width:1}}
.ax{{stroke:{INK};stroke-width:1.5;fill:none}}
.tick{{fill:{INK_2}}}
.axt{{fill:{INK};font-weight:600}}
.diag{{stroke:{INK};stroke-width:1.5;stroke-dasharray:6 5;fill:none}}
.diagl{{fill:{INK_2}}}
.over{{fill:{OCHRE};fill-opacity:.08}}
.hatch{{stroke:{OCHRE};stroke-opacity:.22;stroke-width:1}}
.overl{{fill:{OCHRE_TEXT};font-weight:700}}
.underl{{fill:{UNDER};font-weight:700}}
.curve{{stroke:{OCHRE};stroke-width:2.5;fill:none;stroke-linejoin:round}}
.ci{{stroke:{OCHRE};stroke-width:2}}
.bin{{fill:{OCHRE};stroke:{SHEET};stroke-width:2}}
.binl{{fill:{INK};font-weight:600;paint-order:stroke;stroke:{SHEET};stroke-width:4px;stroke-linejoin:round}}
.binl2{{fill:{FIELD_INK_2}}}
.pm{{fill:{INK};stroke:{SHEET};stroke-width:1.5}}
.pml{{fill:{INK};paint-order:stroke;stroke:{SHEET};stroke-width:4px;stroke-linejoin:round}}
.lead{{stroke:{INK};stroke-width:1;fill:none}}
"""


def _e(text: object) -> str:
    return escape(str(text), quote=True)


def _f(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v))


def _place_labels(items: list[tuple[float, float, str]], font: float, box: tuple[float, float,
                  float, float], taken: list[tuple[float, float, float, float]]
                  ) -> list[tuple[float, float, str, str]]:
    """Greedy label placement: right of the marker, else left, else nudged down.
    Returns (x, y, anchor, text). ``taken`` holds boxes to avoid (x0, y0, x1, y1)."""
    x0b, y0b, x1b, y1b = box
    out = []
    h = font * 1.15
    for mx, my, text in sorted(items, key=lambda t: (t[1], t[0])):
        w = text_width(text, font, 500) + 2
        placed = None
        for dy in (0, -h * 0.9, h * 0.9, -h * 1.8, h * 1.8, -h * 2.7, h * 2.7, -h * 3.6):
            for side in ("r", "l"):
                lx = mx + 9 if side == "r" else mx - 9 - w
                ly = my + font * 0.35 + dy
                rect = (lx, ly - font * 0.85, lx + w, ly + font * 0.25)
                if rect[0] < x0b or rect[2] > x1b or rect[1] < y0b or rect[3] > y1b:
                    continue
                if any(not (rect[2] < t[0] or rect[0] > t[2] or rect[3] < t[1] or rect[1] > t[3])
                       for t in taken):
                    continue
                placed = (lx, ly, "start" if dy == 0 else f"{mx:.1f},{my:.1f}", text)
                taken.append(rect)
                break
            if placed:
                break
        if not placed:  # crowded: label right (or left at the edge) and accept the overlap
            lx = mx + 9 if mx + 9 + w <= x1b else mx - 9 - w
            placed = (lx, my + font * 0.35, "start", text)
        out.append(placed)
    return out


def reliability(report: Report, px: float, py: float, size: float, font: float = 16,
                margin: tuple[float, float, float, float] = (24, 24, 76, 84),
                show_pms: bool = True, max_label: int = 14, key: bool = False) -> str:
    """SVG elements for the diagram. The plot square has its top-left at (px, py) and side
    ``size``; ``margin`` (top, right, bottom, left) is the extra sheet around it for labels."""
    P = size
    mt, mr, mb, ml = margin
    major = P / 10
    minor = P / 50
    sx0, sy0 = px - ml, py - mt
    sx1, sy1 = px + P + mr, py + P + mb

    def X(v: float) -> float:
        return px + v * P

    def Y(v: float) -> float:
        return py + P - v * P

    out = [f'<rect class="sheet" x="{_f(sx0)}" y="{_f(sy0)}" width="{_f(sx1 - sx0)}" '
           f'height="{_f(sy1 - sy0)}"/>']
    # Graph paper: minor every 2 points, major every 10, aligned to the axes.
    minors, majors = [], []
    k0 = math.ceil((sx0 - px) / minor)
    k1 = math.floor((sx1 - px) / minor)
    for k in range(k0, k1 + 1):
        x = px + k * minor
        (majors if k % 5 == 0 else minors).append(f"M{x:.1f} {sy0:.1f}V{sy1:.1f}")
    k0 = math.ceil((sy0 - py) / minor)
    k1 = math.floor((sy1 - py) / minor)
    for k in range(k0, k1 + 1):
        y = py + k * minor
        (majors if k % 5 == 0 else minors).append(f"M{sx0:.1f} {y:.1f}H{sx1:.1f}")
    out.append(f'<path class="gmin" d="{"".join(minors)}"/>')
    out.append(f'<path class="gmaj" d="{"".join(majors)}"/>')

    # Overconfidence: the triangle under the diagonal, tinted and hatched.
    out.append(f'<path class="over" d="M{X(0):.1f} {Y(0):.1f}L{X(1):.1f} {Y(0):.1f}'
               f'L{X(1):.1f} {Y(1):.1f}Z"/>')
    hatch = []
    step = major / 2
    n = int(2 * P / step)
    for i in range(1, n):
        c = i * step  # lines x + y = c, from the bottom/right edge up to the diagonal
        sx, sy = (c, 0.0) if c <= P else (P, c - P)
        hatch.append(f"M{px + sx:.1f} {py + P - sy:.1f}L{px + c / 2:.1f} {py + P - c / 2:.1f}")
    out.append(f'<path class="hatch" d="{"".join(hatch)}"/>')

    # Axes and ticks.
    out.append(f'<path class="ax" d="M{X(0):.1f} {Y(1):.1f}V{Y(0):.1f}H{X(1):.1f}"/>')
    ticks = []
    for v in range(0, 101, 20):
        t = v / 100
        ticks.append(f'<text class="tick" x="{X(t):.1f}" y="{Y(0) + font * 1.5:.1f}" '
                     f'text-anchor="middle">{v}%</text>')
        ticks.append(f'<text class="tick" x="{X(0) - 10:.1f}" y="{Y(t) + font * 0.35:.1f}" '
                     f'text-anchor="end">{v}%</text>')
    out.extend(ticks)
    out.append(f'<text class="axt" x="{X(0.5):.1f}" y="{Y(0) + font * 3.1:.1f}" '
               f'text-anchor="middle">Stated confidence</text>')
    yx, yy = X(0) - ml + font * 1.1, Y(0.5)
    out.append(f'<text class="axt" x="{yx:.1f}" y="{yy:.1f}" text-anchor="middle" '
               f'transform="rotate(-90 {yx:.1f} {yy:.1f})">Share that delivered</text>')

    # Perfect calibration.
    out.append(f'<path class="diag" d="M{X(0):.1f} {Y(0):.1f}L{X(1):.1f} {Y(1):.1f}"/>')
    lx, ly = X(0.30) - font * 0.45, Y(0.30) - font * 0.45
    out.append(f'<text class="diagl" x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" '
               f'transform="rotate(-45 {lx:.1f} {ly:.1f})">Perfect calibration</text>')
    out.append(f'<text class="overl" x="{X(0.24):.1f}" y="{Y(0.04):.1f}">Overconfident</text>')
    out.append(f'<text class="underl" x="{X(0.03):.1f}" y="{Y(0.96) + font * 0.4:.1f}">'
               'Underconfident</text>')

    taken: list[tuple[float, float, float, float]] = [
        (X(0.24), Y(0.04) - font, X(0.24) + text_width("Overconfident", font, 700), Y(0.04) + 4),
        (X(0.03), Y(0.96) - font * 0.6, X(0.03) + text_width("Underconfident", font, 700),
         Y(0.96) + font * 0.6),
    ]
    bins = [b for b in report.bins if b.n]
    if bins:
        top = max(b.n for b in bins)
        pts = " ".join(f"{X(b.mean_confidence):.1f},{Y(b.hit_rate):.1f}" for b in bins)
        if len(bins) > 1:
            out.append(f'<polyline class="curve" points="{pts}"/>')
        for b in bins:
            cx = X(b.mean_confidence)
            cap = 6
            out.append(f'<path class="ci" d="M{cx:.1f} {Y(b.ci_low):.1f}V{Y(b.ci_high):.1f}'
                       f'M{cx - cap:.1f} {Y(b.ci_low):.1f}h{2 * cap}'
                       f'M{cx - cap:.1f} {Y(b.ci_high):.1f}h{2 * cap}"/>')
            taken.append((cx - cap, Y(b.ci_high), cx + cap, Y(b.ci_low)))
        for b in bins:
            cx, cy = X(b.mean_confidence), Y(b.hit_rate)
            r = 6 + 9 * math.sqrt(b.n / top)
            out.append(f'<circle class="bin" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}"/>')
            taken.append((cx - r, cy - r, cx + r, cy + r))
        # PM markers are reserved first so bin labels steer around them.
        if show_pms:
            for g in report.by_pm:
                if g.verdict != "too few forecasts":
                    mx, my = X(g.mean_confidence), Y(g.hit_rate)
                    taken.append((mx - 7, my - 7, mx + 7, my + 7))
        # Bin labels: "2 of 14" beside each dot (right, left, above, below; first free spot).
        labels = []
        for b in bins:
            cx, cy = X(b.mean_confidence), Y(b.hit_rate)
            r = 6 + 9 * math.sqrt(b.n / top)
            text = f"{b.hits} of {b.n}"
            w = text_width(text, font, 600)
            options = [
                (cx + r + 8, cy + font * 0.35, "start", cx + r + 8),
                (cx - r - 8, cy + font * 0.35, "end", cx - r - 8 - w),
                (cx, cy - r - 8, "middle", cx - w / 2),
                (cx, cy + r + font, "middle", cx - w / 2),
            ]
            chosen = None
            for tx, ty, anchor, left in options:
                rect = (left, ty - font * 0.85, left + w, ty + font * 0.15)
                if rect[0] < sx0 + 4 or rect[2] > sx1 - 4:
                    continue
                if any(not (rect[2] < t[0] or rect[0] > t[2] or rect[3] < t[1] or rect[1] > t[3])
                       for t in taken):
                    continue
                chosen = (tx, ty, anchor, text, rect)
                break
            if chosen is None:
                tx, ty, anchor, left = options[0] if cx + r + 8 + w <= sx1 - 4 else options[1]
                chosen = (tx, ty, anchor, text, (left, ty - font * 0.85, left + w, ty))
            labels.append(chosen[:4])
            taken.append(chosen[4])
        out.extend(f'<text class="binl" x="{x:.1f}" y="{y:.1f}"'
                   f'{" text-anchor=" + chr(34) + a + chr(34) if a != "start" else ""}>'
                   f'{_e(t)}</text>' for x, y, a, t in labels)

    if show_pms:
        items = []
        for g in report.by_pm:
            if g.verdict == "too few forecasts":
                continue
            mx, my = X(g.mean_confidence), Y(g.hit_rate)
            s = 5.5
            out.append(f'<path class="pm" d="M{mx:.1f} {my - s:.1f}L{mx + s:.1f} {my:.1f}'
                       f'L{mx:.1f} {my + s:.1f}L{mx - s:.1f} {my:.1f}Z"/>')
            items.append((mx, my, truncate(g.name, max_label)))
        for x, y, a, t in _place_labels(items, font, (sx0 + 4, sy0 + 4, sx1 - 4, Y(0) + 6),
                                        taken):
            if a != "start":  # nudged off its marker: draw a short leader line
                mx, my = (float(v) for v in a.split(","))
                w = text_width(t, font, 500)
                ex = x if abs(x - mx) < abs(x + w - mx) else x + w
                out.append(f'<path class="lead" d="M{mx:.1f} {my:.1f}L{ex:.1f} '
                           f'{y - font * 0.35:.1f}"/>')
            out.append(f'<text class="pml" x="{x:.1f}" y="{y:.1f}">{_e(t)}</text>')
    if key:
        ky = py - font * 1.6
        out.append(f'<circle class="bin" cx="{X(0) + 7:.1f}" cy="{ky - font * 0.32:.1f}" r="7"/>'
                   f'<text class="binl2" x="{X(0) + 20:.1f}" y="{ky:.1f}">Confidence bin, '
                   'sized by count, with 95% interval</text>')
        if show_pms and any(g.verdict != "too few forecasts" for g in report.by_pm):
            ky2 = ky - font * 1.5
            cy = ky2 - font * 0.32
            out.append(f'<path class="pm" d="M{X(0) + 7:.1f} {cy - 5.5:.1f}l5.5 5.5l-5.5 5.5'
                       f'l-5.5 -5.5Z"/><text class="binl2" x="{X(0) + 20:.1f}" y="{ky2:.1f}">'
                       'One PM: average confidence and share delivered</text>')
    return "".join(out)


def sheet_bounds(px: float, py: float, size: float,
                 margin: tuple[float, float, float, float] = (24, 24, 76, 84)
                 ) -> tuple[float, float, float, float]:
    mt, mr, mb, ml = margin
    return px - ml, py - mt, size + ml + mr, size + mt + mb
