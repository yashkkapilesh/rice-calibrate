"""JSON output: every number the report shows, rounded to 4 decimals."""

from __future__ import annotations

import json
from typing import Any

from .. import __version__
from ..badge import badge_markdown, badge_url
from ..models import Bin, Forecast, Group, Report


def _r(v: float | None) -> float | None:
    return None if v is None else round(v, 4)


def group_dict(g: Group) -> dict[str, Any]:
    return {
        "name": g.name, "team": g.team, "forecasts": g.n, "hits": g.hits,
        "mean_confidence": _r(g.mean_confidence), "hit_rate": _r(g.hit_rate),
        "brier": _r(g.brier), "overconfidence": _r(g.overconfidence),
        "impact_bias": _r(g.impact_bias), "reach_bias": _r(g.reach_bias),
        "effort_overrun": _r(g.effort_overrun), "score_inflation": _r(g.score_inflation),
        "verdict": g.verdict,
    }


def bin_dict(b: Bin) -> dict[str, Any]:
    return {"label": b.label, "lo": b.lo, "hi": b.hi, "forecasts": b.n, "hits": b.hits,
            "mean_confidence": _r(b.mean_confidence), "hit_rate": _r(b.hit_rate),
            "ci95": [_r(b.ci_low), _r(b.ci_high)]}


def forecast_dict(f: Forecast) -> dict[str, Any]:
    return {"id": f.id, "initiative": f.name, "pm": f.pm, "team": f.team, "period": f.period,
            "estimated": {"reach": f.reach, "impact": f.impact, "confidence": _r(f.confidence),
                          "effort": f.effort},
            "actual": {"reach": f.actual_reach, "impact": f.actual_impact,
                       "effort": f.actual_effort},
            "hit": f.hit, "value_ratio": _r(f.value_ratio), "impact_ratio": _r(f.impact_ratio),
            "notes": f.notes}


def to_dict(r: Report) -> dict[str, Any]:
    return {
        "tool": "rice-calibrate", "version": __version__,
        "finding": r.title, "hero": r.hero, "context": r.context,
        "inputs": r.dataset.sources, "method": r.dataset.method, "settings": r.settings,
        "overall": group_dict(r.overall),
        "decomposition": {"reliability": _r(r.reliability), "resolution": _r(r.resolution),
                          "uncertainty": _r(r.uncertainty), "brier_skill": _r(r.skill)},
        "rank_correlation": _r(r.rank_correlation),
        "pending_forecasts": r.pending,
        "by_pm": [group_dict(g) for g in r.by_pm],
        "by_team": [group_dict(g) for g in r.by_team],
        "bins": [bin_dict(b) for b in r.bins if b.n],
        "advice": [{"finding": h, "fix": t} for h, t in r.advice],
        "biggest_misses": [forecast_dict(f) for f in r.misses],
        "forecasts": [forecast_dict(f) for f in r.dataset.forecasts],
        "warnings": r.dataset.warnings,
        "badge": {"url": badge_url(r), "markdown": badge_markdown(r)},
        "llm": {"note": r.llm_note, "commentary": r.llm_commentary} if r.llm_note else None,
    }


def render_json(r: Report) -> str:
    return json.dumps(to_dict(r), indent=2, ensure_ascii=False) + "\n"
