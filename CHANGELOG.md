# Changelog

## Unreleased

- Improve report navigation, keyboard focus, mobile controls, and print behavior while retaining the tool-specific visual system.
- Fix an input, browser-state, or disclosure issue covered by a regression check.

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-05

### Added

- `rice-calibrate` CLI: joins a CSV of past RICE or ICE estimates with a CSV of outcomes by id
  (or reads one combined file) and computes calibration per PM, per team and overall.
- Metrics: hit rate against stated confidence, Brier score with Murphy decomposition and Brier
  skill, 10-point reliability bins with Wilson 95% intervals, impact and reach bias (geometric
  mean of estimated / actual), effort overrun, RICE score inflation, and the Spearman rank
  correlation between estimated and actual scores.
- A plain-words finding ("Your team overestimates impact by 1.7×") and deterministic advice.
- Outputs: terminal, Markdown, JSON, self-contained HTML report (light and dark, no JavaScript),
  1200×630 SVG share card with the reliability diagram on graph paper, shields.io badge.
- Offline web viewer (`web/index.html`, or `rice-calibrate --viewer FILE`) running the same
  engine in the browser, with a parity test against the Python engine.
- Flexible input: header aliases, confidence as 0-1, 0-100, 1-10 or `80%`, impact words
  (massive, high, medium, low, minimal), `12k` style numbers, comma, semicolon or tab CSVs.
- CI gates `--max-brier` and `--max-impact-bias`, `--summary` for job summaries, a composite
  GitHub Action, `--anonymize` for PM names.
- Optional BYOK LLM coaching commentary (`--llm`) that sends aggregate numbers only.
- Agent Skill in `skill/rice-calibrate/SKILL.md`.
