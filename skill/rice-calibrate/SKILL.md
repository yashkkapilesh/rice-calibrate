---
name: rice-calibrate
description: Scores how well past RICE or ICE prioritisation estimates matched what actually shipped. Computes a Brier score for confidence, a reliability diagram, impact and reach bias, effort overrun and RICE score inflation, per PM and per team, and states the finding plainly ("Your team overestimates impact by 1.7×"). Use when asked to check RICE/ICE calibration, audit prioritisation accuracy, compare estimates with outcomes, run a planning retro, find out whether a team is overconfident, or add a calibration badge to a roadmap.
---

# rice-calibrate: a forecasting score for PMs

The numbers come from a deterministic CLI. Do not compute a Brier score or biases yourself:
run the tool, then add your commentary on top.

## 1. Run the CLI (deterministic, local, no API key)

```bash
pip install rice-calibrate             # or: pipx install rice-calibrate (stdlib only)
rice-calibrate estimates.csv outcomes.csv -f json -o /tmp/calibration.json
rice-calibrate estimates.csv outcomes.csv --out-dir calibration   # HTML, MD, SVG card, badge
```

- Estimates need `id`, `impact`, `confidence` (plus `reach`, `effort` for RICE; `ease` for
  ICE; `pm` and `team` for the breakdowns). Outcomes need `id` and `actual_impact` (and
  ideally `actual_reach`, `actual_effort`) or a `hit` yes/no column. One combined file works.
- Want to see it first? `rice-calibrate --demo`.
- If names are sensitive, add `--anonymize`.

## 2. Read the JSON

`finding`, `overall.brier`, `overall.hit_rate` vs `overall.mean_confidence`,
`overall.impact_bias` (estimated / actual, >1 means overestimated), `reach_bias`,
`effort_overrun`, `score_inflation`, `rank_correlation`, `bins` (said vs happened),
`by_pm` / `by_team` with a `verdict`, `advice`, `biggest_misses`.

## 3. Write the commentary (your value-add)

Lead with the finding sentence and the badge line. Then:

1. **The pattern**: is the problem confidence (hit rate far below stated confidence), impact
   size (impact bias), reach, or effort? Say which matters most for the ranking.
2. **Where it comes from**: point to the teams or bins that drive it (e.g. "forecasts made at
   90-100% delivered 2 of 14 times").
3. **Next planning cycle**: two or three concrete habits taken from `advice`, adapted to the
   team (e.g. "divide impact by 1.7", "default confidence to 50%", "add the effort overrun").
4. **The misses worth a retro**: up to three from `biggest_misses`.

Rules: critique estimates, never people. Per-PM rows are for coaching, not a league table;
PMs with `too few forecasts` must not be judged. Never change the CLI's numbers; if you
disagree with a definition (for example the 80% hit tolerance), say so and suggest
`--tolerance`.

## Fallback if the CLI cannot be installed

Do the arithmetic by hand and say clearly that it is a manual estimate:
1. Join estimates and outcomes by id. A forecast is a hit when actual reach × actual impact is
   at least 80% of estimated reach × impact (ICE: impact only).
2. Brier = average of (confidence − hit)², with hit as 1 or 0. 0 is perfect, 0.25 is a coin flip.
3. Impact bias = geometric mean of estimated ÷ actual impact (treat actual impact below 0.25 as
   0.25). Report it as "overestimates impact by N×".
4. Group confidences into 10-point bins and compare average confidence with the share of hits.
