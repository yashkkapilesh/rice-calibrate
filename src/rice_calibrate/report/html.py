"""Self-contained HTML report (no JavaScript, strict CSP, light and dark).

Layout: a warm paper field holding the finding, the key figures and the reliability diagram
drawn on a sheet of graph paper; then, on white, what to change, impact estimates against
outcomes per PM, calibration tables, the biggest misses, the method and the family footer.
"""

from __future__ import annotations

import math
from html import escape

from .. import __version__
from ..badge import badge_markdown, badge_url
from ..models import Group, Report
from .common import (
    FIELD,
    FIELD_INK_2,
    GRID_MAJOR,
    GRID_MINOR,
    MONO,
    OCHRE,
    OCHRE_TEXT,
    REPO,
    SANS,
    SHEET,
    TOOL,
    UNDER,
    brier,
    figures,
    font_face_css,
    pct,
    plural,
    points,
    ratio,
)
from .diagram import reliability, sheet_bounds
from .presentation import enhance_report

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:"
PLOT = 400
FONT = 17
MARGIN = (78, 30, 84, 92)

LIGHT = {
    "paper": "#FFFFFF", "ink": "#111111", "ink-2": "#555555", "rule": "#E4E4E4",
    "field": FIELD, "field-ink": "#111111", "field-ink-2": FIELD_INK_2, "field-rule": "#D6C29C",
    "sheet": SHEET, "gmin": GRID_MINOR, "gmaj": GRID_MAJOR, "shadow": "#E2D2B2",
    "ochre": OCHRE, "ochre-text": OCHRE_TEXT, "under": UNDER, "over-tint": "rgba(180,83,9,.08)",
    "track": "#F1ECE2", "focus": "#111111", "panel": "#FAF8F4",
}
DARK = {
    "paper": "#121212", "ink": "#F2F2F2", "ink-2": "#B8B8B8", "rule": "#2E2E2E",
    "field": "#211A11", "field-ink": "#F2F2F2", "field-ink-2": "#D9C8AE", "field-rule": "#4A3B26",
    "sheet": "#17130E", "gmin": "#241D14", "gmaj": "#3A2E1E", "shadow": "#0D0A06",
    "ochre": "#E58A3A", "ochre-text": "#F0A35E", "under": "#6CB4E8",
    "over-tint": "rgba(229,138,58,.10)", "track": "#262019", "focus": "#F2F2F2",
    "panel": "#1A1A1A",
}


def e(text: object) -> str:
    return escape(str(text), quote=True)


def _vars(tokens: dict[str, str]) -> str:
    return ";".join(f"--{k}:{v}" for k, v in tokens.items())


