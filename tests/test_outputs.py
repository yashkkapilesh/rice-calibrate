import json
import re

from rice_calibrate.badge import badge_url, color_for, message
from rice_calibrate.report import render
from rice_calibrate.report.card import render_svg
from rice_calibrate.report.common import fit_headline, truncate, wrap
from rice_calibrate.report.html import render_html
from rice_calibrate.report.text import render_text

from helpers import ROOT, example_report, fc, report_of

EVIL = '<script>alert(1)</script>"&|x'


def evil_report():
    items = [fc(str(i), 0.9, actual=0.25, pm=EVIL, team=EVIL, name=EVIL) for i in range(4)]
    return report_of(items, name=EVIL)


def test_html_is_self_contained_and_strict():
    html = render_html(example_report())
    assert "default-src 'none'" in html and "font-src data:" in html
    assert "<script" not in html
    assert not re.search(r"(src|href)=\"(https?:)?//(?!github\.com)", html)
    assert "@font-face" in html and "data:font/woff2;base64," in html
    assert "Your team overestimates impact by <span class=\"hero\">1.7×</span>" in html
    assert "prefers-color-scheme:dark" in html and "data-theme=dark" in html


def test_html_svg_and_markdown_escape_input():
    r = evil_report()
    for out in (render_html(r), render_svg(r)):
        assert "<script>alert" not in out
        assert "&lt;script&gt;" in out
    md = render(r, "md")
    assert "<script>" not in md
    assert "&lt;script>alert(1)&lt;/script>\"&\\|x |" in md  # pipes cannot break the table


def test_svg_card_frame_and_fitting():
    svg = render_svg(example_report())
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" '
                          'viewBox="0 0 1200 630"')
    assert '<rect width="1200" height="630"' in svg
    assert "github.com/yashkkapilesh/rice-calibrate" in svg
    long = report_of([fc(str(i), 0.9, impact=3, actual=1) for i in range(3)],
                     name="The extremely long named platform and infrastructure group")
    out = render_svg(long)
    assert "…" in out  # truncated rather than overflowing


def test_text_fitting_helpers():
    assert truncate("a  b   c", 10) == "a b c"
    assert truncate("abcdefghij", 5) == "abcd…"
    assert wrap("one two three four five", 9, 2) == ["one two", "three fo…"]
    size, lines = fit_headline("Your team overestimates impact", 540, (56, 52, 48), 2)
    assert size == 48 and lines == ["Your team", "overestimates impact"]


def test_terminal_fits_80_columns_and_respects_color():
    r = example_report()
    plain = render_text(r)
    assert max(len(line) for line in plain.splitlines()) <= 80
    assert "\033[" not in plain
    colored = render_text(r, color=True)
    assert "\033[1;38;5;130m1.7×" in colored
    assert plain.splitlines()[2] == "Your team overestimates impact by 1.7×"


def test_json_shape():
    data = json.loads(render(example_report(), "json"))
    assert data["finding"] == "Your team overestimates impact by 1.7×"
    assert data["overall"]["forecasts"] == 47
    assert {b["label"] for b in data["bins"]} == {"50–59%", "80–89%", "90–100%"}
    assert data["badge"]["url"].startswith("https://img.shields.io/badge/")
    assert len(data["forecasts"]) == 51 and data["pending_forecasts"] == 4


def test_badge():
    r = example_report()
    assert message(r) == "impact 1.7x over · Brier 0.52"
    assert color_for(r) == "red"
    assert badge_url(r).endswith("-red")
    good = report_of([fc("1", 0.5), fc("2", 0.5, a_reach=10)])
    assert message(good) == "impact on target · Brier 0.25"
    assert color_for(report_of([fc("1", 0.9), fc("2", 0.9)])) == "brightgreen"


def test_markdown_tables():
    md = render(example_report(), "md")
    assert md.startswith("# Your team overestimates impact by 1.7×")
    assert "| Marcus | 10 | 90% | 0% | 0.82 | 3.1× |" in md
    assert "## What to change" in md


def test_examples_are_up_to_date():
    r = example_report()
    out = ROOT / "examples" / "output"
    for fmt, ext in (("html", "html"), ("md", "md"), ("json", "json"), ("svg", "svg"),
                     ("text", "txt")):
        assert (out / f"calibration.{ext}").read_text(encoding="utf-8") == render(r, fmt), ext


def test_demo_matches_examples():
    for name in ("estimates.csv", "outcomes.csv"):
        demo = ROOT / "src" / "rice_calibrate" / "demo" / name
        assert demo.read_bytes() == (ROOT / "examples" / name).read_bytes()
