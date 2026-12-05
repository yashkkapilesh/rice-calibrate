"""Command-line interface: ``rice-calibrate estimates.csv outcomes.csv``."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .badge import badge_markdown
from .engine import Options, analyze
from .load import InputError, anonymize, load
from .models import Report
from .report import FORMATS, render

DEMO_DIR = Path(__file__).parent / "demo"

EPILOG = """examples:
  rice-calibrate --demo                                 keyless demo on the bundled example
  rice-calibrate estimates.csv outcomes.csv             calibration in the terminal
  rice-calibrate estimates.csv outcomes.csv -f html -o calibration.html
  rice-calibrate estimates.csv outcomes.csv --out-dir calibration
  rice-calibrate combined.csv --max-brier 0.25          one file with estimates and actuals
  rice-calibrate --viewer viewer.html                   write the offline web viewer

exit codes: 0 ok, 1 gate failed (--max-brier / --max-impact-bias), 2 usage or input error
"""


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="rice-calibrate",
        description="A forecasting score for PMs: compare past RICE/ICE estimates with what "
                    "actually happened. Brier score, reliability bins, impact and reach bias, "
                    "effort overrun, per PM and per team. Deterministic, local, stdlib-only.",
        epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("estimates", nargs="?", help="CSV of estimates (id, pm, team, reach, "
                   "impact, confidence, effort); may also hold actual_* columns")
    p.add_argument("outcomes", nargs="?", help="CSV of outcomes (id, actual_reach, "
                   "actual_impact, actual_effort and/or hit)")
    p.add_argument("-f", "--format", choices=FORMATS, default="text", help="stdout format")
    p.add_argument("-o", "--output", metavar="FILE", help="write the --format output to FILE")
    p.add_argument("--out-dir", metavar="DIR",
                   help="write HTML, Markdown, JSON, SVG card and badge into DIR")
    p.add_argument("--name", default="", help="who the finding is about, e.g. 'Growth team'")
    p.add_argument("--method", choices=("auto", "rice", "ice"), default="auto",
                   help="scoring model (auto: RICE if there is a reach column)")
    p.add_argument("--tolerance", type=float, default=0.8, metavar="F",
                   help="a hit delivers at least F of the promised value (default 0.8)")
    p.add_argument("--floor", type=float, metavar="X",
                   help="impact values below X count as X in ratios (default 0.25 RICE, 1 ICE)")
    p.add_argument("--min-forecasts", type=int, default=3, metavar="N",
                   help="judge a PM only with N or more resolved forecasts (default 3)")
    p.add_argument("--confidence-scale", choices=("auto", "unit", "percent", "ten"),
                   default="auto", help="how confidence is written (default: detect per column)")
    p.add_argument("--anonymize", action="store_true",
                   help="replace PM names with PM A, PM B... in every output")
    p.add_argument("--max-brier", type=float, metavar="X",
                   help="exit 1 if the overall Brier score is above X")
    p.add_argument("--max-impact-bias", type=float, metavar="X",
                   help="exit 1 if impact is over- or underestimated by more than X times")
    p.add_argument("--summary", metavar="FILE",
                   help="append the Markdown report to FILE (e.g. $GITHUB_STEP_SUMMARY)")
    p.add_argument("--viewer", metavar="FILE",
                   help="write the self-contained offline web viewer to FILE")
    p.add_argument("--llm", action="store_true",
                   help="optional BYOK coaching commentary (sends aggregate numbers only)")
    p.add_argument("--llm-names", action="store_true",
                   help="include real PM names in the --llm payload (default: PM A, PM B...)")
    p.add_argument("--provider", choices=("auto", "anthropic", "openai", "ollama"),
                   default="auto", help="LLM provider (default: from env vars)")
    p.add_argument("--model", help="LLM model name (or env RICE_CALIBRATE_MODEL)")
    p.add_argument("--demo", action="store_true",
                   help="run on the bundled example (no key, no network)")
    p.add_argument("--no-color", action="store_true", help="disable ANSI colours")
    p.add_argument("-q", "--quiet", action="store_true", help="only print errors and gate result")
    p.add_argument("--version", action="version", version=f"rice-calibrate {__version__}")
    return p


def _write(path: str | Path, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def write_out_dir(report: Report, out_dir: str, stem: str = "calibration") -> None:
    root = Path(out_dir)
    for fmt, ext in (("html", "html"), ("md", "md"), ("json", "json"), ("svg", "svg"),
                     ("text", "txt")):
        _write(root / f"{stem}.{ext}", render(report, fmt))
    _write(root / f"{stem}.badge.md", badge_markdown(report) + "\n")


def gate(report: Report, args: argparse.Namespace) -> list[str]:
    g = report.overall
    out = []
    if args.max_brier is not None and g.n and g.brier > args.max_brier:
        out.append(f"Brier score {g.brier:.3f} > {args.max_brier:g}")
    if args.max_impact_bias is not None and g.impact_bias is not None:
        off = max(g.impact_bias, 1 / g.impact_bias)
        if off > args.max_impact_bias:
            out.append(f"impact bias {off:.2f}x > {args.max_impact_bias:g}x")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.viewer:
        from .viewer import build_viewer

        _write(args.viewer, build_viewer())
        if not args.quiet:
            print(f"rice-calibrate: wrote the offline viewer to {args.viewer}", file=sys.stderr)
        if not (args.estimates or args.demo):
            return 0
    if args.demo:
        args.estimates = str(DEMO_DIR / "estimates.csv")
        args.outcomes = str(DEMO_DIR / "outcomes.csv")
    if not args.estimates:
        parser.print_usage(sys.stderr)
        print("rice-calibrate: error: give an estimates CSV or try `rice-calibrate --demo`",
              file=sys.stderr)
        return 2
    if not 0 < args.tolerance <= 1.5:
        print("rice-calibrate: error: --tolerance must be between 0 and 1.5", file=sys.stderr)
        return 2
    if args.floor is not None and args.floor <= 0:
        print("rice-calibrate: error: --floor must be positive", file=sys.stderr)
        return 2
    try:
        data = load(args.estimates, args.outcomes, args.method, args.confidence_scale)
    except (InputError, OSError) as exc:
        print(f"rice-calibrate: error: {exc}", file=sys.stderr)
        return 2
    if args.anonymize:
        anonymize(data)
    report = analyze(data, Options(tolerance=args.tolerance, floor=args.floor,
                                   min_forecasts=max(1, args.min_forecasts),
                                   name=" ".join(args.name.split())[:60]))
    if args.llm:
        from .llm import LLMError, apply_llm

        try:
            apply_llm(report, args.provider, args.model, names=args.llm_names,
                      notify=(lambda _m: None) if args.quiet else None)
        except LLMError as exc:
            print(f"rice-calibrate: error: {exc}", file=sys.stderr)
            return 2

    color = (not args.no_color and not os.environ.get("NO_COLOR") and sys.stdout.isatty()
             and not args.output)
    output = render(report, args.format, color=color)
    if args.output:
        _write(args.output, output)
    elif not args.quiet:
        sys.stdout.write(output)
    if args.out_dir:
        write_out_dir(report, args.out_dir)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as fh:
            fh.write(render(report, "md"))
    failures = gate(report, args)
    for msg in failures:
        print(f"rice-calibrate: gate failed: {msg}", file=sys.stderr)
    return 1 if failures else 0