def _css() -> str:
    dark = _vars(DARK)
    return font_face_css() + f"""
:root{{{_vars(LIGHT)};color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark};color-scheme:dark}}}}
:root[data-theme=dark]{{{dark};color-scheme:dark}}
*,*::before,*::after{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%;text-size-adjust:100%}}
body{{margin:0;background:var(--paper);color:var(--ink);font:400 16px/1.55 {SANS};
-webkit-font-smoothing:antialiased}}
a{{color:inherit;text-underline-offset:3px;text-decoration-thickness:1px}}
a:focus-visible{{outline:2px solid var(--focus);outline-offset:2px;border-radius:2px}}
.mono,code{{font-family:{MONO};font-size:13px}}
.wrap{{width:min(1120px,100% - 2*max(5vw,16px));margin-inline:auto}}
.skip{{position:absolute;left:-9999px}}.skip:focus{{left:16px;top:16px;background:var(--paper);
padding:8px 12px;z-index:9}}
h1,h2,h3{{margin:0}}
h2{{font-size:24px;line-height:1.25;letter-spacing:-.01em;font-weight:700}}
h3{{font-size:16px;line-height:1.4;font-weight:700}}
p{{margin:0}}
.small{{font-size:13px;line-height:1.5;color:var(--ink-2)}}
.num{{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}}

/* The field: finding, figures and the sheet of graph paper. */
.band{{background:var(--field);color:var(--field-ink);padding:56px 0 64px;overflow:hidden}}
.lede{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,520px);gap:40px 64px;
align-items:start;grid-template-areas:"text sheet" "figs sheet"}}
.lede .text{{grid-area:text;min-width:0}}
.lede .figs{{grid-area:figs;min-width:0;align-self:end}}
.lede .sheet{{grid-area:sheet;min-width:0}}
.meta{{font-size:13px;color:var(--field-ink-2);overflow-wrap:anywhere}}
.meta .mono{{font-size:13px}}
h1{{font-size:52px;line-height:1.05;letter-spacing:-.02em;font-weight:800;margin:12px 0 20px;
max-width:16ch;text-wrap:balance}}
h1 .hero{{color:var(--ochre-text);white-space:nowrap}}
.context{{max-width:56ch}}
.figs{{display:grid;grid-template-columns:1fr 1fr;gap:0 32px;margin:0;padding:0}}
.figs div{{display:flex;flex-direction:column-reverse;justify-content:flex-end;padding:16px 0 20px;
border-top:1px solid var(--field-rule);min-width:0}}
.figs dd{{margin:0;font-size:52px;line-height:1;font-weight:800;letter-spacing:-.02em}}
.figs dt{{font-size:13px;color:var(--field-ink-2);margin-top:8px}}
figure{{margin:0}}
.sheet svg{{display:block;width:100%;height:auto;font-family:{SANS};
filter:drop-shadow(6px 6px 0 var(--shadow))}}
.sheet figcaption{{margin-top:16px;font-size:13px;color:var(--field-ink-2);max-width:60ch}}
.sheet .bg{{fill:var(--sheet);stroke:var(--gmaj)}}
svg .sheet{{fill:var(--sheet);stroke:var(--gmaj);stroke-width:1}}
.gmin{{stroke:var(--gmin);stroke-width:1}}.gmaj{{stroke:var(--gmaj);stroke-width:1}}
.ax{{stroke:var(--ink);stroke-width:1.5;fill:none}}
.tick{{fill:var(--ink-2)}}.axt{{fill:var(--ink);font-weight:600}}
.diag{{stroke:var(--ink);stroke-width:1.5;stroke-dasharray:6 5;fill:none}}
.diagl{{fill:var(--ink-2)}}
.over{{fill:var(--over-tint)}}
.hatch{{stroke:var(--ochre);stroke-opacity:.22;stroke-width:1}}
.overl{{fill:var(--ochre-text);font-weight:700}}.underl{{fill:var(--under);font-weight:700}}
.curve{{stroke:var(--ochre);stroke-width:2.5;fill:none;stroke-linejoin:round}}
.ci{{stroke:var(--ochre);stroke-width:2}}
.bin{{fill:var(--ochre);stroke:var(--sheet);stroke-width:2}}
.binl{{fill:var(--ink);font-weight:600;paint-order:stroke;stroke:var(--sheet);stroke-width:4px;
stroke-linejoin:round}}
.binl2{{fill:var(--ink-2)}}
.pm{{fill:var(--ink);stroke:var(--sheet);stroke-width:1.5}}
.pml{{fill:var(--ink);paint-order:stroke;stroke:var(--sheet);stroke-width:4px;stroke-linejoin:round}}
.lead{{stroke:var(--ink);stroke-width:1;fill:none}}

/* Details on white. */
main section{{padding:72px 0 0}}
.lead-in{{max-width:70ch;margin-top:8px;color:var(--ink-2)}}
.advice{{list-style:none;margin:24px 0 0;padding:0;display:grid;gap:0 48px;
grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr))}}
.advice li{{padding:16px 0 20px;border-top:1px solid var(--rule);min-width:0}}
.advice h3{{max-width:40ch}}
.advice p{{margin-top:4px;color:var(--ink-2);max-width:62ch}}

.ladder{{list-style:none;margin:32px 0 0;padding:0}}
.ladder li{{display:grid;grid-template-columns:minmax(0,200px) minmax(0,1fr) 128px;gap:0 24px;
align-items:center;padding:12px 0;border-top:1px solid var(--rule)}}
.ladder li:last-child{{border-bottom:1px solid var(--rule)}}
.ladder .who{{min-width:0;overflow-wrap:anywhere;line-height:1.3}}
.ladder .who small{{display:block;font-size:13px;color:var(--ink-2)}}
.ladder .all .who{{font-weight:700}}
.ladder .all .who small{{font-weight:400}}
.ladder .val{{text-align:right;white-space:nowrap}}
.ladder .val b{{font-weight:700}}
.track{{position:relative;height:28px;background:var(--track)}}
.track::before{{content:"";position:absolute;left:50%;top:-6px;bottom:-6px;border-left:1.5px solid
var(--ink)}}
.track i{{position:absolute;top:9px;height:10px;background:var(--ochre)}}
.track i.under{{background:var(--under)}}
.track b{{position:absolute;top:5px;width:18px;height:18px;margin-left:-9px;border-radius:50%;
background:var(--ochre);border:2px solid var(--paper)}}
.track b.under{{background:var(--under)}}
.scale{{display:grid;grid-template-columns:minmax(0,200px) minmax(0,1fr) 128px;gap:0 24px;
margin-top:24px;font-size:13px;color:var(--ink-2)}}
.scale .axis{{position:relative;height:20px}}
.scale .axis span{{position:absolute;top:0;transform:translateX(-50%);white-space:nowrap}}
.scale .axis span:first-child{{transform:none}}.scale .axis span:last-child{{transform:translateX(-100%)}}
.scale .axis span:nth-child(3){{color:var(--ink)}}

.scroll{{overflow-x:auto;margin-top:24px}}
table{{border-collapse:collapse;width:100%;font-size:13px;line-height:1.45}}
th,td{{text-align:left;padding:10px 12px 10px 0;border-bottom:1px solid var(--rule);
vertical-align:top}}
th{{font-weight:600;color:var(--ink-2);border-bottom-color:var(--ink)}}
td.name{{font-size:16px;font-weight:600;min-width:120px}}
td.name small{{display:block;font-size:13px;font-weight:400;color:var(--ink-2)}}
td.init{{min-width:180px}}
.v-over{{color:var(--ochre-text);font-weight:600}}.v-under{{color:var(--under);font-weight:600}}
.v-ok{{font-weight:600}}.v-few{{color:var(--ink-2)}}
td.miss{{min-width:180px}}
.meter{{display:inline-block;width:80px;height:8px;background:var(--track);vertical-align:middle;
margin-left:12px;position:relative}}
.meter i{{position:absolute;left:0;top:0;bottom:0;background:var(--ochre)}}
.meter::after{{content:"";position:absolute;left:40px;top:-3px;bottom:-3px;border-left:1px solid var(--ink)}}
.method{{margin:24px 0 0;display:grid;grid-template-columns:minmax(0,220px) minmax(0,1fr);
gap:0 32px;max-width:960px}}
.method dt,.method dd{{padding:12px 0;border-top:1px solid var(--rule);margin:0}}
.method dt{{font-weight:600}}
.method dd{{color:var(--ink-2);max-width:70ch}}
.snippet{{display:block;margin-top:16px;padding:12px 16px;background:var(--panel);
border:1px solid var(--rule);overflow-x:auto;white-space:pre;font-size:13px}}
.warn{{margin-top:16px;padding-left:20px;color:var(--ink-2);font-size:13px}}
.commentary{{max-width:70ch;margin-top:16px;white-space:pre-wrap}}
footer{{margin-top:96px;padding:24px 0 48px;border-top:1px solid var(--rule)}}
.lockup{{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;align-items:baseline}}
.lockup b{{font-weight:700}}
.lockup a{{color:var(--ink-2)}}
footer .small{{margin-top:8px;max-width:70ch}}

@media (max-width:1000px){{
.lede{{grid-template-columns:minmax(0,1fr);grid-template-areas:"text" "sheet" "figs"}}
.lede .sheet{{max-width:560px}}
}}
@media (max-width:640px){{
.band{{padding:32px 0 40px}}
h1{{font-size:40px}}
.figs dd{{font-size:40px}}
.figs{{gap:0 24px}}
.ladder li,.scale{{grid-template-columns:minmax(0,1fr) 104px;grid-template-areas:"who val"
"track track";row-gap:8px}}
.ladder .who{{grid-area:who}}.ladder .val{{grid-area:val}}.ladder .track{{grid-area:track}}
.scale>span:first-child,.scale>span:last-child{{display:none}}
.scale .axis{{grid-column:1/-1}}
.method{{grid-template-columns:minmax(0,1fr)}}
.method dd{{border-top:0;padding-top:0}}
main section{{padding-top:56px}}
}}
@media (prefers-reduced-motion:reduce){{*{{scroll-behavior:auto}}}}
"""


