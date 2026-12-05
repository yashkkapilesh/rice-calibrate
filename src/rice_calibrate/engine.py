"""The deterministic calibration engine. Pure maths: same CSVs in, same numbers out.

Definitions (all documented in the README):

- A forecast is a *hit* when the delivered value reached ``tolerance`` (default 0.8) of the
  promised value. RICE: actual reach x actual impact >= tolerance x estimated reach x impact.
  ICE: actual impact >= tolerance x estimated impact. An explicit ``hit`` column wins.
- Confidence is read as the probability of a hit. Brier score = mean((confidence - hit)^2).
- Impact bias = geometric mean of estimated / actual impact (values floored at ``floor`` so a
  zero outcome does not divide by zero). Reach bias likewise. Effort overrun = geometric mean
  of actual / estimated effort.
- Reliability bins are 10 points wide; each has its mean confidence, hit rate and a Wilson
  95% interval. Murphy decomposition: Brier ~ reliability - resolution + uncertainty.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .models import Bin, Dataset, Forecast, Group, Report

REACH_FLOOR = 1.0
EFFORT_FLOOR = 0.1
DEFAULT_FLOOR = {"rice": 0.25, "ice": 1.0}
CALIBRATED_BAND = 0.10  # within 10 points of perfect counts as well calibrated
BIAS_BAND = 1.25  # impact bias within 1/1.25..1.25 counts as unbiased
MAX_MISSES = 8


@dataclass
class Options:
    tolerance: float = 0.8
    floor: float | None = None
    min_forecasts: int = 3
    name: str = ""


def geomean(values: list[float]) -> float | None:
    if not values:
        return None
    return math.exp(sum(math.log(v) for v in values) / len(values))


def wilson(hits: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if n == 0:
        return 0.0, 1.0
    p = hits / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def ranks(values: list[float]) -> list[float]:
    """1-based ranks with ties averaged."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            out[order[k]] = avg
        i = j + 1
    return out


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None
    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    vx = sum((a - mx) ** 2 for a in rx)
    vy = sum((b - my) ** 2 for b in ry)
    if vx == 0 or vy == 0:
        return None
    return cov / math.sqrt(vx * vy)


def resolve(f: Forecast, method: str, opts: Options, floor: float) -> None:
    """Fill in hit and the ratios for one forecast."""
    f.hit = f.value_ratio = f.impact_ratio = f.reach_ratio = f.effort_ratio = None
    if f.actual_impact is not None:
        f.impact_ratio = max(f.impact, floor) / max(f.actual_impact, floor)
        promised = f.impact
        delivered = f.actual_impact
        if method == "rice" and f.reach is not None and f.actual_reach is not None:
            f.reach_ratio = max(f.reach, REACH_FLOOR) / max(f.actual_reach, REACH_FLOOR)
            promised *= f.reach
            delivered *= f.actual_reach
        f.value_ratio = delivered / promised if promised > 0 else (1.0 if delivered >= 0 else 0)
        f.hit = delivered >= opts.tolerance * promised
    if (method == "rice" and f.effort is not None and f.actual_effort is not None):
        f.effort_ratio = max(f.actual_effort, EFFORT_FLOOR) / max(f.effort, EFFORT_FLOOR)
    if f.hit_override is not None:
        f.hit = f.hit_override


def score_of(f: Forecast, method: str, actual: bool) -> float | None:
    """RICE = reach x impact x confidence / effort; ICE = impact x confidence x ease.
    Actual scores use the outcomes with confidence 1 (the outcome is known)."""
    if actual:
        impact = f.actual_impact
        conf = 1.0
        reach = f.actual_reach if f.actual_reach is not None else f.reach
        effort = f.actual_effort if f.actual_effort is not None else f.effort
    else:
        impact, conf, reach, effort = f.impact, f.confidence, f.reach, f.effort
    if impact is None:
        return None
    if method == "rice":
        if reach is None:
            return None
        return reach * impact * conf / max(effort or 1.0, EFFORT_FLOOR)
    return impact * conf * (effort if effort is not None else 1.0)


def group_stats(name: str, items: list[Forecast], opts: Options, team: str = "") -> Group:
    g = Group(name=name, team=team, n=len(items))
    if not items:
        return g
    g.hits = sum(1 for f in items if f.hit)
    g.mean_confidence = sum(f.confidence for f in items) / g.n
    g.hit_rate = g.hits / g.n
    g.brier = sum((f.confidence - (1.0 if f.hit else 0.0)) ** 2 for f in items) / g.n
    g.overconfidence = g.mean_confidence - g.hit_rate
    imp = [f.impact_ratio for f in items if f.impact_ratio is not None]
    g.impact_n = len(imp)
    g.impact_bias = geomean(imp)
    g.reach_bias = geomean([f.reach_ratio for f in items if f.reach_ratio is not None])
    g.effort_overrun = geomean([f.effort_ratio for f in items if f.effort_ratio is not None])
    infl = []
    for f in items:
        if f.impact_ratio is None:
            continue
        r = f.impact_ratio * (f.reach_ratio or 1.0) * (f.effort_ratio or 1.0)
        infl.append(r)
    g.score_inflation = geomean(infl)
    g.verdict = verdict(g, opts.min_forecasts)
    return g


