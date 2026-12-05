"""shields.io static badge: 'RICE calibration | impact 1.7x over · Brier 0.52'."""

from __future__ import annotations

from urllib.parse import quote

from .models import Report


def color_for(report: Report) -> str:
    g = report.overall
    if g.n == 0:
        return "lightgrey"
    bias = g.impact_bias or 1.0
    off = max(bias, 1 / bias)
    if g.brier <= 0.15 and off < 1.25:
        return "brightgreen"
    if g.brier <= 0.22 and off < 1.5:
        return "green"
    if g.brier <= 0.30 and off < 2.0:
        return "yellow"
    if g.brier <= 0.40 and off < 3.0:
        return "orange"
    return "red"


def message(report: Report) -> str:
    g = report.overall
    if g.n == 0:
        return "no outcomes yet"
    parts = []
    if g.impact_bias is not None:
        b = g.impact_bias
        if 0.95 <= b <= 1.05:
            parts.append("impact on target")
        else:
            parts.append(f"impact {b:.1f}x over" if b > 1 else f"impact {1 / b:.1f}x under")
    parts.append(f"Brier {g.brier:.2f}")
    return " · ".join(parts)


def _esc(part: str) -> str:
    return quote(part.replace("-", "--").replace("_", "__"), safe="")


def badge_url(report: Report) -> str:
    return (f"https://img.shields.io/badge/{_esc('RICE calibration')}-{_esc(message(report))}-"
            f"{color_for(report)}")


def badge_markdown(report: Report, link: str = "") -> str:
    img = f"![RICE calibration: {message(report)}]({badge_url(report)})"
    return f"[{img}]({link})" if link else img