def _title_html(report: Report) -> str:
    title, hero = report.title, report.hero
    if hero and hero in title:
        i = title.index(hero)
        return (e(title[:i]) + f'<span class="hero">{e(hero)}</span>'
                + e(title[i + len(hero):]))
    return e(title)


def _meta(report: Report) -> str:
    srcs = " and ".join(f'<span class="mono">{e(s)}</span>' for s in report.dataset.sources)
    kind = "RICE" if report.dataset.method == "rice" else "ICE"
    name = report.settings.get("name")
    who = f"{e(name)}: " if name else ""
    return f"{who}{kind} calibration of {srcs}"


def _figures(report: Report) -> str:
    return '<dl class="figs">' + "".join(
        f"<div><dt>{e(label)}</dt><dd>{e(value)}</dd></div>"
        for value, label in figures(report)) + "</dl>"


def _sheet(report: Report) -> str:
    x, y, w, h = sheet_bounds(MARGIN[3], MARGIN[0], PLOT, MARGIN)
    svg = reliability(report, MARGIN[3], MARGIN[0], PLOT, font=FONT, margin=MARGIN, key=True)
    g = report.overall
    bins = [b for b in report.bins if b.n]
    worst = max(bins, key=lambda b: b.mean_confidence - b.hit_rate) if bins else None
    if worst is not None and worst.mean_confidence - worst.hit_rate > 0.1:
        cap = (f"Forecasts made at {worst.label} confidence delivered {worst.hits} times out of "
               f"{worst.n}. Dots under the dashed line said more than happened.")
    else:
        cap = "Dots on the dashed line mean stated confidence matched what happened."
    label = (f"Reliability diagram: {g.n} forecasts. "
             + "; ".join(f"{b.label}: {b.hits} of {b.n} delivered" for b in bins))
    return (f'<figure class="sheet"><svg viewBox="{x:.0f} {y:.0f} {w:.0f} {h:.0f}" '
            f'role="img" aria-label="{e(label)}" font-size="{FONT}">{svg}</svg>'
            f"<figcaption>{e(cap)}</figcaption></figure>")