def verdict(g: Group, min_n: int) -> str:
    if g.n < min_n:
        return "too few forecasts"
    if g.overconfidence > CALIBRATED_BAND:
        return "overconfident"
    if g.overconfidence < -CALIBRATED_BAND:
        return "underconfident"
    return "well calibrated"


def make_bins(items: list[Forecast], width: float = 0.1) -> list[Bin]:
    count = round(1 / width)
    bins = [Bin(lo=round(i * width, 4), hi=round((i + 1) * width, 4)) for i in range(count)]
    sums = [0.0] * count
    for f in items:
        idx = min(count - 1, int(f.confidence / width + 1e-9))
        b = bins[idx]
        b.n += 1
        b.hits += 1 if f.hit else 0
        sums[idx] += f.confidence
    for b, s in zip(bins, sums, strict=True):
        if b.n:
            b.mean_confidence = s / b.n
            b.hit_rate = b.hits / b.n
            b.ci_low, b.ci_high = wilson(b.hits, b.n)
    return bins


def ratio_words(r: float) -> tuple[str, float]:
    """1.8 -> ('overestimates', 1.8); 0.5 -> ('underestimates', 2.0)."""
    return ("overestimates", r) if r >= 1 else ("underestimates", 1 / r)


def fmt_x(r: float) -> str:
    return f"{r:.1f}×"


def pct(p: float) -> str:
    return f"{round(p * 100)}%"


def subject(report_name: str, pms: int) -> tuple[str, bool]:
    """('Your team', False) / ('You', True) / ('Growth', False): who the finding is about and
    whether the verb takes the plural/second-person form."""
    if report_name:
        return report_name, False
    if pms == 1:
        return "You", True
    return "Your team", False


def _verb(base: str, plain: bool) -> str:
    """'overestimate' + plain -> 'overestimate'; else 'overestimates'."""
    return base if plain else base + "s"


def finding(r: Report, opts: Options) -> tuple[str, str, str]:
    """(title, hero, tail): the finding as a sentence, its key number, and the rest."""
    g = r.overall
    who, plain = subject(opts.name, len(r.by_pm))
    if g.n == 0:
        return "No resolved forecasts yet", "0", "resolved forecasts yet"
    if g.impact_bias is not None and (g.impact_bias >= BIAS_BAND or g.impact_bias <= 1 / BIAS_BAND):
        word, x = ratio_words(g.impact_bias)
        verb = _verb(word[:-1], plain)
        hero = fmt_x(x)
        return f"{who} {verb} impact by {hero}", hero, f"{who} {verb} impact"
    be = "are" if plain else "is"
    if abs(g.overconfidence) > CALIBRATED_BAND:
        pts = round(abs(g.overconfidence) * 100)
        kind = "overconfident" if g.overconfidence > 0 else "underconfident"
        return f"{who} {be} {kind} by {pts} points", f"{pts} pts", f"{who} {be} {kind}"
    hero = f"{g.brier:.2f}"
    return f"{who} {be} well calibrated", hero, f"Brier score, {who.lower()} {be} calibrated"


def context(r: Report) -> str:
    g = r.overall
    if g.n == 0:
        return ("None of the forecasts have an outcome yet. Add actual impact (or a hit column) "
                "to the outcomes file once initiatives have shipped.")
    pms = len(r.by_pm)
    who = f"{pms} PMs" if pms > 1 else "one PM" if pms == 1 else "the team"
    first = (f"{g.n} shipped forecasts from {who}: stated confidence averaged "
             f"{pct(g.mean_confidence)}, and {pct(g.hit_rate)} delivered what was promised.")
    if g.score_inflation is not None and g.score_inflation >= BIAS_BAND:
        return first + f" Their RICE scores came out {fmt_x(g.score_inflation)} too high."
    if r.rank_correlation is not None:
        return first + (f" The estimated order matched the real order with a rank "
                        f"correlation of {r.rank_correlation:.2f}.")
    return first


