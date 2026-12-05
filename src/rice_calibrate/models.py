"""Data model: forecasts (an estimate joined with its outcome) and the calibration report."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Forecast:
    """One RICE/ICE estimate, and what actually happened once it shipped."""

    id: str
    name: str = ""
    pm: str = ""
    team: str = ""
    period: str = ""
    reach: float | None = None
    impact: float = 0.0
    confidence: float = 0.0  # probability 0..1
    effort: float | None = None  # person-months (RICE) or ease 1-10 (ICE)
    actual_reach: float | None = None
    actual_impact: float | None = None
    actual_effort: float | None = None
    hit_override: bool | None = None  # explicit hit/success column in the outcomes file
    notes: str = ""
    line: int = 0  # line in the estimates file
    # Filled in by the engine.
    hit: bool | None = None
    value_ratio: float | None = None  # delivered / promised (reach x impact)
    impact_ratio: float | None = None  # estimated / actual
    reach_ratio: float | None = None  # estimated / actual
    effort_ratio: float | None = None  # actual / estimated (RICE only)

    @property
    def resolved(self) -> bool:
        return self.actual_impact is not None or self.hit_override is not None


@dataclass
class Dataset:
    forecasts: list[Forecast]
    method: str = "rice"  # "rice" or "ice"
    sources: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    confidence_scale: str = "percent"


@dataclass
class Group:
    """Calibration of one set of forecasts: the whole org, a team or one PM."""

    name: str
    team: str = ""
    n: int = 0
    hits: int = 0
    mean_confidence: float = 0.0
    hit_rate: float = 0.0
    brier: float = 0.0
    overconfidence: float = 0.0  # mean confidence minus hit rate (0..1)
    impact_bias: float | None = None  # geometric mean estimated / actual impact
    reach_bias: float | None = None
    effort_overrun: float | None = None  # geometric mean actual / estimated effort
    score_inflation: float | None = None  # reach x impact / effort, estimated / actual
    impact_n: int = 0
    verdict: str = ""


@dataclass
class Bin:
    lo: float
    hi: float
    n: int = 0
    hits: int = 0
    mean_confidence: float = 0.0
    hit_rate: float = 0.0
    ci_low: float = 0.0
    ci_high: float = 0.0

    @property
    def label(self) -> str:
        lo, hi = round(self.lo * 100), round(self.hi * 100)
        return f"{lo}–{hi}%" if hi == 100 else f"{lo}–{hi - 1}%"


@dataclass
class Report:
    dataset: Dataset
    overall: Group
    by_pm: list[Group]
    by_team: list[Group]
    bins: list[Bin]
    reliability: float = 0.0
    resolution: float = 0.0
    uncertainty: float = 0.0
    skill: float | None = None  # Brier skill score vs always forecasting the base rate
    rank_correlation: float | None = None  # Spearman: estimated vs actual RICE score
    pending: int = 0
    settings: dict[str, Any] = field(default_factory=dict)
    title: str = ""
    hero: str = ""
    tail: str = ""
    context: str = ""
    advice: list[tuple[str, str]] = field(default_factory=list)
    misses: list[Forecast] = field(default_factory=list)
    llm_note: str = ""
    llm_commentary: str = ""