def _pos(r: float) -> float:
    """Log position of a ratio on the ladder: 1/4x at 0%, 1x at 50%, 4x at 100%."""
    return max(0.0, min(100.0, (math.log2(r) + 2) / 4 * 100))


def _ladder_row(g: Group, cls: str = "") -> str:
    if g.impact_bias is None:
        return ""
    r = g.impact_bias
    p = _pos(r)
    under = r < 1
    left, width = (p, 50 - p) if under else (50, p - 50)
    if 0.95 <= r <= 1.05:
        val = "<b>on target</b>"
    else:
        val = f"<b>{r:.1f}×</b> over" if r > 1 else f"<b>{1 / r:.1f}×</b> under"
    count = plural(g.n, "forecast", "forecasts")
    if g.verdict == "too few forecasts":
        count += ", too few to judge"
    team = f"<small>{e(g.team)} · {count}</small>" if g.team else f"<small>{count}</small>"
    u = ' class="under"' if under else ""
    return (f'<li class="{cls}"><span class="who">{e(g.name)}{team}</span>'
            f'<span class="track" aria-hidden="true"><i{u} style="left:{left:.1f}%;'
            f'width:{width:.1f}%"></i><b{u} style="left:{p:.1f}%"></b></span>'
            f'<span class="val">{val}</span></li>')


def _ladder(report: Report) -> str:
    rows = [_ladder_row(report.overall, "all")]
    pms = sorted(report.by_pm, key=lambda g: (-(g.impact_bias or 0), g.name))
    rows += [_ladder_row(g) for g in pms]
    return ('<div class="scale" aria-hidden="true"><span></span><span class="axis">'
            '<span style="left:0">4× under</span><span style="left:25%">2×</span>'
            '<span style="left:50%">estimate = outcome</span><span style="left:75%">2×</span>'
            '<span style="left:100%">4× over</span></span><span></span></div>'
            '<ul class="ladder">' + "".join(rows) + "</ul>")


_VCLASS = {"overconfident": "v-over", "underconfident": "v-under", "well calibrated": "v-ok",
           "too few forecasts": "v-few"}


