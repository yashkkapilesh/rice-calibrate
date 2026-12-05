"""Markdown output (for PR comments, wikis and $GITHUB_STEP_SUMMARY)."""

from __future__ import annotations

from ..badge import badge_markdown
from ..models import Group, Report
from .common import brier, pct, points, ratio, signed_ratio


def _cell(text: object) -> str:
    return str(text).replace("<", "&lt;").replace("|", "\\|").replace("\n", " ")


def _group_table(groups: list[Group]) -> list[str]:
    out = ["| Name | Forecasts | Said | Delivered | Brier | Impact | Reach | Effort | Verdict |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for g in groups:
        out.append(f"| {_cell(g.name)} | {g.n} | {pct(g.mean_confidence)} | {pct(g.hit_rate)} "
                   f"| {brier(g.brier)} | {ratio(g.impact_bias)} | {ratio(g.reach_bias)} "
                   f"| {ratio(g.effort_overrun)} | {g.verdict} |")
    return out


def render_markdown(report: Report) -> str:
    g = report.overall
    lines = [f"# {_cell(report.title)}", "", badge_markdown(report), "", report.context, ""]
    if g.n:
        lines += ["| | |", "|---|---|",
                  f"| Delivered | {pct(g.hit_rate)} ({g.hits} of {g.n}) |",
                  f"| Stated confidence | {pct(g.mean_confidence)} |",
                  f"| Brier score | {brier(g.brier)} (0 is perfect, 0.25 is a coin flip) |",
                  f"| Impact | {signed_ratio(g.impact_bias, 'overestimated', 'underestimated')} |"]
        if report.dataset.method == "rice":
            reach = signed_ratio(g.reach_bias, "overestimated", "underestimated")
            lines += [f"| Reach | {reach} |",
                      f"| Effort | {signed_ratio(g.effort_overrun, 'overrun', 'under estimate')} |"]
        lines.append(f"| RICE score inflation | {ratio(g.score_inflation)} |")
        if report.rank_correlation is not None:
            lines.append(f"| Rank correlation | {report.rank_correlation:.2f} |")
        lines += ["", "## Reliability: said vs happened", "",
                  "| Confidence | Forecasts | Said | Happened | Gap (points) | 95% interval |",
                  "|---|---:|---:|---:|---:|---|"]
        for b in report.bins:
            if b.n:
                lines.append(f"| {b.label} | {b.n} | {pct(b.mean_confidence)} | "
                             f"{pct(b.hit_rate)} | {points(b.mean_confidence - b.hit_rate)} | "
                             f"{pct(b.ci_low)} to {pct(b.ci_high)} |")
    if report.advice:
        lines += ["", "## What to change", ""]
        lines += [f"{i}. **{_cell(h)}.** {_cell(t)}" for i, (h, t) in
                  enumerate(report.advice, 1)]
    if report.by_pm:
        lines += ["", "## By PM", "", *_group_table(report.by_pm)]
    if len(report.by_team) > 1:
        lines += ["", "## By team", "", *_group_table(report.by_team)]
    if report.misses:
        lines += ["", "## Biggest misses", "",
                  "| Id | Initiative | PM | Confidence | Delivered / promised |",
                  "|---|---|---|---:|---:|"]
        for f in report.misses:
            lines.append(f"| {_cell(f.id)} | {_cell(f.name)} | {_cell(f.pm)} | "
                         f"{pct(f.confidence)} | {round((f.value_ratio or 0) * 100)}% |")
    if report.llm_note:
        lines += ["", "## Commentary", "", f"_{report.llm_note}_", ""]
        if report.llm_commentary:
            lines.append(report.llm_commentary)
    if report.dataset.warnings:
        lines += ["", "## Warnings", ""] + [f"- {_cell(w)}" for w in report.dataset.warnings]
    lines += ["", "---", "",
              "Generated locally by [rice-calibrate](https://github.com/yashkkapilesh/"
              "rice-calibrate), part of the PM tools family. Deterministic: same CSVs, "
              "same numbers.", ""]
    return "\n".join(lines)
