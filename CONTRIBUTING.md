# Contributing to rice-calibrate

Thanks for helping PMs check their own forecasts. Contributions of every size are welcome: a
column alias your tool exports, a new metric, a fix to the viewer, or a bug report with three
made-up rows that reproduce it.

## Dev setup

```bash
git clone https://github.com/yashkkapilesh/rice-calibrate && cd rice-calibrate
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
rice-calibrate --demo
```

Runtime code must stay **standard library only** (Python 3.10+). `pytest` and `ruff` are
dev-only. Node 20+ is optional; with it installed, a test checks that the viewer's JavaScript
engine gives the same numbers as the Python engine.

## Run the checks

```bash
ruff check .
python -m pytest -q
# if your change affects output, regenerate the committed examples and the viewer:
cd examples && rice-calibrate estimates.csv outcomes.csv -q --out-dir output && cd ..
rice-calibrate --viewer web/index.html
```

If the HTML or card changes, refresh `docs/report.png` and `docs/card.png` (1280×800 and
1200×630 at device scale factor 2) with Playwright or any browser. To record a terminal demo,
run `vhs docs/demo.tape` ([vhs](https://github.com/charmbracelet/vhs)).

The bundled demo (`src/rice_calibrate/demo/`) is a copy of `examples/estimates.csv` and
`examples/outcomes.csv`; a test fails if they drift.

## Project layout

| Module | What it does |
|---|---|
| `load.py` | CSV reading, **column aliases** (`ALIASES`), number/confidence/impact parsing, the join |
| `engine.py` | Hit rule, Brier, bins, Wilson intervals, biases, rank correlation, finding, advice |
| `report/diagram.py` | The reliability diagram on graph paper (shared by the HTML report and card) |
| `report/` | Text, Markdown, JSON, HTML report and SVG card |
| `viewer/` | Offline viewer sources: `engine.js` (port of `load.py` + `engine.py`), `app.js`, CSS |
| `llm.py` | Optional BYOK commentary |

## How to add an input format (column alias)

Most exports only need a header spelling. Add it to `ALIASES` in `src/rice_calibrate/load.py`
**and** to the same list in `src/rice_calibrate/viewer/engine.js`, then add a test in
`tests/test_load.py` with a two-row CSV using the new header. Headers are normalised first
(lowercase, anything that is not a letter or digit becomes `_`), so `Est. Reach` is `est_reach`.

## How to add a metric or advice rule

1. Compute it in `engine.py` (pure function, documented in the module docstring).
2. Mirror it in `viewer/engine.js` and extend `tests/test_viewer.py` if it is shown there.
3. Add a test with a hand-checked value in `tests/test_engine.py`.
4. Show it in the renderers, then regenerate the examples.

Advice rules live in `advise()` in `engine.py`: each returns a heading (the finding, in plain
words) and a fix. Keep them kind, specific and about estimates, never about people.

## Style

Small functions, type hints, no new dependencies, sentence case in all user-facing text.