def _group_table(groups: list[Group], show_team: bool) -> str:
    rows = []
    for g in groups:
        team = f"<small>{e(g.team)}</small>" if show_team and g.team else ""
        rows.append(
            f'<tr><td class="name">{e(g.name)}{team}</td><td class="num">{g.n}</td>'
            f'<td class="num">{pct(g.mean_confidence)}</td><td class="num">{pct(g.hit_rate)}</td>'
            f'<td class="num">{points(g.overconfidence)}</td><td class="num">{brier(g.brier)}</td>'
            f'<td class="num">{ratio(g.impact_bias)}</td><td class="num">{ratio(g.reach_bias)}</td>'
            f'<td class="num">{ratio(g.effort_overrun)}</td>'
            f'<td class="{_VCLASS.get(g.verdict, "")}">{e(g.verdict)}</td></tr>')
    return ('<div class="scroll"><table><thead><tr><th>Name</th><th class="num">Forecasts</th>'
            '<th class="num">Said</th><th class="num">Delivered</th><th class="num">Gap</th>'
            '<th class="num">Brier</th><th class="num">Impact</th><th class="num">Reach</th>'
            '<th class="num">Effort</th><th>Verdict</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


def _bins_table(report: Report) -> str:
    rows = []
    for b in report.bins:
        if not b.n:
            continue
        rows.append(
            f'<tr><td>{e(b.label)}</td><td class="num">{b.n}</td>'
            f'<td class="num">{pct(b.mean_confidence)}</td><td class="num">{b.hits}</td>'
            f'<td class="num">{pct(b.hit_rate)}</td>'
            f'<td class="num">{points(b.mean_confidence - b.hit_rate)}</td>'
            f'<td class="num">{pct(b.ci_low)} to {pct(b.ci_high)}</td></tr>')
    return ('<div class="scroll"><table><thead><tr><th>Confidence</th>'
            '<th class="num">Forecasts</th><th class="num">Said</th><th class="num">Delivered</th>'
            '<th class="num">Share</th><th class="num">Gap (points)</th>'
            '<th class="num">95% interval</th></tr></thead><tbody>' + "".join(rows)
            + "</tbody></table></div>")


def _fmt(v: float | None) -> str:
    if v is None:
        return "–"
    return f"{v:,.0f}" if v >= 100 else f"{v:g}"


def _misses(report: Report) -> str:
    rice = report.dataset.method == "rice"
    rows = []
    for f in report.misses:
        vr = f.value_ratio or 0.0
        share = round(vr * 100)
        width = min(80, round(min(vr, 2) * 40))
        promised = f"{_fmt(f.reach)} × {_fmt(f.impact)}" if rice else _fmt(f.impact)
        got = f"{_fmt(f.actual_reach)} × {_fmt(f.actual_impact)}" if rice else \
            _fmt(f.actual_impact)
        note = f"<small class=\"small\" style=\"display:block\">{e(f.notes)}</small>" \
            if f.notes else ""
        rows.append(
            f'<tr><td class="mono">{e(f.id)}</td><td class="miss">{e(f.name)}{note}</td>'
            f"<td>{e(f.pm)}</td><td class=\"num\">{pct(f.confidence)}</td>"
            f'<td class="num">{promised}</td><td class="num">{got}</td>'
            f'<td class="num">{share}%<span class="meter" aria-hidden="true"><i style="width:{width}px"></i></span></td></tr>')
    what = "Reach × impact" if rice else "Impact"
    return ('<div class="scroll"><table><thead><tr><th>Id</th><th>Initiative</th><th>PM</th>'
            f'<th class="num">Confidence</th><th class="num">Promised ({what.lower()})</th>'
            '<th class="num">Delivered</th><th class="num">Delivered / promised</th></tr>'
            "</thead><tbody>" + "".join(rows) + "</tbody></table></div>")


def _method(report: Report) -> str:
    s = report.settings
    tol = round(s["tolerance"] * 100)
    rice = report.dataset.method == "rice"
    hit = (f"Delivered reach × impact reached {tol}% of the estimate" if rice
           else f"Delivered impact reached {tol}% of the estimate")
    items = [
        ("Hit", f"{hit}, or the outcomes file says hit = yes."),
        ("Brier score", "The average of (confidence − outcome)², where outcome is 1 for a hit "
         "and 0 for a miss. 0 is perfect; always saying 50% scores 0.25."),
        ("Reliability bins", "Forecasts grouped in 10-point confidence bands. Each dot is the "
         "band's average confidence against the share that hit, with a Wilson 95% interval."),
        ("Impact bias", f"Geometric mean of estimated ÷ actual impact. Values below "
         f"{s['floor']:g} count as {s['floor']:g} so a zero outcome stays finite."),
        ("Score inflation", "Geometric mean of (reach × impact ÷ effort) estimated against "
         "actual: how much higher the scores were than the outcomes justify."),
        ("Decomposition", f"Reliability {report.reliability:.3f}, resolution "
         f"{report.resolution:.3f}, uncertainty {report.uncertainty:.3f}"
         + (f", Brier skill {report.skill:.2f} against always forecasting the base rate."
            if report.skill is not None else ".")),
        ("Verdict", f"Overconfident when average confidence beats the hit rate by more than 10 "
         f"points; PMs with fewer than {s['min_forecasts']} resolved forecasts are not judged."),
    ]
    return '<dl class="method">' + "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>"
                                           for k, v in items) + "</dl>"


