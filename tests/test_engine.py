import math

import pytest

from rice_calibrate import engine as E

from helpers import example_report, fc, report_of


def test_brier_and_hit_rate():
    r = report_of([fc("1", 0.8), fc("2", 0.8, actual=0.25), fc("3", 0.5)])
    g = r.overall
    assert g.hits == 2
    # (0.8-1)^2 + (0.8-0)^2 + (0.5-1)^2 = 0.04 + 0.64 + 0.25
    assert g.brier == pytest.approx(0.93 / 3)
    assert g.mean_confidence == pytest.approx(0.7)
    assert g.overconfidence == pytest.approx(0.7 - 2 / 3)


def test_hit_uses_tolerance_on_reach_times_impact():
    f = fc("1", 0.9, impact=2, actual=2, reach=100, a_reach=79)
    assert report_of([f]).overall.hits == 0
    f2 = fc("2", 0.9, impact=2, actual=2, reach=100, a_reach=80)
    assert report_of([f2]).overall.hits == 1
    assert report_of([fc("3", 0.9, a_reach=79)], tolerance=0.7).overall.hits == 1


def test_explicit_hit_column_wins():
    r = report_of([fc("1", 0.6, actual=None, hit=True), fc("2", 0.6, actual=3, hit=False)])
    assert r.overall.hits == 1
    assert r.overall.impact_bias == pytest.approx(2 / 3)


def test_zero_outcome_is_floored():
    r = report_of([fc("1", 0.8, impact=2, actual=0)])
    assert r.overall.impact_bias == pytest.approx(2 / 0.25)
    r = report_of([fc("1", 0.8, impact=2, actual=0)], floor=0.5)
    assert r.overall.impact_bias == pytest.approx(4.0)


def test_geomean_bias_and_effort():
    r = report_of([fc("1", 0.5, impact=2, actual=1, a_effort=2),
                   fc("2", 0.5, impact=1, actual=2, a_effort=2)])
    g = r.overall
    assert g.impact_bias == pytest.approx(1.0)  # 2x over and 2x under cancel out
    assert g.effort_overrun == pytest.approx(2.0)
    assert g.score_inflation == pytest.approx(2.0)


def test_wilson_interval_known_value():
    lo, hi = E.wilson(7, 13)
    assert (round(lo, 3), round(hi, 3)) == (0.291, 0.768)
    assert E.wilson(0, 0) == (0.0, 1.0)


def test_spearman():
    assert E.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert E.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert E.ranks([5, 1, 5]) == [2.5, 1.0, 2.5]
    assert E.spearman([1, 2], [1, 2]) is None
    assert E.spearman([1, 1, 1], [1, 2, 3]) is None


def test_bins_edges():
    r = report_of([fc("1", 0.8), fc("2", 0.89), fc("3", 1.0), fc("4", 0.5, actual=0)])
    by_label = {b.label: b for b in r.bins if b.n}
    assert set(by_label) == {"50–59%", "80–89%", "90–100%"}
    assert by_label["80–89%"].n == 2
    assert by_label["50–59%"].hit_rate == 0


def test_murphy_decomposition_is_exact_for_binned_forecasts():
    r = example_report()
    # Forecasts in the example are constant within each bin, so the identity is exact.
    assert r.reliability - r.resolution + r.uncertainty == pytest.approx(r.overall.brier)


def test_finding_overestimate_team_and_single_pm():
    many = [fc(str(i), 0.8, impact=2, actual=1, pm=p) for i, p in enumerate(["A", "B", "A"])]
    assert report_of(many).title == "Your team overestimates impact by 2.0×"
    one = [fc(str(i), 0.8, impact=3, actual=1) for i in range(3)]
    r = report_of(one)
    assert r.title == "You overestimate impact by 3.0×" and r.hero == "3.0×"
    assert report_of(one, name="Growth").title == "Growth overestimates impact by 3.0×"


def test_finding_underestimate_overconfident_calibrated_and_empty():
    under = [fc(str(i), 0.5, impact=1, actual=2, pm=str(i)) for i in range(4)]
    assert report_of(under).title == "Your team underestimates impact by 2.0×"
    over = [fc("1", 1.0, actual=2), fc("2", 1.0, actual=2, a_reach=10)]
    assert report_of(over).title.startswith("You are overconfident by")
    cal = [fc("1", 0.5), fc("2", 0.5, a_reach=10)]
    r = report_of(cal)
    assert r.title == "You are well calibrated" and r.hero == "0.25"
    empty = report_of([fc("1", 0.5, actual=None)])
    assert empty.title == "No resolved forecasts yet" and empty.pending == 1


def test_verdicts_and_min_forecasts():
    items = [fc(str(i), 0.9, actual=0.25, pm="Over") for i in range(3)]
    items += [fc(f"u{i}", 0.5, pm="Under") for i in range(3)]
    items += [fc("few", 0.5, pm="Few")]
    r = report_of(items)
    verdicts = {g.name: g.verdict for g in r.by_pm}
    assert verdicts == {"Over": "overconfident", "Under": "underconfident",
                        "Few": "too few forecasts"}
    assert r.by_pm[-1].name == "Few"  # unjudged PMs sort last
    assert any("too few resolved forecasts" in h for h, _ in r.advice)


def test_ice_scores_and_rank_correlation():
    items = [fc(str(i), 0.8, impact=i + 1, actual=i + 1, reach=None, a_reach=None, effort=5,
                a_effort=None) for i in range(4)]
    r = report_of(items, method="ice")
    assert r.rank_correlation == pytest.approx(1.0)
    assert r.overall.reach_bias is None and r.overall.effort_overrun is None


def test_advice_on_example():
    r = example_report()
    heads = [h for h, _ in r.advice]
    assert heads[0] == "Impact comes in 1.7× lower than estimated"
    assert any(h.startswith("Confidence runs") for h in heads)
    assert "Of the 34 forecasts made at 80% or more, 8 landed." in r.advice[1][1]


def test_example_numbers():
    r = example_report()
    g = r.overall
    assert (g.n, g.hits, r.pending) == (47, 15, 4)
    assert round(g.brier, 3) == 0.520
    assert round(g.impact_bias, 2) == 1.73
    assert r.by_pm[0].name == "Marcus" and r.by_pm[0].verdict == "overconfident"
    assert math.isclose(r.rank_correlation, 0.6833, abs_tol=1e-4)


def test_misses_sorted_by_distance_from_promise():
    r = report_of([fc("a", 0.5, actual=1.9), fc("b", 0.5, actual=0), fc("c", 0.5, actual=3)])
    assert [f.id for f in r.misses] == ["b", "c", "a"]


def test_deterministic():
    a, b = example_report(), example_report()
    assert (a.title, a.overall, a.advice) == (b.title, b.overall, b.advice)
