# rice-calibrate

rice-calibrate compares the RICE or ICE estimates your team made with what actually shipped,
and tells you how good those forecasts were. It is for PMs and product leaders who score
impact and confidence every quarter and never check.

[![CI](https://github.com/yashkkapilesh/rice-calibrate/actions/workflows/ci.yml/badge.svg)](https://github.com/yashkkapilesh/rice-calibrate/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![RICE calibration: impact 1.7x over · Brier 0.52](https://img.shields.io/badge/RICE%20calibration-impact%201.7x%20over%20%C2%B7%20Brier%200.52-red)](examples/output/calibration.md)

![Share card: your team overestimates impact by 1.7×, with a reliability diagram on graph paper](examples/output/calibration.svg)

![The HTML report: the finding, four key figures and the reliability diagram](docs/report.png)

## What's New

- **v0.1.0 (2026-12-05)**: first release. CLI, HTML report, SVG share card, badge, offline
  web viewer, GitHub Action gate, Agent Skill, optional BYOK coaching commentary. See the
  [CHANGELOG](CHANGELOG.md).

## Why

Every planning cycle, PMs write "Impact: 3, Confidence: 80%" next to a feature. A quarter later
the feature ships, moves the metric a little or not at all, and nobody goes back to compare.
So the same optimism goes into the next roadmap, and the ranking is built on it.

rice-calibrate treats each estimate as a forecast and scores it the way weather forecasters
are scored. Give it two CSV exports, the estimates and the outcomes, and you get:

> **Your team overestimates impact by 1.7×.** 47 shipped forecasts from 6 PMs: stated
> confidence averaged 78%, and 32% delivered what was promised. Their RICE scores came out
> 2.5× too high.

## Quickstart

```bash
pipx install rice-calibrate          # or: pip install rice-calibrate   (Python 3.10+, zero dependencies)
rice-calibrate --demo                # keyless demo on the bundled example
rice-calibrate estimates.csv outcomes.csv --out-dir calibration
open calibration/calibration.html
```

From source:

```bash
git clone https://github.com/yashkkapilesh/rice-calibrate && cd rice-calibrate
pip install -e .
rice-calibrate examples/estimates.csv examples/outcomes.csv
# or without installing:
PYTHONPATH=src python -m rice_calibrate --demo
```

No terminal? Open [`web/index.html`](web/index.html) in a browser (or write your own copy with
`rice-calibrate --viewer viewer.html`). It runs the same engine offline, opens with the example
loaded, and takes your two CSVs by file picker or drag and drop. Nothing is uploaded.

## Sample output

Real output of `rice-calibrate --demo` (excerpt; full run in
[examples/output/calibration.txt](examples/output/calibration.txt)):

```text
rice-calibrate  estimates.csv + outcomes.csv

Your team overestimates impact by 1.7×
47 shipped forecasts from 6 PMs: stated confidence averaged 78%, and 32%
delivered what was promised. Their RICE scores came out 2.5× too high.

  Shipped forecasts     47
  Delivered             32% (15 of 47)
  Stated confidence     78% on average
  Brier score           0.52  (0 perfect, 0.25 coin flip)
  Impact                1.7× overestimated
  Reach                 1.1× overestimated
  Effort                1.3× overrun
  RICE score inflation  2.5×
  Rank correlation      0.68  (estimated vs actual order)
  Waiting for outcomes  4

Reliability: said vs happened

  Confidence   Forecasts    Said  Happened    Gap
  50–59%              13     50%       54%     -4  ###########
  80–89%              20     80%       30%    +50  ######..........
  90–100%             14    100%       14%    +86  ###.................
  # delivered  . promised but did not deliver (each mark = 5 points)

By PM

  Name           n  Said   Hit  Brier   Impact  Reach  Effort  Verdict
  Marcus        10   90%    0%   0.82     3.1×   1.1×    1.5×  overconfident
  Priya          9   78%   11%   0.57     2.2×   1.1×    1.2×  overconfident
  Tomas          9   93%   44%   0.52     1.5×   1.1×    1.6×  overconfident
  Lena           9   63%   56%   0.36     1.3×   1.1×    1.2×  well calibrated
  Aiko           8   57%   62%   0.20     1.1×   0.8×    1.1×  well calibrated
  Sam            2   90%    0%   0.82     1.4×   1.5×    1.1×  too few forecasts
```

Then the biggest misses and what to change, in plain words ("Of the 34 forecasts made at 80%
or more, 8 landed. Default to 50% and go higher only with evidence"). The example data is a
fictional product org over four quarters.

Every run can also write the [HTML report](examples/output/calibration.html) (no JavaScript,
light and dark), the [share card](examples/output/calibration.svg) at the top of this page
(1200×630, fonts embedded), [Markdown](examples/output/calibration.md),
[JSON](examples/output/calibration.json) and a badge:

```markdown
![RICE calibration: impact 1.7x over · Brier 0.52](https://img.shields.io/badge/RICE%20calibration-impact%201.7x%20over%20%C2%B7%20Brier%200.52-red)
```

## Input

Two CSVs joined by `id` (or one file holding both). Headers are matched loosely
(`Key`, `Owner`, `Squad`, `Est. reach` all work; see `ALIASES` in
[load.py](src/rice_calibrate/load.py)).

**estimates.csv**

| Column | Required | Notes |
|---|---|---|
| `id` | yes | joins the two files |
| `impact` | yes | RICE scale 3 / 2 / 1 / 0.5 / 0.25, or the words massive / high / medium / low / minimal; ICE 1-10 |
| `confidence` | yes | `80%`, `0.8`, `80` or ICE-style `8` (the scale is detected per column) |
| `reach` | RICE | people per quarter; `12k` and `12,000` both work |
| `effort` / `ease` | optional | person-months (RICE) or ease 1-10 (ICE) |
| `pm`, `team`, `initiative`, `quarter` | optional | for the breakdowns and the misses table |

**outcomes.csv**

| Column | Required | Notes |
|---|---|---|
| `id` | yes | |
| `actual_impact` or `hit` | one of them | actual impact on the same scale you estimated with, and/or an explicit `hit` yes/no |
| `actual_reach`, `actual_effort` | optional | plain `reach` / `impact` / `effort` in this file also mean the actuals |
| `notes` | optional | shown next to the biggest misses |

Estimates without an outcome yet are counted as waiting and left out of the scores.

## How scoring works

All arithmetic, no model. Same files, same numbers, every run.

| Metric | Definition |
|---|---|
| Hit | Delivered reach × impact is at least 80% of the estimated reach × impact (`--tolerance`). ICE: impact only. An explicit `hit` column wins. |
| Brier score | Mean of (confidence − hit)², hit = 1 or 0. 0 is perfect; always saying 50% scores 0.25. |
| Reliability bins | 10-point confidence bands: average confidence against the share that hit, with a Wilson 95% interval. This is the diagram. |
| Decomposition | Murphy: Brier ≈ reliability − resolution + uncertainty, plus Brier skill against always forecasting the base rate. |
| Impact bias | Geometric mean of estimated ÷ actual impact. Actual values below 0.25 (RICE) or 1 (ICE) count as that floor (`--floor`) so a zero outcome stays finite. |
| Reach bias | Geometric mean of estimated ÷ actual reach. |
| Effort overrun | Geometric mean of actual ÷ estimated effort. |
| Score inflation | Geometric mean of (reach × impact ÷ effort), estimated against actual. |
| Rank correlation | Spearman correlation between estimated and actual RICE scores: did the ranking survive? |
| Verdict | Overconfident when average confidence beats the hit rate by more than 10 points, underconfident when it trails by more than 10. PMs with fewer than 3 resolved forecasts (`--min-forecasts`) are not judged. |
| Finding | Impact bias of 1.25× or more in either direction leads; otherwise over- or underconfidence; otherwise "well calibrated". |
| Badge colour | From the Brier score and impact bias together: brightgreen (≤ 0.15 and < 1.25×) down to red. |

## CLI

```text
rice-calibrate ESTIMATES.csv [OUTCOMES.csv] [-f text|md|json|html|svg|badge] [-o FILE]
               [--out-dir DIR] [--name NAME] [--method auto|rice|ice] [--tolerance F]
               [--floor X] [--min-forecasts N] [--confidence-scale auto|unit|percent|ten]
               [--anonymize] [--max-brier X] [--max-impact-bias X] [--summary FILE]
               [--viewer FILE] [--llm] [--llm-names] [--provider auto|anthropic|openai|ollama]
               [--model NAME] [--demo] [--no-color] [-q]
```

- `--out-dir` writes `calibration.html`, `.md`, `.json`, `.svg`, `.txt` and `calibration.badge.md`.
- Exit codes: `0` ok, `1` gate failed (`--max-brier` / `--max-impact-bias`), `2` usage or input error.
- `--anonymize` replaces PM names with PM A, PM B... in every output.

## GitHub Action: a quarterly calibration check

```yaml
# .github/workflows/rice-calibrate.yml
name: RICE calibration
on:
  schedule:
    - cron: "17 9 2 1,4,7,10 *"   # the 2nd day of each quarter
  workflow_dispatch:
permissions:
  contents: read
jobs:
  calibrate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
      - uses: yashkkapilesh/rice-calibrate@v0.1.0   # pin to a commit SHA in production
        with:
          estimates: planning/estimates.csv
          outcomes: planning/outcomes.csv
          anonymize: "true"
          max-impact-bias: "3"
```

Inputs: `estimates`, `outcomes`, `max-brier`, `max-impact-bias`, `name`, `out-dir`,
`anonymize`, `python-version`. Outputs: `brier`, `impact-bias`. The Markdown report goes to the
job summary and all formats to `rice-calibrate-report/`. Full example:
[examples/github-workflow.yml](examples/github-workflow.yml).

## Use it from your AI agent

The [Agent Skill](skill/rice-calibrate/SKILL.md) tells the agent to run the deterministic CLI
and then write the commentary: the pattern, where it comes from, habits for the next planning
cycle and the misses worth a retro.

| Harness | Install |
|---|---|
| Claude Code | `cp -r skill/rice-calibrate ~/.claude/skills/` |
| Codex CLI | add `skill/rice-calibrate/SKILL.md` to your `AGENTS.md` (or reference it from there) |
| Cursor | add `skill/rice-calibrate/SKILL.md` as a project rule (`.cursor/rules/rice-calibrate.md`) |
| Gemini CLI | reference `skill/rice-calibrate/SKILL.md` from your `GEMINI.md` |

Then ask: *"How well calibrated were our RICE estimates last year? Use planning/estimates.csv
and planning/outcomes.csv."*

## Why not Productboard / Airtable / a spreadsheet / a chatbot?

Productboard, Aha!, Jira Product Discovery and Airtable templates help you *score* ideas with
RICE; none of them go back and check the scores against outcomes. A spreadsheet can, once
someone builds the joins, the Brier maths and the bins, and keeps them working. A chatbot will
give you a different "analysis" every run and cannot be trusted with the arithmetic.
rice-calibrate is a free, local, deterministic scorer: two CSV exports in, the same numbers out
every time, with a picture people understand at a glance. It works alongside those tools:
export the scores, add an outcomes column, run it.

## Privacy

- Runs entirely on your machine. No login, no telemetry, no network calls by default.
- The HTML report is self-contained, has no JavaScript and loads nothing remote. The viewer
  runs offline in your browser and never uploads the files you open.
- `--anonymize` replaces PM names everywhere. Per-PM rows are there for coaching, and PMs with
  too few forecasts are never judged.
- `--llm` is opt-in. It sends **only aggregate numbers** (overall, per team, per PM with names
  replaced by PM A, PM B... unless `--llm-names`, the bins and the advice headings). It never
  sends initiative names, ids, notes or rows, says what it is sending before it sends it, and
  cannot change any number. Keys come from environment variables and are never stored.

## Configuration

| Setting | How |
|---|---|
| Hit threshold | `--tolerance 0.8` (share of promised value that counts as delivered) |
| Zero-impact floor | `--floor 0.25` (RICE default; ICE default 1) |
| Who gets judged | `--min-forecasts 3` |
| Confidence format | `--confidence-scale auto` (or `unit`, `percent`, `ten`) |
| Scoring model | `--method auto` (RICE when there is a reach column, else ICE) |
| Who the finding names | `--name "Growth team"` (default "Your team", or "You" for one PM) |
| LLM provider | `ANTHROPIC_API_KEY` (default model `claude-sonnet-5-5`), or `OPENAI_API_KEY` + `OPENAI_BASE_URL` + `--model`, or `OLLAMA_HOST` + `--model`; override the model with `RICE_CALIBRATE_MODEL` |

## Roadmap

- Linear and Jira Product Discovery adapters that pull scores and outcome fields directly
- Calibration over time (is the team improving quarter by quarter?)
- Per-PM correction factors you can apply to the next planning sheet
- A notebook example for analysts
- Reach estimated from analytics exports (PostHog, Amplitude CSV)

## Contributing

Column aliases and metrics are small, well-tested PRs. See [CONTRIBUTING.md](CONTRIBUTING.md),
the [Code of Conduct](CODE_OF_CONDUCT.md) and [SECURITY.md](SECURITY.md). To record a terminal
demo, run `vhs docs/demo.tape` ([vhs](https://github.com/charmbracelet/vhs)).

## Part of the PM tools family

Free, local-first, deterministic tools for product people:

- [momtest-lint](https://github.com/yashkkapilesh/momtest-lint): grades the interviewer, not the interview: a deterministic Interviewer Score for customer-interview transcripts
- [contradiction-miner](https://github.com/yashkkapilesh/contradiction-miner): research synthesis that surfaces disagreement (tensions backed by verified quotes) instead of averaging it away
- [pulse](https://github.com/yashkkapilesh/pulse): what the internet said about your product in the last 30 days, as a weekly digest
- [churn-autopsy](https://github.com/yashkkapilesh/churn-autopsy): a cause-of-death certificate and coroner's report for every customer you lost
- [interview-copilot](https://github.com/yashkkapilesh/interview-copilot): a quiet Chrome side-panel co-pilot for live interviews, with a coverage heatmap
- [prdroast](https://github.com/yashkkapilesh/prdroast): roast my PRD: a deterministic 12-dimension critic with a shareable score card
- [reqlint](https://github.com/yashkkapilesh/reqlint): ESLint for requirements: 25 EARS/INCOSE rules, SARIF, GitHub Action and VS Code extension
- [spec-bridge](https://github.com/yashkkapilesh/spec-bridge): compiles a PRD into GitHub Spec Kit / OpenSpec specs with EARS criteria and a gap report
- [receipts](https://github.com/yashkkapilesh/receipts): an evidence-graded PRD: every claim tagged Evidence / Assumption / Opinion and linked to its source
- [edge-oracle](https://github.com/yashkkapilesh/edge-oracle): the unhappy-path generator: turns a user story into a ranked edge-case matrix and Gherkin
- [spec-drift](https://github.com/yashkkapilesh/spec-drift): did we build what we specified? Maps a PR's diff to the spec's requirements
- [trace-graph](https://github.com/yashkkapilesh/trace-graph): "why does this feature exist?" Traceability from quote to requirement to ticket to release
- [rice-calibrate](https://github.com/yashkkapilesh/rice-calibrate): **this repo**
- [hippo-detector](https://github.com/yashkkapilesh/hippo-detector): roadmap provenance: tags each item by where it came from
- [premortem](https://github.com/yashkkapilesh/premortem): a red-team panel of five personas that attacks a proposal before you bet on it
- [roadmap-timemachine](https://github.com/yashkkapilesh/roadmap-timemachine): churn analytics for roadmaps: what changed, what slipped, what never moved
- [statusd](https://github.com/yashkkapilesh/statusd): cross-tool status diffs, written once for execs, engineering and sales
- [decision-ledger](https://github.com/yashkkapilesh/decision-ledger): product decision records detected in Slack and docs, indexed and searchable
- [meeting-receipt](https://github.com/yashkkapilesh/meeting-receipt): the cost and outcome of every meeting, from your calendar
- [alignment-radar](https://github.com/yashkkapilesh/alignment-radar): a misalignment heatmap: do we actually agree on the goal?
- [exec-lens](https://github.com/yashkkapilesh/exec-lens): any doc rewritten as an exec brief, a sales FAQ and a risk view
- [ab-sanity](https://github.com/yashkkapilesh/ab-sanity): would your A/B test survive a stats reviewer?
- [track-audit](https://github.com/yashkkapilesh/track-audit): tracking plan against the code: missing, unplanned and renamed events
- [metric-tree](https://github.com/yashkkapilesh/metric-tree): north-star decomposition down to the events you actually log
- [launch-gate](https://github.com/yashkkapilesh/launch-gate): launch readiness checks in CI, go or no-go
- [post-launch-review](https://github.com/yashkkapilesh/post-launch-review): an open post-launch evaluation: keep, iterate or kill
- [screen2process](https://github.com/yashkkapilesh/screen2process): as-is processes, SOPs and BPMN from screen recordings and click logs
- [uat-runner](https://github.com/yashkkapilesh/uat-runner): from acceptance criteria to a recorded UAT run with an evidence pack
- [rules-archaeologist](https://github.com/yashkkapilesh/rules-archaeologist): business rules dug out of legacy code, with file:line traceability
- [change-impact](https://github.com/yashkkapilesh/change-impact): BRD diff and impact analysis across stories, tests and APIs
- [pm-wrapped](https://github.com/yashkkapilesh/pm-wrapped): your year in product, as eight story cards
- [pm-bench](https://github.com/yashkkapilesh/pm-bench): an open benchmark of LLMs on PM work
- [product-sense-daily](https://github.com/yashkkapilesh/product-sense-daily): a daily product-sense puzzle
- [pm-interview-gym](https://github.com/yashkkapilesh/pm-interview-gym): mock PM interviews with rubric scoring
- [product-md](https://github.com/yashkkapilesh/product-md): product.md and a Product Context MCP server, the anchor standard for this family

If rice-calibrate changed how your team scores impact, a star helps other PMs find it.

## License

[MIT](LICENSE) © 2026 yashkkapilesh

The HTML report, share card and viewer embed two fonts under the SIL Open Font License 1.1:
Schibsted Grotesk and JetBrains Mono. Their licences ship next to the font files in
[src/rice_calibrate/assets/fonts/](src/rice_calibrate/assets/fonts/).
