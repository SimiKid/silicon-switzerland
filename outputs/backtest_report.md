# Backtest report (M2, 22 November 2026)

Status: both approaches are backtested.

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

Run on 22 November 2026: 1,000 personas (at least 21 per canton) on nine past proposals, 9,000
calls in one batch, model `claude-haiku-5-5`, thinking off. All 9,000 answers were valid JSON.
Cost USD 0.34. The statistical model column is its forward prediction for the same vote.

| Vote | Date | Group | Actual | Silicon (95 % bootstrap) | Statistical model |
|---|---|---|---|---|---|
| 677 Environmental Responsibility Initiative | 9 Feb 2025 | contaminated | 30.2 | 32.5 (29.3 to 35.7) | 33.8 |
| 678 Property taxes on second homes | 28 Sep 2025 | contaminated | 57.7 | 61.3 (58.0 to 64.4) | 56.3 |
| 679 e-ID Act | 28 Sep 2025 | contaminated | 50.4 | 54.1 (50.8 to 57.3) | 58.6 |
| 680 Citizen Service Initiative | 30 Nov 2025 | contaminated | 15.9 | 27.5 (24.4 to 30.7) | 27.2 |
| 681 Initiative for a Future | 30 Nov 2025 | contaminated | 21.7 | 29.1 (26.0 to 32.2) | 32.2 |
| 686 Sustainability Initiative | 14 Jun 2026 | possibly contaminated | 45.2 | 32.9 (29.9 to 36.2) | 36.1 |
| 687 Civilian Service Act | 14 Jun 2026 | possibly contaminated | 52.5 | 57.9 (54.6 to 61.3) | 52.0 |
| 688 Neutrality Initiative | 27 Sep 2026 | clean | 29.8 | 33.5 (30.4 to 36.7) | 32.3 |
| 689 Food Initiative | 27 Sep 2026 | clean | 27.5 | 19.3 (16.8 to 22.0) | 23.7 |

| Group | Proposals | Silicon MAE | Statistical model MAE | Outcome called correctly |
|---|---|---|---|---|
| Contaminated | 5 | 5.7 | 7.0 | both 5 of 5 |
| Possibly contaminated | 2 | 8.9 | 4.8 | both 2 of 2 |
| Clean | 2 | 5.9 | 3.1 | both 2 of 2 |
| All nine | 9 | 6.5 | 5.6 | both 9 of 9 |

Contaminated votes are not evidence of predictive skill. Two clean proposals are far too few to
rank the approaches. None of the nine votes was close enough for the outcome to be in doubt
except the e-ID Act (50.4 percent), which both approaches called correctly.

### Findings

1. **The personas follow their party.** In 96.1 percent of 8,409 answers where the persona's
   party had issued a yes or no recommendation, the persona voted with it. Within a party the yes
   share is close to 0 or 100 percent (for example SVP 0, SP 100 on vote 677). The silicon sample
   therefore behaves like the "yes-camp strength" baseline with a language model in front of it.
   Real party supporters deviate far more often.
2. **The bootstrap interval is too narrow.** It contains the actual result in 1 of 9 votes. Its
   half-width is 3.1 points while the typical error is 6.5 points. It measures sampling noise
   over personas and not model error.
3. **No turnout signal.** 8,960 of 9,000 personas said they take part. The "every persona votes"
   variant differs from the main one by at most 0.3 points and carries no information.
4. **Canton level.** Silicon canton MAE is 8 to 14 points per vote, the statistical model 4 to
   14. With about 21 personas in small cantons this is mostly noise.
5. **Knowledge probe.** Asked without persona for the nine results, the model gave a number
   only for vote 677 (29.7 against 30.2 actual) and answered "not known" for the other eight.
   This does not prove that the other eight left no trace in the model.
6. The error does not look smaller on contaminated votes (5.7) than on clean ones (5.9). With
   these sample sizes that is an observation, not a result.

Files: `outputs/silicon_backtest.csv`, `outputs/responses/backtest.jsonl` (every raw answer),
`outputs/responses/knowledge_probe.jsonl`, `outputs/cost_log.csv`.

Four proposals on 29 November are a very small sample. So are two clean backtest proposals.