@enhance_report
def render_html(report: Report) -> str:
    g = report.overall
    advice = "".join(f"<li><h3>{e(h)}</h3><p>{e(t)}</p></li>" for h, t in report.advice)
    pending = (f" {plural(report.pending, 'forecast is', 'forecasts are')} still waiting for an "
               "outcome and not counted." if report.pending else "")
    llm = ""
    if report.llm_note:
        llm = (f'<section aria-labelledby="llm"><h2 id="llm">Commentary</h2>'
               f'<p class="lead-in">{e(report.llm_note)}</p>'
               f'<p class="commentary">{e(report.llm_commentary)}</p></section>')
    warnings = ""
    if report.dataset.warnings:
        warnings = ('<section aria-labelledby="warn"><h2 id="warn">Rows that were skipped</h2>'
                    '<ul class="warn">' + "".join(f"<li>{e(w)}</li>"
                                                  for w in report.dataset.warnings)
                    + "</ul></section>")
    pm_section = ""
    if report.by_pm:
        pm_section = f"""<section aria-labelledby="impact">
<h2 id="impact">Impact estimates against outcomes</h2>
<p class="lead-in">How far each PM's impact scores sat from what shipped, as a geometric mean.
Bars to the right overestimated; bars to the left underestimated.</p>
{_ladder(report)}
</section>
<section aria-labelledby="pms">
<h2 id="pms">Calibration by PM</h2>
<p class="lead-in">Said is average stated confidence, delivered is the share that hit, and the
gap is the difference in points. The point is better forecasts next quarter, not a league
table.</p>
{_group_table(report.by_pm, True)}
</section>"""
    team_section = ""
    if len(report.by_team) > 1:
        team_section = f"""<section aria-labelledby="teams">
<h2 id="teams">Calibration by team</h2>
{_group_table(report.by_team, False)}
</section>"""
    misses = ""
    if report.misses:
        misses = f"""<section aria-labelledby="misses">
<h2 id="misses">The biggest misses</h2>
<p class="lead-in">Initiatives whose delivered value was furthest from the promise, in either
direction. The tick on each bar marks the promise. Worth a short retro each.</p>
{_misses(report)}
</section>"""
    bins = ""
    if g.n:
        bins = f"""<section aria-labelledby="bins">
<h2 id="bins">Said against happened</h2>
<p class="lead-in">The numbers behind the diagram.</p>
{_bins_table(report)}
</section>"""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta name="color-scheme" content="light dark">
<title>{e(report.title)}: rice-calibrate</title>
<style>{_css()}</style>
</head>
<body>
<a class="skip" href="#change">Skip to what to change</a>
<header class="band">
<div class="wrap lede">
<div class="text">
<p class="meta">{_meta(report)}</p>
<h1>{_title_html(report)}</h1>
<p class="context">{e(report.context)}{e(pending)}</p>
</div>
{_figures(report)}
{_sheet(report) if g.n else ""}
</div>
</header>
<main class="wrap">
<section aria-labelledby="change">
<h2 id="change">What to change</h2>
<ul class="advice">{advice}</ul>
</section>
{pm_section}
{bins}
{team_section}
{misses}
{llm}
<section aria-labelledby="how">
<h2 id="how">How the numbers are computed</h2>
<p class="lead-in">Plain arithmetic on your two CSVs. Same files, same numbers, every run.</p>
{_method(report)}
</section>
<section aria-labelledby="badge">
<h2 id="badge">Badge</h2>
<p class="lead-in">Put it on the roadmap page so the next planning round starts from the track
record.</p>
<code class="snippet">{e(badge_markdown(report))}</code>
<p class="small" style="margin-top:8px;overflow-wrap:anywhere">Image URL:
<span class="mono">{e(badge_url(report))}</span></p>
</section>
{warnings}
</main>
<footer class="wrap">
<p class="lockup"><b>{TOOL}</b><span>Part of the PM tools family</span>
<a href="https://{REPO}">{REPO}</a></p>
<p class="small">Generated locally by rice-calibrate {e(__version__)}. This file has no
JavaScript and loads nothing from the network.</p>
</footer>
</body>
</html>
"""
