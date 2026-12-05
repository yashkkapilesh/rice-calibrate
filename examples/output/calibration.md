# Your team overestimates impact by 1.7×

![RICE calibration: impact 1.7x over · Brier 0.52](https://img.shields.io/badge/RICE%20calibration-impact%201.7x%20over%20%C2%B7%20Brier%200.52-red)

47 shipped forecasts from 6 PMs: stated confidence averaged 78%, and 32% delivered what was promised. Their RICE scores came out 2.5× too high.

| | |
|---|---|
| Delivered | 32% (15 of 47) |
| Stated confidence | 78% |
| Brier score | 0.52 (0 is perfect, 0.25 is a coin flip) |
| Impact | 1.7× overestimated |
| Reach | 1.1× overestimated |
| Effort | 1.3× overrun |
| RICE score inflation | 2.5× |
| Rank correlation | 0.68 |

## Reliability: said vs happened

| Confidence | Forecasts | Said | Happened | Gap (points) | 95% interval |
|---|---:|---:|---:|---:|---|
| 50–59% | 13 | 50% | 54% | -4 | 29% to 77% |
| 80–89% | 20 | 80% | 30% | +50 | 15% to 52% |
| 90–100% | 14 | 100% | 14% | +86 | 4% to 40% |

## What to change

1. **Impact comes in 1.7× lower than estimated.** Divide impact estimates by 1.7 before ranking, or ask for a comparable past launch before anyone scores impact 2 or 3.
2. **Confidence runs 46 points ahead of results.** Of the 34 forecasts made at 80% or more, 8 landed. Default to 50% and go higher only with evidence: a test result, a prior launch or customer data.
3. **Work takes 1.3× the estimated effort.** Effort is the RICE denominator, so this alone inflates every score by 1.3×. Add the overrun to effort before ranking.
4. **1 PM has too few resolved forecasts to judge.** Sam: log outcomes for at least 3 shipped initiatives before reading individual results.

## By PM

| Name | Forecasts | Said | Delivered | Brier | Impact | Reach | Effort | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Marcus | 10 | 90% | 0% | 0.82 | 3.1× | 1.1× | 1.5× | overconfident |
| Priya | 9 | 78% | 11% | 0.57 | 2.2× | 1.1× | 1.2× | overconfident |
| Tomas | 9 | 93% | 44% | 0.52 | 1.5× | 1.1× | 1.6× | overconfident |
| Lena | 9 | 63% | 56% | 0.36 | 1.3× | 1.1× | 1.2× | well calibrated |
| Aiko | 8 | 57% | 62% | 0.20 | 1.1× | 0.8× | 1.1× | well calibrated |
| Sam | 2 | 90% | 0% | 0.82 | 1.4× | 1.5× | 1.1× | too few forecasts |

## By team

| Name | Forecasts | Said | Delivered | Brier | Impact | Reach | Effort | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Growth | 19 | 84% | 5% | 0.70 | 2.6× | 1.1× | 1.4× | overconfident |
| Core | 18 | 78% | 50% | 0.44 | 1.4× | 1.1× | 1.4× | overconfident |
| Platform | 10 | 64% | 50% | 0.32 | 1.2× | 0.9× | 1.1× | overconfident |

## Biggest misses

| Id | Initiative | PM | Confidence | Delivered / promised |
|---|---|---|---:|---:|
| FB-103 | Invite teammates nudge | Marcus | 80% | 0% |
| FB-113 | Activation email series | Priya | 50% | 0% |
| FB-116 | Self-serve plan downgrade | Priya | 80% | 0% |
| FB-119 | Weekly digest email | Priya | 80% | 0% |
| FB-115 | Freemium seat limit | Priya | 80% | 14% |
| FB-108 | Template gallery | Marcus | 100% | 14% |
| FB-110 | Usage-based upsell | Marcus | 80% | 16% |
| FB-104 | Pricing page redesign | Marcus | 100% | 16% |

---

Generated locally by [rice-calibrate](https://github.com/yashkkapilesh/rice-calibrate), part of the PM tools family. Deterministic: same CSVs, same numbers.
