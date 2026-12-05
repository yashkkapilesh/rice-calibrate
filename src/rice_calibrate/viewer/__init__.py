"""The offline web viewer: one self-contained HTML file built from the sources in this folder.

``engine.js`` is a port of ``load.py`` and ``engine.py`` (a test checks both give the same
numbers), ``app.js`` draws the page, and the bundled example and fonts are inlined so the file
works from ``file://`` with no network and a strict CSP.
"""

from __future__ import annotations

import json
from importlib import resources

from ..report.common import font_face_css


def _read(*parts: str) -> str:
    return resources.files("rice_calibrate").joinpath(*parts).read_text(encoding="utf-8")


def _script_safe(text: str) -> str:
    return text.replace("</", "<\\/")


def build_viewer() -> str:
    html = _read("viewer", "index.html")
    example = {"estimates": _read("demo", "estimates.csv"),
               "outcomes": _read("demo", "outcomes.csv")}
    parts = {
        "/*FONTS*/": font_face_css(mono=False),
        "/*STYLE*/": _read("viewer", "style.css"),
        "/*EXAMPLE*/": "window.RICE_EXAMPLE = " + _script_safe(json.dumps(example)) + ";",
        "/*ENGINE*/": _script_safe(_read("viewer", "engine.js")),
        "/*APP*/": _script_safe(_read("viewer", "app.js")),
    }
    for marker, content in parts.items():
        html = html.replace(marker, content, 1)
    return html
