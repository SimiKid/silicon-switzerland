# Evaluation (29 November 2026)

The frozen predictions against the official result of the federal vote of 29 November 2026.
Produced by `uv run python -m src.evaluate`. Numbers: `outputs/evaluation.csv`,
`outputs/evaluation_summary.csv`, `outputs/evaluation_cantons.csv`.

- **Predictions:** `predictions/frozen_2026-11-27.json`, frozen on 24 November 2026 at 20:30,
  git tag `predictions-frozen`, SHA-256 `25d590e6eaa42ea129a1cb780aae31cfac790316424ee276c81be5fb575dfc8b`.
  Never replaced.
- **Result:** Federal Statistical Office, `data/raw/bfs/result_20261129_as_of_20261129T152557.json`,
  all cantons counted, marked provisional in the file. Rerun the evaluation when the result is final.

**Four proposals are a very small sample.** This says how the approaches did on this one vote
date, not which is better in general.

## The four proposals

| Proposal | Result | Simulated voters | Model | SRG poll | 50/50 average |
|---|---|---|---|---|---|
| AHV financing by VAT | 44.8, rejected | 65.3 | 56.5 | 47.4 | 60.9 |
| Fireworks initiative | 59.8, accepted | 40.4 | 36.0 | 64.3 | 38.2 |
| Married couples initiative | 41.1, rejected | 37.7 | 43.6 | 42.6 | 40.6 |
| War Materiel Act | 54.3, accepted | 51.4 | 51.3 | 51.6 | 51.4 |

## How each forecast did

| Forecast | Average miss | Mean direction | Largest miss | Outcomes right | Result inside its range |
|---|---|---|---|---|---|
| Second SRG poll (benchmark) | 2.8 | +1.5 | 4.5 | 4 of 4 | |
| Variant: simulated voters, Haiku, prompt v3 | 8.7 | -3.1 | 18.0 | 2 | |
| Variant: simulated voters, Haiku, first prompt | 9.1 | +0.9 | 16.5 | 2 | |
| Variant: model with coalition flags and shift | 10.0 | -2.2 | 21.9 | 2 | |
| Statistical model (official) | 10.2 | -3.1 | 23.7 | 2 | 4 of 4 |
| 50/50 average of the two approaches | 10.3 | -2.2 | 21.5 | 2 | 2 of 4 |
| Variant: model with second-level policy fields | 11.2 | -4.5 | 25.1 | 1 | |
| Simulated voters (official) | 11.5 | -1.3 | 20.5 | 2 | 2 of 4 |

## Tested before the vote, but not frozen

These three forecasts were computed on 24 and 25 November in the research round
(`docs/model_research.md`, sections 11 and 12). They were never frozen and never published before
the vote, so there is no public proof of their date. They are a what-if, not a prediction, and do
not belong in the ranking above.

| Forecast | AHV financing | Fireworks | Married couples | War Materiel Act | Average miss | Outcomes right |
|---|---|---|---|---|---|---|
| Result | 44.8 | 59.8 | 41.1 | 54.3 | | |
| Poll corrected for its overshoot | 43.8 | 56.2 | 35.2 | 47.8 | 4.3 | 3 of 4 |
| Model with poll | 43.9 | 56.5 | 33.2 | 47.3 | 4.7 | 3 of 4 |
| Learned combination of model and simulated voters | 61.4 | 40.5 | 38.8 | 50.1 | 10.6 | 2 of 4 |

- The poll-based forecasts would have been far closer than our two approaches, as their
  backtest suggested (about 4.5 to 5.2 points there, 4.3 to 4.7 here).
- But the raw poll (2.8) beat its corrected version on this date. The correction subtracts the
  poll's usual overshoot, and on 29 November the poll did not overshoot. That is the limit noted
  in advance: the correction is too low on a date where support does not fall late.
- The learned combination was no better than the plain average, as its rule had decided.

## What it shows

- The poll was close on all four and called every outcome right. Both approaches called the AHV
  financing and the fireworks initiative wrong, in the same direction, and were close on the
  other two.
- The simulated voters did not beat the statistical model on votes the language model could not
  know (11.5 against 10.2). Their good backtest numbers on older votes were most likely hindsight
  (`docs/model_research.md`, section 12).
- The two approaches missed together, as the backtest had shown (errors correlated 0.74 there).
  Averaging them gained nothing.
- The simulated voters' 95 percent range held for two of four results. The statistical model's
  wider range held for all four.
- The official setup (Sonnet with survey attitudes) was not better than the simpler Haiku
  variants on this date. With four proposals that difference means little.
- The second-level variant, the closest candidate of the research round, was the worst model
  variant here, and wrong on the War Materiel Act as feared.

## Cantons

| Proposal | Forecast | Mean miss per canton | Cantons on the right side | Correlation across cantons |
|---|---|---|---|---|
| AHV financing | simulated voters | 21.3 | 3 of 26 | 0.53 |
| AHV financing | model | 13.1 | 4 | 0.32 |
| Fireworks initiative | simulated voters | 23.1 | 1 | 0.29 |
| Fireworks initiative | model | 25.5 | 0 | 0.26 |
| Married couples initiative | simulated voters | 5.9 | 23 | 0.70 |
| Married couples initiative | model | 4.0 | 23 | 0.57 |
| War Materiel Act | simulated voters | 3.2 | 20 | 0.86 |
| War Materiel Act | model | 5.3 | 19 | 0.65 |

Where the national level was right, the canton pattern was good too, a little better for the
simulated voters. Where it was wrong, it was wrong in almost every canton.

## Turnout

Forecast 47.8 percent (80 percent range 40.5 to 55.1), real 48.2. Off by 0.4 points. One date
proves nothing, but it fits the backtest of the media-coverage model.

## Limits

Written before the vote in `docs/limitations.md`: the simulated voters follow their party, both
approaches use the same recommendations and miss the same votes, the model has been too high on
VAT increases for social insurance. All three describe what happened on the AHV financing. The
fireworks initiative is the other kind of miss: an initiative from outside the parties that the
public liked far more than the party positions suggested.

## Post hoc analysis

Checks run after the vote to understand the misses are in `docs/posthoc_analysis.md`. They
do not change the frozen predictions or anything above.
