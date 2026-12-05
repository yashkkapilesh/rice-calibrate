"""Shared design tokens, fonts, text fitting and number formatting for every renderer."""

from __future__ import annotations

import base64
from functools import lru_cache
from importlib import resources

from ..models import Group, Report

TOOL = "rice-calibrate"
REPO = "github.com/yashkkapilesh/rice-calibrate"

# Signature: ochre ink on a sheet of graph paper, lying on a warm paper field.
OCHRE = "#B45309"
OCHRE_TEXT = "#9A4507"  # ochre for small text on the field (AA)
FIELD = "#F3E9D6"
SHEET = "#FFFDF8"
GRID_MINOR = "#F3EBDC"
GRID_MAJOR = "#E4D2B0"
INK = "#111111"
INK_2 = "#555555"
FIELD_INK_2 = "#5A4A33"
RULE = "#E4E4E4"
UNDER = "#1F6FA8"  # underconfident marks (cool, so over/under never rely on one hue)

SANS = ('"Schibsted Grotesk", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, '
        'sans-serif')
MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'

# Average advance widths in em, used to fit text without a layout engine.
SANS_EM = {400: 0.50, 500: 0.52, 600: 0.54, 700: 0.55, 800: 0.56, 900: 0.58}
MONO_EM = 0.6


# --------------------------------------------------------------------------- numbers


def pct(p: float | None) -> str:
    return "n/a" if p is None else f"{round(p * 100)}%"


def ratio(r: float | None) -> str:
    return "n/a" if r is None else f"{r:.1f}×"


def signed_ratio(r: float | None, over: str = "over", under: str = "under") -> str:
    """1.7 -> '1.7× over'; 0.8 -> '1.3× under'; 1.0 -> 'on target'."""
    if r is None:
        return "n/a"
    if 0.95 <= r <= 1.05:
        return "on target"
    return f"{r:.1f}× {over}" if r > 1 else f"{1 / r:.1f}× {under}"


def brier(b: float) -> str:
    return f"{b:.2f}"


def points(p: float) -> str:
    v = round(p * 100)
    return f"+{v}" if v > 0 else str(v)


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def figures(report: Report) -> list[tuple[str, str]]:
    """The 4 key figures shown on every surface: (value, sentence-case label)."""
    g = report.overall
    return [
        (pct(g.hit_rate), f"delivered, at {pct(g.mean_confidence)} stated confidence"),
        (brier(g.brier), "Brier score (0 is perfect, 0.25 is a coin flip)"),
        (ratio(g.score_inflation), "RICE score inflation"),
        (f"{report.rank_correlation:.2f}" if report.rank_correlation is not None else "n/a",
         "rank correlation, estimated vs actual"),
    ]


def short_figures(report: Report) -> list[tuple[str, str]]:
    g = report.overall
    return [
        (pct(g.hit_rate), f"delivered at {pct(g.mean_confidence)} confidence"),
        (brier(g.brier), "Brier score"),
        (str(g.n), "shipped forecasts"),
    ]


def verdict_of(g: Group) -> str:
    return g.verdict


# --------------------------------------------------------------------------- text fitting


def truncate(text: str, max_chars: int) -> str:
    """Collapse whitespace and cut to ``max_chars`` with an ellipsis."""
    text = " ".join(str(text).split())
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    if max_chars == 1:
        return "…"
    return text[: max_chars - 1].rstrip() + "…"


def text_width(text: str, size: float, weight: int = 400, mono: bool = False) -> float:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return len(text) * size * em


def chars_for(width: float, size: float, weight: int = 400, mono: bool = False) -> int:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return max(1, int(width // (size * em)))


def wrap(text: str, max_chars: int, max_lines: int) -> list[str]:
    """Greedy word wrap into at most ``max_lines`` lines; overflow ends in an ellipsis."""
    lines: list[str] = []
    cur = ""
    for word in str(text).split():
        cand = f"{cur} {word}" if cur else word
        if len(cand) <= max_chars:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = word if len(word) <= max_chars else truncate(word, max_chars)
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = [*lines[: max_lines - 1], truncate(" ".join(lines[max_lines - 1:]), max_chars)]
    return lines or [""]


def fit_headline(text: str, width: float, sizes: tuple[int, ...], max_lines: int,
                 weight: int = 800) -> tuple[int, list[str]]:
    """Largest size at which ``text`` fits in ``max_lines`` lines of ``width`` px; else the
    smallest size with the last line ellipsized."""
    for size in sizes:
        n = chars_for(width, size, weight)
        lines = wrap(text, n, max_lines + 1)
        if len(lines) <= max_lines and not lines[-1].endswith("…"):
            return size, lines
    size = sizes[-1]
    return size, wrap(text, chars_for(width, size, weight), max_lines)


def fit_size(text: str, width: float, start: int, minimum: int, weight: int = 900) -> int:
    """Largest font size from ``start`` down to ``minimum`` at which one line fits."""
    size = start
    while size > minimum and text_width(text, size, weight) > width:
        size -= 2
    return size


# --------------------------------------------------------------------------- fonts


@lru_cache(maxsize=4)
def _font_b64(name: str) -> str:
    data = resources.files("rice_calibrate").joinpath("assets", "fonts", name).read_bytes()
    return base64.b64encode(data).decode("ascii")


def font_face_css(mono: bool = True) -> str:
    """``@font-face`` rules with the bundled OFL fonts embedded as data URIs."""
    css = ("@font-face{font-family:\"Schibsted Grotesk\";font-style:normal;"
           "font-weight:400 900;font-display:swap;src:url(data:font/woff2;base64,"
           f"{_font_b64('schibsted-grotesk.woff2')}) format(\"woff2\")}}")
    if mono:
        css += ("@font-face{font-family:\"JetBrains Mono\";font-style:normal;"
                "font-weight:400 700;font-display:swap;src:url(data:font/woff2;base64,"
                f"{_font_b64('jetbrains-mono.woff2')}) format(\"woff2\")}}")
    return css
