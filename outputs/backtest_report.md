# Backtest report (M2, 22 November 2026)

Status: the statistical model is backtested. The silicon sample is **not** backtested yet,
because no API key was available and the prompt texts await review.

## Statistical model

Ridge regression on 335 votes since 1990, one row per vote and canton, target logit of the canton
yes share. Each vote day is predicted by a model trained on earlier vote days only. Window and
penalty were chosen on 2005 to 2017 (100 proposals). The numbers below are for 2018 to 2026,
which played no part in that choice.

| Forward validation 2018 to 2026, 75 proposals | MAE national (points) | Median error | Outcome called correctly |
|---|---|---|---|
| Ridge model | 7.6 | 6.5 | 80 % |
| Baseline: mean yes share of the legal form | 8.8 | 7.6 | 79 % |
| Baseline: canton strength of the yes camp only | 8.2 | 6.5 | 76 % |

- Canton-level mean absolute error of the model: 9.0 points.
- Bias: the model predicts 2.3 points too low on average.
- 95 percent interval from the forward errors 2005 to 2026: prediction -17.2 to +23.6 points.
- By legal form: initiatives 6.9 (n = 35), optional referendums 8.0 (n = 34), mandatory
  referendums 10.5 (n = 4), counter-proposals 8.8 (n = 2).

Reading: the model beats both baselines by about one point. That is a small gain. With an
interval this wide it cannot call a close vote.

| Training window from | Best selection MAE 2005 to 2017 |
|---|---|
| 1971 | 8.98 |
| 1981 | 9.06 |
| 1990 | 8.62 (chosen, penalty 3000) |
| 2000 | 8.86 |

Files: `outputs/statmodel_forward.csv` (every prediction), `outputs/statmodel_grid.csv`,
`outputs/statmodel_selection.json`.

## Silicon sample

Planned, ready to run with one command per step (see README):

| Group | Votes | Proposals |
|---|---|---|
| Contaminated (before the model's knowledge cutoff, June 2026) | 9 Feb, 28 Sep, 30 Nov 2025 | 5 |
| Possibly contaminated (cutoff month) | 14 Jun 2026 | 2 |
| Clean | 27 Sep 2026 | 2 |

Errors will be reported per group. Contaminated backtests are not evidence of predictive skill.
The clean group is two clearly rejected initiatives, so it can show gross failure only.

Four proposals on 29 November are a very small sample. So are two clean backtest proposals.