def advise(r: Report) -> list[tuple[str, str]]:
    """Deterministic advice: (heading, plain-words fix), most important first."""
    g = r.overall
    out: list[tuple[str, str]] = []
    if g.n == 0:
        return out
    if g.impact_bias is not None and g.impact_bias >= BIAS_BAND:
        out.append((f"Impact comes in {fmt_x(g.impact_bias)} lower than estimated",
                    f"Divide impact estimates by {g.impact_bias:.1f} before ranking, or ask for a "
                    "comparable past launch before anyone scores impact 2 or 3."))
    elif g.impact_bias is not None and g.impact_bias <= 1 / BIAS_BAND:
        out.append((f"Impact comes in {fmt_x(1 / g.impact_bias)} higher than estimated",
                    "Estimates are too modest. Look at what similar launches delivered and score "
                    "from that, so good bets are not ranked below safe ones."))
    high = [b for b in r.bins if b.lo >= 0.8 and b.n]
    n_high = sum(b.n for b in high)
    if g.overconfidence > CALIBRATED_BAND:
        hits_high = sum(b.hits for b in high)
        detail = (f"Of the {n_high} forecasts made at 80% or more, {hits_high} landed. "
                  if n_high else "")
        out.append((f"Confidence runs {round(g.overconfidence * 100)} points ahead of results",
                    detail + "Default to 50% and go higher only with evidence: a test result, a "
                    "prior launch or customer data."))
    elif g.overconfidence < -CALIBRATED_BAND:
        out.append((f"Results run {round(-g.overconfidence * 100)} points ahead of confidence",
                    "You deliver more often than you say. Raise confidence on work similar to "
                    "what has already landed."))
    if g.reach_bias is not None and g.reach_bias >= BIAS_BAND:
        out.append((f"Reach comes in {fmt_x(g.reach_bias)} lower than estimated",
                    "Estimate reach from the funnel step the feature sits on (people who reach "
                    "that screen per quarter), not from total active users."))
    if g.effort_overrun is not None and g.effort_overrun >= BIAS_BAND:
        out.append((f"Work takes {fmt_x(g.effort_overrun)} the estimated effort",
                    f"Effort is the RICE denominator, so this alone inflates every score by "
                    f"{fmt_x(g.effort_overrun)}. Add the overrun to effort before ranking."))
    if r.rank_correlation is not None and r.rank_correlation < 0.3:
        out.append(("The ranking barely predicted the real order",
                    f"Rank correlation between estimated and actual RICE was "
                    f"{r.rank_correlation:.2f}. Treat close scores as ties and decide between "
                    "them on strategy, not decimals."))
    few = [p.name for p in r.by_pm if p.verdict == "too few forecasts"]
    if few:
        out.append((f"{len(few)} {'PM has' if len(few) == 1 else 'PMs have'} too few resolved "
                    "forecasts to judge",
                    f"{', '.join(few)}: log outcomes for at least {r.settings['min_forecasts']} "
                    "shipped initiatives before reading individual results."))
    if not out:
        out.append(("Keep doing what you are doing",
                    "Estimates and outcomes agree. Keep logging outcomes every quarter so drift "
                    "shows up early."))
    return out


def analyze(dataset: Dataset, opts: Options | None = None) -> Report:
    opts = opts or Options()
    floor = opts.floor if opts.floor is not None else DEFAULT_FLOOR[dataset.method]
    for f in dataset.forecasts:
        resolve(f, dataset.method, opts, floor)
    done = [f for f in dataset.forecasts if f.hit is not None]
    pending = len(dataset.forecasts) - len(done)

    overall = group_stats(opts.name or "All forecasts", done, opts)
    pms: dict[str, list[Forecast]] = {}
    teams: dict[str, list[Forecast]] = {}
    pm_team: dict[str, str] = {}
    for f in done:
        pms.setdefault(f.pm or "(no PM)", []).append(f)
        teams.setdefault(f.team or "(no team)", []).append(f)
        pm_team.setdefault(f.pm or "(no PM)", f.team)
    by_pm = [group_stats(k, v, opts, pm_team[k]) for k, v in pms.items()]
    by_team = [group_stats(k, v, opts) for k, v in teams.items()]
    by_pm.sort(key=lambda g: (g.verdict == "too few forecasts", -g.brier, g.name))
    by_team.sort(key=lambda g: (-g.brier, g.name))
    if all(f.pm == "" for f in done):
        by_pm = []
    if all(f.team == "" for f in done):
        by_team = []

    bins = make_bins(done)
    n = len(done)
    base = overall.hit_rate
    rel = sum(b.n * (b.mean_confidence - b.hit_rate) ** 2 for b in bins) / n if n else 0.0
    res = sum(b.n * (b.hit_rate - base) ** 2 for b in bins) / n if n else 0.0
    unc = base * (1 - base)
    skill = 1 - overall.brier / unc if unc > 0 else None

    pairs = [(score_of(f, dataset.method, False), score_of(f, dataset.method, True))
             for f in done]
    pairs_ok = [(a, b) for a, b in pairs if a is not None and b is not None]
    rho = spearman([a for a, _ in pairs_ok], [b for _, b in pairs_ok])

    misses = [f for f in done if f.value_ratio is not None]
    misses.sort(key=lambda f: (-abs(math.log(max(f.value_ratio or 0, 0.01))), f.id))
    report = Report(
        dataset=dataset, overall=overall, by_pm=by_pm, by_team=by_team, bins=bins,
        reliability=rel, resolution=res, uncertainty=unc, skill=skill, rank_correlation=rho,
        pending=pending, misses=misses[:MAX_MISSES],
        settings={"tolerance": opts.tolerance, "floor": floor,
                  "min_forecasts": opts.min_forecasts, "method": dataset.method,
                  "confidence_scale": dataset.confidence_scale, "name": opts.name},
    )
    report.title, report.hero, report.tail = finding(report, opts)
    report.context = context(report)
    report.advice = advise(report)
    return report
