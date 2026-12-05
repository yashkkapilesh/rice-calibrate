"""Terminal output: one bold finding, aligned figures, a text reliability table and per-PM rows.

Fits 80 columns. Colour only when asked (``color=True``): the headline number in ochre,
overconfident verdicts in yellow, warnings in red.
"""

from __future__ import annotations

import textwrap

from ..models import Group, Report
from .common import brier, pct, points, ratio, signed_ratio

WIDTH = 80
_OCHRE = "38;5;130"
_VERDICT = {"overconfident": "33", "underconfident": "36", "well calibrated": "32",
            "too few forecasts": "2"}


def _wrap(text: str, width: int = WIDTH, indent: str = "") -> list[str]:
    return textwrap.wrap(" ".join(text.split()), width, initial_indent=indent,
                         subsequent_indent=indent, break_long_words=True,
                         break_on_hyphens=False) or [""]


def _cut(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def render_text(report: Report, color: bool = False) -> str:
    def sgr(code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if color else text

    g = report.overall
    lines = [f"rice-calibrate  {' + '.join(report.dataset.sources)}", ""]
    title = report.title
    if color and report.hero and report.hero in title:
        i = title.index(report.hero)
        head = (sgr("1", title[:i]) + sgr("1;" + _OCHRE, report.hero)
                + sgr("1", title[i + len(report.hero):]))
    else:
        head = sgr("1", title)
    lines.append(head)
    lines.extend(_wrap(report.context))
    lines.append("")

    if g.n:
        rows = [
            ("Shipped forecasts", str(g.n)),
            ("Delivered", f"{pct(g.hit_rate)} ({g.hits} of {g.n})"),
            ("Stated confidence", f"{pct(g.mean_confidence)} on average"),
            ("Brier score", f"{brier(g.brier)}  (0 perfect, 0.25 coin flip)"),
            ("Impact", signed_ratio(g.impact_bias, "overestimated", "underestimated")),
        ]
        if report.dataset.method == "rice":
            rows += [("Reach", signed_ratio(g.reach_bias, "overestimated", "underestimated")),
                     ("Effort", signed_ratio(g.effort_overrun, "overrun", "under estimate"))]
        rows.append(("RICE score inflation", ratio(g.score_inflation)))
        if report.rank_correlation is not None:
            rows.append(("Rank correlation", f"{report.rank_correlation:.2f}  "
                         "(estimated vs actual order)"))
        if report.pending:
            rows.append(("Waiting for outcomes", str(report.pending)))
        lines.extend(f"  {k:<22}{v}" for k, v in rows)

        lines += ["", sgr("1", "Reliability: said vs happened"), ""]
        lines.append(f"  {'Confidence':<12}{'Forecasts':>10}{'Said':>8}{'Happened':>10}  "
                     f"{'Gap':>5}  ")
        for b in report.bins:
            if not b.n:
                continue
            gap = b.mean_confidence - b.hit_rate
            bar_said = round(b.mean_confidence * 20)
            bar_hap = round(b.hit_rate * 20)
            bar = "#" * bar_hap + "." * max(0, bar_said - bar_hap)
            lines.append(f"  {b.label:<12}{b.n:>10}{pct(b.mean_confidence):>8}"
                         f"{pct(b.hit_rate):>10}  {points(gap):>5}  {bar}")
        lines.append("  # delivered  . promised but did not deliver (each mark = 5 points)")

    if report.by_pm:
        lines += ["", sgr("1", "By PM"), ""]
        lines.append(_group_header())
        lines.extend(_group_row(p, sgr) for p in report.by_pm)
    if len(report.by_team) > 1:
        lines += ["", sgr("1", "By team"), ""]
        lines.append(_group_header())
        lines.extend(_group_row(t, sgr) for t in report.by_team)

    if report.misses:
        lines += ["", sgr("1", "Biggest misses (delivered / promised)"), ""]
        for f in report.misses[:5]:
            vr = f.value_ratio or 0
            share = f"{round(vr * 100)}%"
            who = f" ({f.pm})" if f.pm else ""
            lines.append(f"  {f.id:<9}{_cut(f.name + who, 50):<52}{share:>6} "
                         f"at {pct(f.confidence)}")

    if report.advice:
        lines += ["", sgr("1", "What to change"), ""]
        for i, (headline, fix) in enumerate(report.advice, 1):
            lines.extend(_wrap(sgr("1", f"{i}. {headline}."), WIDTH + (8 if color else 0), "  "))
            lines.extend(_wrap(fix, WIDTH, "     "))
    for w in report.dataset.warnings:
        lines.extend(_wrap(sgr("31", "warning: ") + w if color else "warning: " + w))
    if report.llm_note:
        lines.append("")
        lines.extend(_wrap(report.llm_note))
        if report.llm_commentary:
            lines.append("")
            for para in report.llm_commentary.split("\n"):
                lines.extend(_wrap(para, WIDTH, "  ") if para.strip() else [""])
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _group_header() -> str:
    return (f"  {'Name':<13}{'n':>3}{'Said':>6}{'Hit':>6}{'Brier':>7}{'Impact':>9}"
            f"{'Reach':>7}{'Effort':>8}  Verdict")


def _group_row(g: Group, sgr) -> str:  # type: ignore[no-untyped-def]
    verdict = sgr(_VERDICT.get(g.verdict, "0"), g.verdict)
    return (f"  {_cut(g.name, 12):<13}{g.n:>3}{pct(g.mean_confidence):>6}{pct(g.hit_rate):>6}"
            f"{brier(g.brier):>7}{ratio(g.impact_bias):>9}{ratio(g.reach_bias):>7}"
            f"{ratio(g.effort_overrun):>8}  {verdict}")
