"""Small builders shared by the tests."""

from __future__ import annotations

from pathlib import Path

from rice_calibrate.engine import Options, analyze
from rice_calibrate.load import load
from rice_calibrate.models import Dataset, Forecast, Report

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"


def fc(fid: str, conf: float, impact: float = 2, actual: float | None = 2, pm: str = "Ana",
       team: str = "Core", reach: float | None = 100, a_reach: float | None = 100,
       effort: float | None = 1, a_effort: float | None = 1, hit: bool | None = None,
       name: str = "") -> Forecast:
    return Forecast(id=fid, name=name or f"Initiative {fid}", pm=pm, team=team, reach=reach,
                    impact=impact, confidence=conf, effort=effort, actual_reach=a_reach,
                    actual_impact=actual, actual_effort=a_effort, hit_override=hit)


def report_of(forecasts: list[Forecast], method: str = "rice", **opts: object) -> Report:
    return analyze(Dataset(forecasts=forecasts, method=method, sources=["t.csv"]),
                   Options(**opts))  # type: ignore[arg-type]


def example_report() -> Report:
    return analyze(load(EXAMPLES / "estimates.csv", EXAMPLES / "outcomes.csv"))


def write(tmp: Path, name: str, text: str) -> Path:
    p = tmp / name
    p.write_text(text, encoding="utf-8")
    return p
